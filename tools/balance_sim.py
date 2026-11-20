#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
《沧海行》战斗数值平衡模拟器
=============================

这是 `src/battle/battle_system.cpp` + `battle_unit.cpp` 的**忠实 Python 复刻**，
用于在不启动引擎的前提下做 Monte-Carlo 平衡验证。

设计原则：**公式必须与 C++ 逐行对应**。若 C++ 改了公式，这里也要同步改，
否则模拟结果会骗人。对应关系（截至 2026-10-31）：

    C++ 位置                                 本文件对应
    ----------------------------------------  -----------------------------
    battle_unit.cpp: atk=8+level*3            player_stats()
    battle_unit.cpp: def=4+level*2            player_stats()
    battle_unit.cpp: spd=110+level*2          player_stats()
    battle_system.cpp: 同伴 setup_raw(80,14,6,105)  companion_stats()
    battle_unit.cpp: gauge += spd*SCALE*delta  BattleUnit.advance_gauge()
    battle_types.h:  BATTLE_GAUGE_MAX=1000     GAUGE_MAX
    battle_types.h:  BATTLE_SPEED_SCALE=3.2    SPEED_SCALE
    battle_system.cpp: dmg 公式                compute_damage()
    battle_types.h:  element_multiplier()      element_multiplier()
    battle_system.cpp: _ai_choose()            enemy_ai_choose()
    battle_system.cpp: exec_timer=0.5          EXEC_PAUSE
    game_state.cpp: add_exp / 升级曲线         GameState.add_exp()

用法：
    python tools/balance_sim.py            # 跑默认报表
    python tools/balance_sim.py --runs 400 # 提高样本量
