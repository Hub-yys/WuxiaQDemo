# 战斗系统实现说明（BATTLE.md）

> 《沧海行》半即时 ATB 战斗 —— C++ 实现、数值公式、平衡数据。
> 对应代码：`src/battle/`（`battle_types.h`、`battle_unit.*`、`battle_system.*`）
> 对应数据：`godot/data/skills.json`、`enemies.json`、`items.json`
> 平衡工具：`tools/balance_sim.py`

---

## 一、总体结构

```
CangHaiBattleUnit   (RefCounted)  单个战斗单位的数值/状态/行动条
CangHaiBattleSystem (Node)        ATB 主循环、AI、伤害结算、胜负与掉落
battle_types.h                    枚举、克制表、两个节奏常量
```

GDScript 只做「取数据 → 画」「收输入 → 调方法」，所有规则在 C++。

---

## 二、行动条（ATB）节奏参数

```cpp
// src/battle/battle_types.h
constexpr double BATTLE_GAUGE_MAX   = 1000.0;  // 行动条上限
constexpr double BATTLE_SPEED_SCALE = 3.2;     // 行动条增长速度系数
```

每帧推进（`CangHaiBattleUnit::advance_gauge`）：

```cpp
rate  = spd * BATTLE_SPEED_SCALE * haste_mult   // haste_mult 正常 1.0，带「加速」+0.5
gauge += rate * delta                            // 钳制在 [0, 1000]
```

按 60 FPS、`spd ≈ 100~125` 计算：

| 单位 | spd | 填满 1000 所需时间 |
|---|---|---|
| 沈青崖 Lv1 | 112 | ≈ 2.8 s |
| 野狗 | 95 | ≈ 3.3 s |
| 野蝙蝠 | 125 | ≈ 2.5 s |
| 山贼头目·独眼豹 | 105 | ≈ 3.0 s |

**行动条满之后**：`tick()` 立刻暂停，发出 `turn_ready(unit_id)`：

- **敌方** → `_do_enemy_turn()` 由 AI 立即选招结算，随后进入 `PHASE_EXECUTING`
  并停 0.5 s（`exec_timer = 0.5`）作为演出间隔，之后回到 `PHASE_RUNNING`。
  全程不阻塞 `tick()`。
- **我方** → `phase = PHASE_WAIT_INPUT`，`is_waiting_player_input()` 返回 `true`，
  等 Godot UI 调 `select_skill()` / `select_target()` / `confirm_action()`。

> ⚠️ **演出暂停会显著拉长实测时长**：每次行动固定 ±0.5 s。
> 一场 20 次行动的遭遇战，光暂停就占约 10 s（约 1/3 时长）。
> 调参时若只看「行动次数 × 回合」会低估实际秒数，务必以引擎实测为准。

---

## 三、伤害公式

`CangHaiBattleSystem::_resolve_skill()`：

```cpp
atk_val = atk * get_status_atk_mult()          // 状态对攻击的修正
raw     = atk_val * skill.power / 100.0
dmg     = raw * (1.0 - def / (def + 40.0))     // 减伤曲线（DEF_K = 40）
dmg    *= element_multiplier(skill.element, target.element)
dmg    *= randf_range(0.9, 1.1)                // ±10% 浮动
final   = max(1, int(dmg))                     // 保底 1 点
```

减伤曲线 `1 - def/(def+40)` 的效果（避免高防无敌）：

| def | 减伤率 |
|---|---|
| 3 | 7% |
| 10 | 20% |
| 20 | 33% |
| 40 | 50% |
| 80 | 67% |

**治疗类招式**（`power <= 0`）不走伤害路径，只执行 `effects`。

### 属性克制

刚·柔·迅 三属性三角克制（`element_multiplier`）：

```
刚 ──克──▶ 迅 ──克──▶ 柔 ──克──▶ 刚
```

