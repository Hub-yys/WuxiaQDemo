# C++ ⇄ GDScript 接口契约（冻结版 v1）

> **这是唯一的跨语言接口定义。** 任何一方改动都必须先改这个文件。
> 已注册到 Godot 的类名一律 `CangHai` 前缀。

## 0. 构建产物

- DLL：`godot/bin/libcanghai.windows.editor.x86_64.dll`（由 CMake 输出到 `godot/bin/`）
- 描述文件：`godot/bin/canghai.gdextension`
- Godot 侧用 `class_name` 不重复声明 C++ 类，直接 `CangHaiBattleSystem.new()`。

---

## 1. `CangHaiGameState` (Node)

全局单例式状态。场景里放一个名为 `GameState` 的节点即可；也可 `CangHaiGameState.new()`。

### 属性
| 属性 | 类型 | 说明 |
|---|---|---|
| `hp` / `max_hp` | int | 气血 |
| `mp` / `max_mp` | int | 内力 |
| `silver` | int | 银两 |
| `level` | int | 等级 |
| `exp` | int | 当前经验 |
| `player_name` | String | 主角名 |

### 方法
```gdscript
set_flag(flag: String, value: bool) -> void
get_flag(flag: String) -> bool

add_item(id: String, count: int = 1) -> void
get_item_count(id: String) -> int
consume_item(id: String, count: int = 1) -> bool

add_silver(amount: int) -> void
add_exp(amount: int) -> void          # 会自动升级
heal_all() -> void

to_dict() -> Dictionary
from_dict(data: Dictionary) -> void
```

---

## 2. `CangHaiDatabase` (RefCounted) — 静态数据

加载 `res://data/*.json`，全部只读查询。

```gdscript
load_all(base_dir: String = "res://data") -> bool
get_skill(id: String) -> Dictionary
get_item(id: String) -> Dictionary
get_enemy(id: String) -> Dictionary
get_npc(id: String) -> Dictionary
get_quest(id: String) -> Dictionary
get_dialogue(id: String) -> Dictionary
list_skills() -> Array[String]
```

### JSON 数据结构（C++ 与 Godot 双方共同遵守）

**skill.json** — 数组
```json
{
  "id": "liuyun_zhan",
  "name": "流云斩",
  "desc": "剑走轻灵，一击破空。",
  "type": "external",        // external 外功 | internal 内功 | light 轻功
  "element": "gang",         // gang 刚 | rou 柔 | xun 迅
  "power": 110,              // 招式威力系数（100 = 一倍攻击）
  "mp_cost": 0,
  "target": "single",        // single | all_enemy | self | ally
  "gauge_back": 0,           // 出招后行动条回填（轻功常用）
  "effects": [               // 可空
    {"kind": "buff", "stat": "def", "value": 30, "turns": 2}
  ],
  "anim": "slash_blue",      // 对应战斗特效
  "icon": "res://assets/ui/skill_liuyun.png"
}
```

**item.json**
```json
{
  "id": "jine_yao",
  "name": "金疮药",
  "desc": "粗制的伤药，可回复 30 点气血。",
  "type": "consume",         // consume | weapon | armor | quest | material
  "price": 20,
  "heal_hp": 30,
  "heal_mp": 0,
  "icon": "res://assets/ui/item_jine.png"
}
```

**enemy.json**
```json
{
  "id": "yegou",
  "name": "野狗",
  "level": 1,
  "hp": 40, "mp": 0,
  "atk": 10, "def": 3, "spd": 95,
  "exp": 12, "silver": 3,
  "skills": ["sixiang"],
  "drops": [{"item": "jine_yao", "chance": 0.4, "count": 1}],
  "sprite": "res://assets/char/enemy_yegou.png"
}
```

**npc.json**
```json
{
  "id": "liubo",
  "name": "柳伯",
  "title": "梧桐村村长",
  "sprite": "res://assets/char/npc_liubo.png",
  "portrait": "res://assets/portrait/liubo.png",
  "pos": [14, 9],
  "dialogue": "liubo_main1"
}
```