"""

import argparse
import json
import os
import random
import sys
from collections import OrderedDict

# ============================================================================
#  与 C++ 一致的常量
# ============================================================================
GAUGE_MAX = 1000.0          # battle_types.h: BATTLE_GAUGE_MAX
SPEED_SCALE = 3.2           # battle_types.h: BATTLE_SPEED_SCALE
DT = 1.0 / 60.0             # Godot 60fps
EXEC_PAUSE = 0.5            # battle_system.cpp: exec_timer = 0.5
EXEC_PAUSE_BASIC = 0.45     # 无招式时的普通攻击
DEF_K = 40.0                # 减伤曲线分母：dmg *= 1 - def/(def+40)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "godot", "data")

COUNTER = {("gang", "xun"), ("xun", "rou"), ("rou", "gang")}


def load_json(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return json.load(f)


SKILLS = {s["id"]: s for s in load_json("skills.json")}
ENEMIES = {e["id"]: e for e in load_json("enemies.json")}
ITEMS = {i["id"]: i for i in load_json("items.json")}


def element_multiplier(atk_el, def_el):
    """battle_types.h: element_multiplier() 逐行对应。克制 x1.3，被克 x0.8，同属性 x1.0"""
    if atk_el == def_el:
        return 1.0
    return 1.3 if (atk_el, def_el) in COUNTER else 0.8


def compute_damage(atk, power, target_def, atk_el, def_el, rng, status_atk_mult=1.0):
    """battle_system.cpp: _resolve_skill() 逐行对应。"""
    atk_val = float(atk) * status_atk_mult
    raw = atk_val * power / 100.0
    dmg = raw * (1.0 - float(target_def) / (float(target_def) + DEF_K))
    dmg *= element_multiplier(atk_el, def_el)
    dmg *= rng.uniform(0.9, 1.1)
    return max(1, int(dmg))


# ============================================================================
#  单位
# ============================================================================
class BattleUnit:
    def __init__(self, uid, name, max_hp, max_mp, atk, dfn, spd, element,
                 is_player, skill_ids):
        self.id = uid
        self.name = name
        self.max_hp = max_hp
        self.hp = max_hp
        self.max_mp = max_mp
        self.mp = max_mp
        self.atk = atk
        self.dfn = dfn
        self.spd = spd
        self.element = element
        self.is_player = is_player
        self.skill_ids = list(skill_ids)
        self.gauge = 0.0
        self.alive = True
        self.statuses = []      # [{kind,stat,value,turns}]

    # --- battle_unit.cpp ---
    def advance_gauge(self, delta):
        if not self.alive:
            return
        rate = self.spd * SPEED_SCALE * self.has_haste_mult()
        self.gauge = min(GAUGE_MAX, self.gauge + rate * delta)

    def has_haste_mult(self):
        mult = 1.0
        for s in self.statuses:
            if s["kind"] == "haste":
                mult += 0.5
        return mult

    def take_damage(self, amount):
        if not self.alive:
            return 0
        real = int(amount * self.def_mult())
        if real < 1 and amount > 0:
            real = 1
        self.hp -= real
        if self.hp <= 0:
            self.hp = 0
            self.alive = False
            self.gauge = 0.0
        return real

    def def_mult(self):
        """battle_unit.cpp: get_status_def_mult()"""
        mult = 1.0
        for s in self.statuses:
            if s.get("stat") == "def":
                mult *= (1.0 - s["value"] / 100.0)
            if s["kind"] == "guard":
                mult *= (1.0 - s["value"] / 100.0)
        return max(0.1, min(3.0, mult))

    def heal(self, amount):
        if not self.alive:
            return 0
        before = self.hp
        self.hp = min(self.max_hp, self.hp + amount)
        return self.hp - before

    def dot_damage(self):
        poison = sum(s["value"] for s in self.statuses if s["kind"] == "poison")
        bleed = sum(s["value"] for s in self.statuses if s["kind"] == "bleed")
        return poison, bleed

    def is_stunned(self):
        return any(s["kind"] == "stun" for s in self.statuses)

    def apply_status(self, kind, stat, value, turns):
        for s in self.statuses:
            if s["kind"] == kind and s.get("stat", "") == stat:
                s["turns"] = max(s["turns"], turns)
                if kind in ("poison", "bleed"):
                    s["value"] += value
                else:
                    s["value"] = max(s["value"], value)
                return
        self.statuses.append({"kind": kind, "stat": stat, "value": value, "turns": turns})

    def tick_statuses(self):
        keep = []
        for s in self.statuses:
            s["turns"] -= 1
            if s["turns"] > 0:
                keep.append(s)
        self.statuses = keep

    def affordable(self, sk):
        return self.mp >= sk.get("mp_cost", 0)


# ============================================================================
#  属性推导（与 C++ 一致）
# ============================================================================
PLAYER_SKILLS = ["liuyun_zhan", "po_feng_jue", "canglang_jianqi",
                 "qinggong_shanbu", "zhi_xue_jue"]


def player_stats(level, hp=None, mp=None):
    """battle_unit.cpp: setup_from_player() + game_state.cpp 的成长。
    max_hp = 60 + 12*(level-1)   (GameState 初始 60, 每级 +12)"""
    max_hp = 60 + 12 * (level - 1)
    max_mp = 20 + 4 * (level - 1)
    return dict(
        uid="player", name="沈青崖", max_hp=max_hp, max_mp=max_mp,
        atk=8 + level * 3, dfn=4 + level * 2, spd=110 + level * 2,
        element="xun",
        # 战斗开始时 hp/mp 从 GameState 取（通常满血）
        hp=max_hp if hp is None else hp,
        mp=max_mp if mp is None else mp,
    )


def companion_stats(uid="ahe"):
    """battle_system.cpp: 非 player 的队友走 setup_raw(80, 14, 6, 105)。"""
    return dict(uid=uid, name=uid, max_hp=80, max_mp=20,
                atk=14, dfn=6, spd=105, element="gang",
                hp=80, mp=20)


def make_unit(stats, skill_ids):
    u = BattleUnit(stats["uid"], stats["name"], stats["max_hp"], stats["max_mp"],
                   stats["atk"], stats["dfn"], stats["spd"], stats["element"],
                   True, skill_ids)
    u.hp = stats["hp"]
    u.mp = stats["mp"]
    return u


def make_enemy(eid, idx):
    d = ENEMIES[eid]
    u = BattleUnit(eid if idx == 0 else "%s_%d" % (eid, idx),
                   d["name"], d["hp"], d.get("mp", 0),
                   d["atk"], d["def"], d["spd"], d.get("element", "gang"),
                   False, d.get("skills", []))
    u.exp_reward = d.get("exp", 0)
    u.silver_reward = d.get("silver", 0)
    u.drops = d.get("drops", [])
    return u


# ============================================================================
#  敌方 AI（battle_system.cpp: _ai_choose）
# ============================================================================
def enemy_ai_choose(unit, rng):
    best, best_score = None, -1e9
    low_hp = unit.hp / unit.max_hp < 0.4
    for sid in unit.skill_ids:
        sk = SKILLS.get(sid)
        if not sk:
            continue
        if not unit.affordable(sk):
            continue
        is_heal = any(e.get("kind") == "heal" for e in sk.get("effects", []))
        if is_heal:
            if low_hp:
                return sk
            continue
        power = float(sk.get("power", 100))
        if power <= 0:
            continue
        score = power * (1.0 + sk.get("mp_cost", 0) * 0.01)
        if sk.get("target") == "all_enemy":
            score *= 1.6
        score *= 1.0 + rng.uniform(-0.12, 0.12)
        if score > best_score:
            best_score, best = score, sk
    return best


def pick_enemy_target(allies):
    """battle_system.cpp: _pick_enemy_target() —— 选血量最高的我方"""
    alive = [a for a in allies if a.alive]
    if not alive:
        return None
    return max(alive, key=lambda a: a.hp)


# ============================================================================
#  玩家策略（模拟一个"称职玩家"）
# ============================================================================
def player_choose(unit, allies, enemies, rng):
    """返回 (skill_dict, targets_list)。
    策略：血量 <45% 且有治疗则治疗；否则选期望伤害最高的可用招式。"""
    alive_enemies = [e for e in enemies if e.alive]
    if not alive_enemies:
        return None, []

    # 1) 危急治疗
    if unit.hp / unit.max_hp < 0.45 and unit.alive:
        for sid in unit.skill_ids:
            sk = SKILLS.get(sid)
            if not sk or not unit.affordable(sk):
                continue
            if any(e.get("kind") == "heal" for e in sk.get("effects", [])):
                return sk, [unit]

    # 2) 最高期望伤害
    best, best_val, best_targets = None, -1.0, []
    for sid in unit.skill_ids:
        sk = SKILLS.get(sid)
        if not sk or not unit.affordable(sk):
            continue
        power = float(sk.get("power", 0))
        if power <= 0:
            continue    # 纯 buff 招不参与（轻功留给 AI 判断，见下）
        tgt = sk.get("target", "single")
        if tgt == "all_enemy":
            val = sum(expected_dmg(unit, power, sk.get("element", "gang"), e)
                      for e in alive_enemies)
            tgs = list(alive_enemies)
        elif tgt in ("self", "ally"):
            continue
        else:
            # 单体：打最脆的（血最低）以加速清场
            t = min(alive_enemies, key=lambda e: e.hp)
            val = expected_dmg(unit, power, sk.get("element", "gang"), t)
            tgs = [t]
        if val > best_val:
            best_val, best, best_targets = val, sk, tgs

    # 3) 若全部都打不动（或没可选），退回第一个无害招式
    if best is None:
        for sid in unit.skill_ids:
            sk = SKILLS.get(sid)
            if sk and unit.affordable(sk):
                t = alive_enemies[0]
                return sk, [t]
        return None, []
    return best, best_targets


def expected_dmg(actor, power, sk_el, target):
    raw = float(actor.atk) * power / 100.0
    dmg = raw * (1.0 - target.dfn / (target.dfn + DEF_K))
    dmg *= element_multiplier(sk_el, target.element)
    return dmg


# ============================================================================
#  执行一次招式（battle_system.cpp: _apply_effects + _resolve_skill）
# ============================================================================
def perform_skill(actor, skill, targets, log=None):
    if not skill:
        # 无可用招式 → 普通攻击（battle_system.cpp: _do_enemy_turn 的兜底分支）
        tgt = targets[0] if targets else None
        if tgt is None:
            return
        dmg = int(actor.atk * 100 / (100 + tgt.dfn * 4))
        dmg = max(1, dmg)
        tgt.take_damage(dmg)
        return

    actor.mp -= skill.get("mp_cost", 0)
    power = float(skill.get("power", 0))
    sk_el = skill.get("element", "gang")

    if power > 0:
        for t in targets:
            if not t.alive:
                continue
            d = compute_damage(actor.atk, power, t.dfn, sk_el, t.element,
                               CURRENT_RNG)
            t.take_damage(d)

    # effects
    for ef in skill.get("effects", []):
        # battle_system.cpp: 支持 "chance" 字段（不写 = 100%，<=0 跳过，<1 按 randf 判定）
        chance = ef.get("chance", 1.0)
        chance = float(chance)
        if chance <= 0.0:
            continue
        if chance < 1.0 and CURRENT_RNG.random() > chance:
            continue  # 未触发
        kind = ef.get("kind")
        val = ef.get("value", 0)
        turns = ef.get("turns", 2)
        if kind == "heal":
            for t in (targets or [actor]):
                t.heal(val)
        elif kind == "mp":
            for t in (targets or [actor]):
                t.mp = min(t.max_mp, t.mp + val)
        elif kind == "buff":
            for t in (targets or [actor]):
                t.apply_status("buff", ef.get("stat", "atk"), val, turns)
        elif kind == "debuff":
            for t in targets:
                t.apply_status("debuff", ef.get("stat", "atk"), val, turns)
        elif kind == "status":
            for t in targets:
                t.apply_status(ef.get("status", "poison"), "", val, turns)
        elif kind == "gauge":
            actor.gauge = min(GAUGE_MAX, actor.gauge + val)


CURRENT_RNG = random.Random(0)


# ============================================================================
#  战斗循环（battle_system.cpp: tick / _begin_turn_for）
# ============================================================================
def run_battle(party, enemy_ids, seed, max_seconds=180.0):
    global CURRENT_RNG
    rng = random.Random(seed)
    CURRENT_RNG = rng

    allies = [make_unit(s, PLAYER_SKILLS if s["uid"] == "player"
                        else ["liuyun_zhan", "po_feng_jue"]) for s in party]
    enemies = [make_enemy(eid, i) for i, eid in enumerate(enemy_ids)]

    # setup() 里的初始行动条
    for i, a in enumerate(allies):
        a.gauge = 120.0 * i
    for i, e in enumerate(enemies):
        e.gauge = 60.0 * i

    t = 0.0
    exec_timer = 0.0
    actions = 0
    guard = 0
    while t < max_seconds:
        guard += 1
        if guard > 2_000_000:
            break
        if exec_timer > 0:
            exec_timer -= DT
            t += DT
            continue

        for u in allies + enemies:
            u.advance_gauge(DT)
        t += DT

        # 找待命单位：先我方（按顺序），再敌方 —— 与 C++ 一致
        ready = None
        for u in allies:
            if u.alive and u.gauge >= GAUGE_MAX:
                ready = u
                break
        if ready is None:
            for u in enemies:
                if u.alive and u.gauge >= GAUGE_MAX:
                    ready = u
                    break
        if ready is None:
            continue

        # --- _begin_turn_for ---
        actions += 1
        if ready.is_stunned():
            ready.gauge = 0.0
            ready.tick_statuses()
            exec_timer = EXEC_PAUSE
            continue

        poison, bleed = ready.dot_damage()
        if poison > 0:
            ready.take_damage(poison)
        if bleed > 0:
            ready.take_damage(bleed)
        if not ready.alive:
            if not any(a.alive for a in allies) or not any(e.alive for e in enemies):
                break
            continue

        if ready.is_player:
            sk, tgts = player_choose(ready, allies, enemies, rng)
        else:
            sk = enemy_ai_choose(ready, rng)
            if sk is None:
                tgts = [pick_enemy_target(allies)]
            elif sk.get("target") == "all_enemy":
                tgts = [a for a in allies if a.alive]
            elif sk.get("target") == "self":
                tgts = [ready]
            else:
                tgts = [pick_enemy_target(allies)]

        if ready.is_player and sk is None:
            tgts = []

        perform_skill(ready, sk, [t for t in tgts if t is not None and t.alive])

        ready.gauge = 0.0
        gb = int(sk.get("gauge_back", 0)) if sk else 0
        if gb > 0:
            ready.gauge = min(GAUGE_MAX, gb)
        ready.tick_statuses()
        exec_timer = EXEC_PAUSE

        if not any(a.alive for a in allies) or not any(e.alive for e in enemies):
            break

    victory = any(a.alive for a in allies) and not any(e.alive for e in enemies)
    hp_pct = allies[0].hp / allies[0].max_hp if allies else 0.0
    return dict(
        victory=victory, seconds=t, actions=actions, hp_pct=hp_pct,
        survivors=sum(1 for a in allies if a.alive),
        enemies_killed=sum(1 for e in enemies if not e.alive),
        allies=allies, enemies=enemies,
    )


# ============================================================================
#  报表
# ============================================================================
def scenario(name, party_of_level, enemy_ids, runs):
    wins = 0
    secs, acts, hps = [], [], []
    for s in range(runs):
        party = party_of_level()
        r = run_battle(party, enemy_ids, seed=s * 7919 + 13)
        if r["victory"]:
            wins += 1
            secs.append(r["seconds"])
            acts.append(r["actions"])
            hps.append(r["hp_pct"])
    wr = 100.0 * wins / runs
    if secs:
        avg_s = sum(secs) / len(secs)
        avg_a = sum(acts) / len(acts)
        avg_hp = 100.0 * sum(hps) / len(hps)
    else:
        avg_s = avg_a = avg_hp = 0.0
    return dict(name=name, win=wr, sec=avg_s, acts=avg_a, hp=avg_hp)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=240)
    args = ap.parse_args()
    runs = args.runs

    print("=" * 78)
    print("《沧海行》战斗平衡模拟   runs=%d" % runs)
    print("=" * 78)
    print("常量: GAUGE_MAX=%.0f SPEED_SCALE=%.1f DT=1/60 EXEC_PAUSE=%.2fs DEF_K=%.0f"
          % (GAUGE_MAX, SPEED_SCALE, EXEC_PAUSE, DEF_K))
    print()

    rows = []

    def lvl(n, party_ids=None):
        if party_ids is None:
            party_ids = ["player"]
        def build():
            out = []
            for pid in party_ids:
                if pid == "player":
                    out.append(player_stats(n))
                else:
                    out.append(companion_stats(pid))
            return out
        return build

    # --- 序章：野狗 x2 ---
    for n in (1, 2, 3):
        rows.append(scenario("野狗x2          1人 Lv%d" % n, lvl(n), ["yegou", "yegou"], runs))

    print("--- 目标：Lv1 险胜，剩 30%%~50%% HP ---")
    for r in rows:
        print("  %-26s 胜率 %5.1f%%  时长 %5.1fs  行动 %4.1f  残血 %5.1f%%"
              % (r["name"], r["win"], r["sec"], r["acts"], r["hp"]))
    print()

    # --- 支线：山贼斥候 ---
    rows2 = []
    for n in (1, 2, 3, 4):
        rows2.append(scenario("山贼斥候x1      1人 Lv%d" % n, lvl(n), ["shanzei_zhencha"], runs))
    print("--- 目标：Lv2~3 稳定胜 ---")
    for r in rows2:
        print("  %-26s 胜率 %5.1f%%  时长 %5.1fs  行动 %4.1f  残血 %5.1f%%"
              % (r["name"], r["win"], r["sec"], r["acts"], r["hp"]))
    print()

    # --- 其他中低档敌人 ---
    rows3 = []
    for eid in ("yebianfu", "duzhu", "shanlang", "yezhu", "shanzei_louluo"):
        for n in (2, 3):
            rows3.append(scenario("%-12s    1人 Lv%d" % (eid, n), lvl(n), [eid], runs))
    print("--- 中低档敌人单挑（参考） ---")
    for r in rows3:
        print("  %-26s 胜率 %5.1f%%  时长 %5.1fs  行动 %4.1f  残血 %5.1f%%"
              % (r["name"], r["win"], r["sec"], r["acts"], r["hp"]))
    print()

    # --- BOSS ---
    print("--- BOSS 独眼豹（目标：2~3人队 Lv3~4 险胜，Lv5 稳胜） ---")
    for party_size in (1, 2, 3):
        ids = ["player"] + ["ahe"] * (party_size - 1)
        for n in (2, 3, 4, 5, 6):
            r = scenario("BOSS %dv1  Lv%d" % (party_size, n),
                         lvl(n, ids), ["shanzei_toumu"], runs)
            print("  %-26s 胜率 %5.1f%%  时长 %5.1fs  行动 %4.1f  残血 %5.1f%%"
                  % (r["name"], r["win"], r["sec"], r["acts"], r["hp"]))
    print()

    # --- 夜袭 完整编队 ---
    print("--- 夜袭完整编队 BOSS + 喽啰x2（目标：2~3人队 Lv3~4 险胜） ---")
    for party_size in (2, 3):
        ids = ["player"] + ["ahe"] * (party_size - 1)
        for n in (3, 4, 5, 6):
            r = scenario("夜袭 %dv3  Lv%d" % (party_size, n),
                         lvl(n, ids), ["shanzei_toumu", "shanzei_louluo", "shanzei_louluo"],
                         runs)
            print("  %-26s 胜率 %5.1f%%  时长 %5.1fs  行动 %4.1f  残血 %5.1f%%"
                  % (r["name"], r["win"], r["sec"], r["acts"], r["hp"]))
    print()

    print("=" * 78)


if __name__ == "__main__":
    main()