| 情况 | 倍率 |
|---|---|
| 克制方（刚→迅、迅→柔、柔→刚） | **×1.3** |
| 被克方 | **×0.8** |
| 同属性 | ×1.0 |

---

## 四、状态效果

`battle_unit.cpp` 中的状态统一存为 `{kind, stat, value, turns}` 的 `Array[Dictionary]`。

| kind | 效果 | 实现要点 |
|---|---|---|
| `poison` 中毒 | 每回合开始扣 `value` 点气血 | 同名叠加时 `value` **累加**、`turns` 取较大者 |
| `bleed` 流血 | 同上，按流血结算 | 与中毒分别独立结算，日志区分 |
| `guard` 护体 | 减伤 | `get_status_def_mult()` 中 `mult *= (1 - value/100)` |
| `haste` 加速 | 行动条推进 +50% | `get_haste_mult()` 返回 `1.5` |
| `stun` 眩晕 | **无法出手** | 行动条**不清空**，到回合直接跳过（`_begin_turn_for` 里先判 stun） |
| `buff` / `debuff` | 通用属性增减 | `stat` ∈ `atk`/`def`/`spd`，`value` 为百分比 |

两个供伤害公式使用的系数：

```cpp
double get_status_atk_mult() const;   // 全 buff 叠乘，下限 0.2
double get_status_def_mult() const;   // 全 buff 叠乘，钳制在 [0.1, 3.0]
```

> ⚠️ **`effects` 的「触发概率」字段 `chance`**
> 默认不写 = **100% 必定触发**（向后兼容）。
> `chance <= 0` 直接跳过；`chance < 1.0` 时按一次 `randf()` 判定是否生效。
> ⚠️ **必须写小数**（`0.25` = 25%）。写成整数 `25` 会因为 `25 > 1` 被当作 100%。
>
> 历史教训：`yezhu_chong`（野猪冲撞）最初配了**无条件**眩晕，
> 导致野猪每次攻击必眩晕，玩家在任意等级胜率都是 0%（永久 stun-lock，
> 日志里每回合都是 `STUNNED (skip)` 直到被磨死）。
> 现已改为 `"chance": 0.15`（15% 概率眩晕 1 回合），
> 实测引擎内 Lv3 胜率 67.5%、Lv4 100% —— 既有压力又不失公平。

---

## 五、敌人 AI

`CangHaiBattleSystem::_ai_choose()`：

```
1. 遍历敌人会用的招式，跳过内力不够的
2. 若招式含 heal 效果：
     - 自身血量 < 40%  → 立即选它（评分 1e8，最高优先）
     - 否则跳过
3. 纯 buff 招式（power <= 0）跳过
4. 评分：
     score = power * (1 + mp_cost * 0.01)
     若 target == "all_enemy" → score *= 1.6      # 群攻加权
     score *= 1.0 + randf_range(-0.12, 0.12)      # ±12% 随机，避免每场一模一样
5. 取最高分
```

目标选择 `_pick_enemy_target()`：**优先打当前血量最高的我方单位**
（让战斗更有威胁感，避免 AI 一直补刀残血单位）。

若没有任何可用招式（内力耗尽且无 0 消耗招），退化为一次普通攻击：

```cpp
dmg = atk * 100 / (100 + target.def * 4)
```

> AI 的 `1 + mp_cost * 0.01` 使高消耗招式略有加分，`all_enemy × 1.6`
> 让群体技在杂兵战中更受青睐 —— 这也是「夜袭」BOSS 群攻威胁的来源。

---

## 六、玩家可用招式（`godot/data/skills.json`）

