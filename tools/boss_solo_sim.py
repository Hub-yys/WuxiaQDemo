#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BOSS 单挑战 平衡模拟

剧情已定：《梧桐村夜袭》是沈青崖 **单人** 单挑独眼豹（柳伯等村人战后才从祠堂出来）。
本脚本回答一个问题：BOSS 数值要多少，玩家才能在 Lv4 险胜、Lv5 稳胜，
同时战斗时长落在 15~25 秒。

公式与 src/battle/battle_system.cpp 完全一致。
"""

import json
import random
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "godot" / "data"

GAUGE_MAX = 1000.0
SPEED_SCALE = 3.2
DT = 1.0 / 60.0
EXEC_PAUSE = 0.5  # battle_system.cpp: 每次行动后的演出暂停

ELEM_COUNTER = {("gang", "xun"), ("xun", "rou"), ("rou", "gang")}


def elem_mult(a, b):
    if a == b:
        return 1.0
    return 1.3 if (a, b) in ELEM_COUNTER else 0.8


class Unit:
    def __init__(self, name, hp, atk, dfn, spd, elem, skills, is_player=False, mp=999):
        self.name = name
        self.max_hp = self.hp = hp
        self.atk, self.dfn, self.spd = atk, dfn, spd
        self.elem = elem
        self.skills = skills
        self.is_player = is_player
        self.max_mp = self.mp = mp
        self.gauge = 0.0
        self.alive = True
        self.st = {}

    def advance(self, dt):
        if self.alive:
            self.gauge = min(GAUGE_MAX, self.gauge + self.spd * SPEED_SCALE * dt)


def load():
    skills = {s["id"]: s for s in json.load(open(DATA / "skills.json", encoding="utf-8"))}
    enemies = {e["id"]: e for e in json.load(open(DATA / "enemies.json", encoding="utf-8"))}
    return skills, enemies


def player_at(level):
    """与 C++ CangHaiGameState::add_exp + setup_from_player 推导一致"""
    hp = 60
    mp = 20
    for lv in range(1, level):
        hp += 12
        mp += 4
    return Unit("沈青崖", hp, 8 + level * 3, 4 + level * 2, 110 + level * 2,
                "xun", ["liuyun_zhan", "po_feng_jue", "canglang_jianqi", "qinggong_shanbu"],
                is_player=True, mp=mp)


def boss_from(skills, enemies, hid, aid):
    e = enemies[hid]
    sk = dict(e)
    sk["atk"] = aid
    u = Unit(e["name"], sk["hp"], sk["atk"], e["def"], e["spd"],
             e.get("element", "gang"), sk["skills"], mp=sk.get("mp", 999))
    return u


def damage(actor, target, skill):
    power = skill.get("power", 100)
    raw = actor.atk * power / 100.0
    dmg = raw * (1.0 - target.dfn / (target.dfn + 40.0))
    dmg *= elem_mult(skill.get("element", "gang"), target.elem)
    dmg *= random.uniform(0.9, 1.1)
    return max(1, int(dmg))


def pick_player_skill(u, skills):
    best, best_s = None, -1
    for sid in u.skills:
        s = skills.get(sid)
        if not s:
            continue
        if u.mp < s.get("mp_cost", 0):
            continue
        if s.get("power", 0) <= 0:
            continue
        sc = s["power"] * (1.6 if s.get("target") == "all_enemy" else 1.0)
        if sc > best_s:
            best_s, best = sc, s
    return best


def pick_boss_skill(u, boss, skills):
    best, best_s = None, -1
    for sid in boss.skills:
        s = skills.get(sid)
        if not s:
            continue
        if boss.mp < s.get("mp_cost", 0):
            continue
        if s.get("power", 0) <= 0:
            continue
        sc = s["power"] * (1.6 if s.get("target") == "all_enemy" else 1.0)
        sc *= random.uniform(0.88, 1.12)
        if sc > best_s:
            best_s, best = sc, s
    return best


def simulate(level, boss_hp, boss_atk):
    skills, enemies = load()
    p = player_at(level)
    b = boss_from(skills, enemies, "shanzei_toumu", boss_atk)
    b.hp = b.max_hp = boss_hp
    b.gauge = 120.0

    # battle_system.cpp: 每次行动后 phase=EXECUTING，exec_timer=0.5s 演出暂停。
    # 忽略它会显著低估实际时长（实测约占整场 1/3），导致调参偏差。
    exec_timer = 0.0

    t = 0.0
    while p.alive and b.alive and t < 120.0:
        if exec_timer > 0.0:
            exec_timer -= DT
            t += DT
            continue

        p.advance(DT)
        b.advance(DT)
        if p.alive and p.gauge >= GAUGE_MAX:
            p.gauge = 0.0
            s = pick_player_skill(p, skills)
            if s:
                p.mp -= s.get("mp_cost", 0)
                b.hp -= damage(p, b, s)
                if b.hp <= 0:
                    b.alive = False
            exec_timer = EXEC_PAUSE
        if b.alive and b.gauge >= GAUGE_MAX:
            b.gauge = 0.0
            s = pick_boss_skill(p, b, skills)
            if s:
                b.mp -= s.get("mp_cost", 0)
                p.hp -= damage(b, p, s)
                if p.hp <= 0:
                    p.alive = False
            exec_timer = EXEC_PAUSE
        t += DT
    return p.alive, t, max(0, p.hp) / p.max_hp


def main():
    trials = 300
    print("BOSS 单挑（沈青崖 1v1 独眼豹）— 每格 %d 次模拟\n" % trials)
    header = "%-10s" % "BOSS数值"
    for lv in [3, 4, 5, 6]:
        header += "%14s" % ("Lv%d" % lv)
    print(header)
    print("-" * len(header))

    for hp, atk in [(150, 18), (140, 17), (135, 19), (130, 20), (125, 20), (120, 15)]:
        row = "%-10s" % ("%d/%d" % (hp, atk))
        for lv in [3, 4, 5, 6]:
            wins = 0
            secs = 0.0
            hp_left = 0.0
            for _ in range(trials):
                w, s, h = simulate(lv, hp, atk)
                if w:
                    wins += 1
                    secs += s
                    hp_left += h
            rate = wins / trials * 100
            if wins:
                row += "%7.0f%%/%4.0fs" % (rate, secs / wins)
            else:
                row += "%7s/%5s" % ("0%", "-")
        print(row)


if __name__ == "__main__":
    main()