**quest.json**
```json
{
  "id": "main_1",
  "name": "村中异事",
  "type": "main",
  "desc": "柳伯说村外最近不太平……",
  "objectives": [
    {"kind": "talk", "target": "liubo", "desc": "与柳伯交谈"},
    {"kind": "kill", "target": "shanzei_zhencha", "count": 2, "desc": "击退山贼斥候"},
    {"kind": "collect", "target": "zhixuecao", "count": 3, "desc": "采集止血草"},
    {"kind": "flag", "target": "boss_defeated", "desc": "击退山贼首领"}
  ],
  "rewards": {"silver": 80, "exp": 60, "items": [{"id": "wutong_jianpu", "count": 1}]}
}
```

**dialogue.json**
```json
{
  "id": "liubo_main1",
  "lines": [
    {"speaker": "柳伯", "text": "青崖啊，你可算来了。", "portrait": "res://assets/portrait/liubo.png"},
    {"speaker": "沈青崖", "text": "柳伯，出什么事了？"},
    {"choice": [
        {"text": "（点头）我去看看。", "next": "liubo_accept"},
        {"text": "（沉默）", "next": "liubo_silent"}
    ]}
  ],
  "next": ""
}
```
- `lines` 逐条推进；含 `choice` 的项弹出选项。
- `next` 指向下一段对话 id；空字符串表示结束。
- 支持 `"action": "start_quest:main_1"` / `"action": "battle:boss_night"` / `"action": "set_flag:xi"`。

---

## 3. `CangHaiBattleUnit` (RefCounted) — 战斗单位

### 只读属性（供 UI 轮询）
```
id: String          display_name: String
is_player: bool     is_alive: bool
hp / max_hp: int    mp / max_mp: int
atk / def / spd: int
gauge: float        (0..1000)
statuses: Array[Dictionary]  # [{kind,stat,value,turns}]
sprite: String      portrait: String
```

### 方法
```gdscript
get_skills() -> Array[String]
take_damage(amount: int) -> int      # 返回实际伤害
heal(amount: int) -> int
apply_status(kind: String, stat: String, value: int, turns: int) -> void
tick_statuses() -> void
```

---

## 4. `CangHaiBattleSystem` (Node) — 核心战斗

### 配置
```gdscript
setup(party_ids: Array[String], enemy_ids: Array[String], db: CangHaiDatabase, gs: CangHaiGameState) -> void
```

### 流程
```gdscript
start() -> void
tick(delta: float) -> void          # 每帧调用；内部推进行动条
is_waiting_player_input() -> bool   # true 时应该弹面板
get_actor() -> CangHaiBattleUnit    # 当前待命单位
get_ready_units() -> Array[CangHaiBattleUnit]

# 玩家输入
select_skill(skill_id: String) -> void
select_target(unit_id: String) -> void
confirm_action() -> void            # 执行
cancel_action() -> void

is_finished() -> bool
get_result() -> Dictionary          # {"victory": bool, "exp": int, "silver": int, "drops": [...]}

get_allies() -> Array[CangHaiBattleUnit]
get_enemies() -> Array[CangHaiBattleUnit]
get_battle_log() -> Array[String]
```

### 信号
```gdscript
signal battle_started()
signal turn_ready(unit_id: String)
signal action_performed(actor_id: String, skill_id: String, targets: Array)
signal unit_damaged(unit_id: String, damage: int, element: String)
signal unit_died(unit_id: String)
signal battle_finished(victory: bool, result: Dictionary)
```

---

## 5. `CangHaiQuestSystem` (Node)

```gdscript
setup(db: CangHaiDatabase, gs: CangHaiGameState) -> void
accept_quest(quest_id: String) -> void
get_quest_state(quest_id: String) -> String          # inactive/active/ready/completed
report_event(kind: String, target: String, count: int = 1) -> void
get_active_quests() -> Array[Dictionary]             # [{id,name,desc,objectives:[{desc,done}]}]
```

---

## 6. `CangHaiDialogueRunner` (Node)

```gdscript
load_dialogue(dialogue_id: String) -> void
advance() -> void
get_current() -> Dictionary   # {"speaker","text","portrait","choices":[]}
is_finished() -> bool
choose(index: int) -> void
```

---

## 7. 命名/协作约定

- **类名前缀**：`CangHai`
- **C++ 文件**：snake_case
- **GDScript 节点**：`snake_case`，场景文件 `PascalCase.tscn`
- **信号**：小写下划线
- **资源路径**：`res://assets/...` / `res://data/...`
- 所有 C++ 类必须在 `register_types.cpp` 注册（`GDREGISTER_CLASS`）