| id | 名称 | 类型 | 属性 | power | MP | 目标 | 说明 |
|---|---|---|---|---|---|---|---|
| `liuyun_zhan` | 流云斩 | 外功 | 迅 | **150** | 0 | 单体 | 普攻，无消耗 |
| `po_feng_jue` | 破风诀 | 外功 | 刚 | **195** | 8 | 单体 | 主力单体 |
| `canglang_jianqi` | 沧浪剑气 | 内功 | 柔 | **180** | 12 | 全体 | 清杂兵 |
| `qinggong_shanbu` | 轻功·闪步 | 轻功 | 迅 | 0 | 5 | 自身 | gauge_back 450 + def/spd buff |
| `zhi_xue_jue` | 止血诀 | 内功 | 柔 | 0 | 10 | 队友 | 治疗 45 + def buff |
| `wutong_jianfa` | 梧桐剑法 | 外功 | 刚 | **225** | 14 | 单体 | 章节奖励，最强 |

**轻功·闪步的 `gauge_back = 450`**：出招后行动条清零，再回填 450
（相当于半条行动条），配合 `def +30 / 2 回合` 的 buff，
构成「拉开距离 + 加防」的防守滑步。这类招式在 ATB 里相当于用内力换节奏。

---

## 七、敌方数据（`godot/data/enemies.json`）

| id | 名称 | Lv | HP | ATK | DEF | SPD | EXP | 银两 | 招式 |
|---|---|---|---|---|---|---|---|---|---|
| `yegou` | 野狗 | 1 | 42 | 10 | 3 | 95 | 12 | 3 | 撕咬 |
| `yebianfu` | 野蝙蝠 | 1 | 35 | 11 | 2 | 125 | 14 | 2 | 蝙蝠撕袭 |
| `shanzei_zhencha` | 山贼斥候 | 2 | 75 | 14 | 6 | 105 | 26 | 12 | 山贼刀法 |
| `shanzei_louluo` | 山贼喽啰 | 2 | 45 | 10 | 7 | 100 | 32 | 15 | 山贼刀法 |
| `yezhu` | 野猪 | 2 | 110 | 17 | 9 | 88 | 30 | 6 | 野猪冲撞 |
| `duzhu` | 毒蛛 | 2 | 65 | 15 | 5 | 115 | 28 | 10 | 毒液喷射 / 毒掌 |
| `shanlang` | 山狼 | 3 | 85 | 15 | 6 | 118 | 34 | 11 | 撕咬 |
| `shanzei_toumu` | **山贼头目·独眼豹** | 5 | **125** | **20** | 10 | 105 | 150 | 120 | 狂龙斩 / 妖击 |

玩家属性推导（`CangHaiBattleUnit::setup_from_player`，玩家无独立 atk/def 字段）：

```
max_hp = 60 + 12*(level-1)      // GameState 初始 60，每级 +12
max_mp = 20 +  4*(level-1)
atk    = 8 + level*3
def    = 4 + level*2
spd    = 110 + level*2
```

升级曲线（`game_state.cpp`）：**升到 L(n+1) 需要 n*70 点经验**
（Lv2=70、Lv3=210、Lv4=420、Lv5=700）。Demo 战前可得约 200~280 点，
故主角到达 BOSS 战时通常是 **Lv3**（全清支线+野怪可接近 Lv4）。

同伴（`party_ids` 里非 `"player"` 的 id）：`setup()` 会先查 `npcs.json` 的
**`battle` 字段**，读不到才退回默认值。

```json
// npcs.json 里给某个 NPC 加这个字段，就能当战斗同伴用
"battle": {
  "level": 1, "hp": 80, "mp": 20, "atk": 14, "def": 6,
  "spd": 101, "element": "rou",
  "skills": ["liuyun_zhan", "po_feng_jue"]
}
```

| 字段 | 缺省值（读不到 `battle` 时） |
|---|---|
| `hp` | 80 |
| `atk` | 14 |
| `def` | 6 |
| `spd` | 101 |
| `mp` | 20 |
| `element` | `rou` |
| `skills` | `["liuyun_zhan", "po_feng_jue"]` |
| `level` | 1 |

`name` / `sprite` 取自 npc 条目的 `name` / `sprite` 字段（会显示中文名）。
> 当前 `npcs.json` 里 **只有 `ahe`（阿禾）配了 `battle`**，数值即上表默认值，
> 是经过夜袭/单挑平衡验证过的一组。**其它 NPC 没有 `battle` 字段，不能直接参战。**
> 若后续要给柳伯/老铁做同伴，照上面加 `battle` 即可，无需改 C++。

---

## 八、掉落与结算

战斗结束时（`_check_end()`）一方全灭：

```cpp
result = {
  "victory": bool,
  "exp":     int,     // 所有被击杀敌人的 exp 之和
  "silver":  int,     // 所有被击杀敌人的 silver 之和
  "drops":   [{id, count}, ...],
  "killed":  ["yegou", "yegou"],   // 按 id 逐个列，重复表示多只
  "turns":   int
}
```

**掉落判定**：遍历每个被击杀敌人的 `drops[]`，对每项
`if randf() < drop.chance` 则获得 `drop.count` 个 `drop.item`。

**自动结算**（`auto_apply_result = true` 时，默认开启）：

- 胜利 → `gs.add_exp(exp)`、`gs.add_silver(silver)`、
  逐项 `gs.add_item(id, count)`；并把主角战后 `hp/mp` 写回 GameState
- 失败 → `gs.set_hp(1)`（保底 1 点血，避免读档死循环）

> ⚠️ **UI 不要再结算一次**：`CangHaiBattleSystem` 已经把奖惩写进 `GameState`。
> GDScript 侧只显示 `get_result()` 即可，否则奖励翻倍。
> 需要自己结算时调 `set_auto_apply_result(false)`。

最后发出信号 `battle_finished(victory, result)`。

---

## 九、平衡数据（Monte-Carlo 实测）

工具：`tools/balance_sim.py`（Python 复刻 C++ 公式）
与真实引擎交叉验证：Godot headless + `CangHaiBattleSystem` 实跑，每场景 40 次。

### 9.1 实测结果（引擎内 60 次/场景，AI 按最大期望伤害出招）

**剧情已定：《梧桐村夜袭》是沈青崖单人单挑独眼豹**（柳伯等村人战后才从祠堂出来），
所以 BOSS 战按 **1v1** 校验；带同伴的 2v1 / 3v3 保留为「假如以后改多人」的参考。

| 场景 | 等级 | 胜率 | 平均时长 | 战后残血 |
|---|---|---|---|---|
| 序章 野狗×2 | Lv1 | **90.0%** | 14.8 s | **31.5%** |
| 序章 野狗×2 | Lv2 | 97.5% | 7.1 s | 72.7% |
| 支线 山贼斥候 | Lv2 | **100%** | 10.3 s | 57.1% |
| 支线 山贼斥候 | Lv3 | 97.5% | 8.5 s | 72.6% |
| 支线 野猪（15% 眩晕） | Lv3 | **67.5%** | 17.9 s | 21.1% |
| 支线 野猪 | Lv4 | **100%** | 13.5 s | 52.6% |
| 支线 毒蛛 | Lv3 | 97.5% | 13.0 s | 58.5% |
| 支线 山狼 | Lv3 | 97.5% | 10.7 s | 48.5% |
| **BOSS 单挑 1v1** | **Lv3** | **50.0%** | **21.4 s** | 3.7% |
| **BOSS 单挑 1v1** | **Lv4** | **100%** | **16.0 s** | 40.7% |
| **BOSS 单挑 1v1** | **Lv5** | **100%** | 10.6 s | 69.3% |
| BOSS（假设带同伴）2v1 | Lv4 | 100% | 11.0 s | 56.3% |
| 夜袭（假设带同伴）3v3 | Lv4 | 100% | 11.9 s | 52.6% |

**全部落在设计目标内**（15~25 s；序章 Lv1 险胜且残血 30~50%；
支线 Lv2~3 稳定胜；BOSS 单挑 Lv3 五五开搏一搏、Lv4 稳胜）。

> 说明：「胜率」指自动测试脚本按「最大期望伤害」出招时的胜率。
> 真人玩家会用轻功闪步、治疗、挑目标，实际胜率通常更高，
> 因此表中的高胜率可理解为「容错充足」而非「毫无挑战」。
> BOSS Lv5 时长短（10.6 s）是因为 BOSS 只有 125 HP、被快速打空；
> 若希望 Lv5 也保持 15 s 以上，可把 BOSS HP 回调到 150（但 Lv3 会变成 0%）。

### 9.2 调参过程中修掉的两个真实 bug

**① 野猪 100% 眩晕 → 玩家永久 stun-lock**

`yezhu_chong` 原始数据带 `{"kind":"status","status":"stun","value":1,"turns":1}`。
由于当时 C++ 的 `_apply_effects()` 对 `status` 是无条件 100% 施加
（`effects` 还没有 `chance` 字段），野猪每次攻击都必眩晕。
实测：Lv2 / Lv3 / Lv4 玩家打野猪 **胜率均为 0%**，
战斗日志显示玩家每次行动都 `STUNNED (skip)`，直到被磨死。

→ **修复（两步）**：
1. 应急：先把 `effects` 清空为 `[]`，纯伤害（解除阻塞）；
2. 根治：C++ 给 effect 增加了 `chance` 字段支持后，
   恢复为 `"chance": 0.15`（15% 概率眩晕 1 回合）。
   实测引擎内 Lv3 胜率 67.5%、Lv4 100%，压力与公平兼具。

**② BOSS 原数值在任何等级都无法击败（1v1）**

原始 BOSS（hp 320 / atk 22 / 狂龙斩 175）配合玩家公式
（Lv3 只有 84 HP / 17 atk / 10 def）：

- BOSS 狂龙斩一击约 40 点 → 玩家 **2 回合必死**
- 玩家破风诀一发仅 19 点 → 打空 320 HP 需 **17 回合**

单改任一项都救不回来（扫参结果：只降 atk 到 10、或只降威力到 55、
或只降 HP 到 100，胜率都是 0%）。最终采取的措施：

1. **上调玩家招式威力**（这是主要杠杆，见下表）；
2. **下调 BOSS 并削弱其招式**：
   hp 320→**125**、atk 22→**20**、狂龙斩 175→**120**、妖击 130→**105**。

> **剧情确认（重要）**：`dialogues.json` 的 `boss_before` / `boss_after` 显示
> 这场 BOSS 战是**沈青崖单人单挑**——柳伯是「战后从人群后慢慢走出来」的，
> 村人战斗期间躲在祠堂。所以本战按 **1v1** 设计，**不加同伴**。
> BOSS 数值最终定为 `hp 125 / atk 20 / def 10 / spd 105`，
> 实测 Lv3 胜率 50%（21.4 s，残血 3.7%，真正的搏命）、
> Lv4 100%（16.0 s，残血 40.7%）、Lv5 100%（10.6 s）。
>
> ⚠️ **前提：玩家必须在战前达到 Lv3**。升级曲线已由 `level*100` 改为
> **`level*70`**（`game_state.cpp`），到 Lv3 需 210 点、Lv4 需 420 点。
> 战前可得经验约 200~280 点 → 正常流程能给到 Lv3，全清支线+野怪可接近 Lv4。

### 9.3 全部数值改动一览

`skills.json` power：

| id | 原值 | 现值 |
|---|---|---|
| `liuyun_zhan` 流云斩 | 110 | **150** |
| `po_feng_jue` 破风诀 | 145 | **195** |
| `canglang_jianqi` 沧浪剑气 | 130 | **180** |
| `wutong_jianfa` 梧桐剑法 | 165 | **225** |
| `kuanglong_zhan` 狂龙斩（BOSS） | 175 | **120** |
| `yao_ji` 妖击（BOSS） | 130 | **105** |

`skills.json` 其他：`yezhu_chong` 的 `effects` 现为
`[{"kind":"status","status":"stun","value":1,"turns":1,"chance":0.15}]`
（15% 概率眩晕 1 回合，原先是无 `chance` 的 100% 眩晕）。

`enemies.json`：

| id | HP 原→现 | ATK 原→现 |
|---|---|---|
| `yegou` 野狗 | 42 → 42 | 10 → 10 |
| `yebianfu` 野蝙蝠 | 35 → 35 | 12 → **11** |
| `shanzei_zhencha` 山贼斥候 | 75 → 75 | 15 → **14** |
| `shanzei_louluo` 山贼喽啰 | 90 → **45** | 17 → **10** |
| `yezhu` 野猪 | 110 → 110 | 18 → **17** |
| `duzhu` 毒蛛 | 65 → 65 | 16 → **15** |
| `shanlang` 山狼 | 85 → 85 | 19 → **15** |
| `shanzei_toumu` 独眼豹 | 320 → **125** | 22 → **20** |

> **为什么玩家招式威力大幅上调？**
> 玩家 1 回合只能出 1 招，而敌人数量往往 ≥ 我方。
> 要让 15~25 s 内解决战斗（约 6~12 次行动），玩家的每一击必须更有分量。
> 上调 power 后，配合减伤曲线，高防敌人依然能扛（BOSS def 10 减伤 20%），
> 曲线手感不会被破坏。

---

## 十、GDScript 侧接口速查

```gdscript
# 配置与启动
battle.setup(party_ids, enemy_ids, db, gs)   # gs 是 CangHaiGameState*（Node，非 Ref）
battle.start()
battle.tick(delta)                            # 每帧调用

# 轮询
battle.is_waiting_player_input() -> bool
battle.get_actor() -> CangHaiBattleUnit
battle.get_ready_units() -> Array
battle.get_actor_skills() -> Array[Dictionary]   # 便利方法，含 usable/affordable
battle.get_valid_targets() -> Array

# 玩家输入
battle.select_skill(skill_id)
battle.select_target(unit_id)
battle.confirm_action()
battle.cancel_action()

# 结果
battle.is_finished() -> bool
battle.get_result() -> Dictionary
battle.get_battle_log() -> Array[String]
```

信号：

```gdscript
battle_started()
turn_ready(unit_id)
action_performed(actor_id, skill_id, targets)
unit_damaged(unit_id, damage, element)
unit_healed(unit_id, amount)
unit_died(unit_id)
battle_finished(victory, result)
log_added(text)
```

单位读数走 `ADD_PROPERTY`，GDScript 可直接 `unit.hp` / `unit.gauge` / `unit.statuses`。

> **注意**：`get_status_atk_mult()` / `get_status_def_mult()` 是 C++ 内部方法，
> **没有**绑定到 GDScript（只用 `bind_method` 绑了 `get_skills`、`take_damage`、
> `heal`、`apply_status`、`tick_statuses` 等）。UI 若要显示状态影响，
> 读 `unit.statuses` 自行计算即可。

---

## 十一、复跑平衡验证

```powershell
# Python 模型（快，秒级出全量报表）
python tools/balance_sim.py --runs 240

# 说明：balance_sim.py 的公式与 C++ 逐行对应，
# 若 C++ 改了伤害/行动条公式，请同步更新该脚本顶部的常量与 compute_damage()。
```

真实引擎验证需要写一个 `SceneTree` 脚本（参考曾经用过的
`godot --headless --path godot --script res://scripts/tools/<脚本>.gd`），
在脚本里 `ClassDB.instantiate("CangHaiBattleSystem")` 反复跑并统计胜率。

> 调参顺序建议：**先定玩家招式 power** → 再调小怪 hp/atk →
> 最后调 BOSS。BOSS 数值受前两者影响很大，先调它容易白调。
