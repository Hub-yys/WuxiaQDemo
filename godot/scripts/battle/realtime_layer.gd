extends Node2D
## =====================================================================
##  大世界实时战斗层
##
##  设计：不切场景、不弹战斗界面。敌人直接以节点形式出现在当前世界里，
##        玩家用 WASD 走位、J/K/L 出招，边跑边打。
##
##  分工：
##    C++ CangHaiRTSystem  —— 所有数值逻辑（伤害/克制/状态/冷却/AI 决策）
##    本脚本               —— 位置权威（谁在哪）、渲染（残影/飘字/血条）、输入
##
##  为什么位置在 GDScript：Godot 的物理与碰撞都在引擎侧，C++ 只接收每帧
##  同步进来的坐标做距离判定，这样走位手感直接由引擎物理保证。
## =====================================================================

const Util = preload("res://scripts/core/util.gd")
const Chibi = preload("res://scripts/core/chibi_sprite.gd")

signal battle_finished(victory: bool, result: Dictionary)

const ENEMY_SPEED := 92.0        # 敌人追击速度（像素/秒）
const ENEMY_ATTACK_GAP := 46.0   # 敌人贴到多近才停下打
const PLAYER_KNOCKBACK := 26.0   # 受击后退像素
const ENEMY_FRAME_H := 168.0     # 敌人显示高度基准（与玩家 160 接近）

var system: Object = null        # CangHaiRTSystem
var world: Node2D = null         # 宿主世界（拿到玩家）
var player_node: Node2D = null

var enemy_nodes: Dictionary = {} # unit_id -> Node2D
var _unit_views: Dictionary = {}

var _hud: Control
var _hp_bar: ProgressBar
var _mp_bar: ProgressBar
var _skill_labels: Array = []
var _toast_layer: Control

var _finished := false
var _skill_slots: Array = []     # 当前 J/K/L 对应的招式 id

# 玩家出招输入：J 普攻，K/L 两个招式
const KEY_ATTACK := KEY_J
const KEY_SKILL_1 := KEY_K
const KEY_SKILL_2 := KEY_L


func start(rt_system: Object, host_world: Node2D, player: Node2D) -> void:
	system = rt_system
	world = host_world
	player_node = player
	_finished = false

	_build_skill_slots()
	_build_enemy_nodes()
	_build_hud()
	# 战斗中允许自由走位，但屏蔽"和 NPC 对话"的那种交互抢输入
	if world != null and world.has_method("set_combat_active"):
		world.set_combat_active(true)


## 选 J/K/L 绑哪三个招式：优先带伤害的，内力/冷却不参与选择
func _build_skill_slots() -> void:
	_skill_slots.clear()
	var db: Object = null
	var g := get_node_or_null("/root/Game")
	if g != null:
		db = g.db
	if db == null:
		return
	var ids: Array = []
	for sid in ["liuyun_zhan", "po_feng_jue", "canglang_jianqi", "wutong_jianfa"]:
		if not db.get_skill(sid).is_empty():
			ids.append(sid)
	_skill_slots = ids.slice(0, 3)


func _build_enemy_nodes() -> void:
	for u in system.get_enemies():
		var uid := String(u.get_field("id"))
		# 同一 id 可能有多只，加序号保证唯一
		var node_key := uid
		var n := 1
		while enemy_nodes.has(node_key):
			n += 1
			node_key = "%s#%d" % [uid, n]

		var holder := Node2D.new()
		holder.name = "Enemy_" + node_key
		holder.position = Vector2(u.get_field("position"))
		add_child(holder)

		var spr := AnimatedSprite2D.new()
		var info := _load_enemy_sprite(uid)
		if info["sprite"] != null:
			spr.sprite_frames = info["frames"]
			spr.play("walk")
			# 和玩家同一基准：单帧统一缩放到 ~160px 高。
			# 敌人贴图是 320x400 单帧，直接摆会变成半个屏幕大。
			var tex_h: float = float(info["sprite"].get_height())
			var k: float = ENEMY_FRAME_H / maxf(1.0, tex_h)
			spr.scale = Vector2(k, k)
			spr.offset = Vector2(0, -tex_h * 0.5 + ENEMY_FRAME_H * 0.5)
		holder.add_child(spr)

		# 血条
		var bar := ProgressBar.new()
		bar.max_value = int(u.get_field("max_hp"))
		bar.value = int(u.get_field("hp"))
		bar.show_percentage = false
		bar.position = Vector2(-26, -ENEMY_FRAME_H - 10.0)
		bar.size = Vector2(52, 6)
		bar.add_theme_stylebox_override("fill", _bar_style(Color(0.78, 0.24, 0.22)))
		bar.add_theme_stylebox_override("background", _bar_style(Color(0.12, 0.10, 0.10, 0.85)))
		holder.add_child(bar)

		enemy_nodes[node_key] = holder
		_unit_views[uid] = {"node": holder, "sprite": spr, "bar": bar, "unit_id": uid}


func _bar_style(c: Color) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = c
	sb.corner_radius_top_left = 2
	sb.corner_radius_top_right = 2
	sb.corner_radius_bottom_left = 2
	sb.corner_radius_bottom_right = 2
	return sb


func _load_enemy_sprite(enemy_id: String) -> Dictionary:
	var g := get_node_or_null("/root/Game")
	if g == null or g.db == null:
		return {"sprite": null, "frames": null}
	var ed: Dictionary = g.db.get_enemy(enemy_id)
	if ed.is_empty() or not ed.has("sprite"):
		return {"sprite": null, "frames": null}
	var path := String(ed["sprite"])
	var tex: Texture2D = Chibi.make_texture(path, "down", 0)
	if tex == null and ResourceLoader.exists(path):
		tex = load(path)
	if tex == null:
		return {"sprite": null, "frames": null}
	var sf := SpriteFrames.new()
	if not sf.has_animation("walk"):
		sf.add_animation("walk")
	sf.add_frame("walk", tex)
	sf.set_animation_speed("walk", 1.0)
	return {"sprite": tex, "frames": sf}


# ---------------------------------------------------------------------
#  HUD：玩家血/内力 + 招式 CD
# ---------------------------------------------------------------------
func _build_hud() -> void:
	_hud = Control.new()
	_hud.name = "RTBattleHUD"
	_hud.set_anchors_preset(Control.PRESET_FULL_RECT)
	_hud.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_hud)
	# 本层是 Node2D，直接挂 Control 会被 Camera2D 的 zoom 二次变换，
	# 结果 HUD 缩成一小块甚至跑到屏幕外。ensure_canvas 会把它搬到
	# 一个 CanvasLayer 下，坐标恢复成真实视口坐标（项目里对话/任务日志都这么做）。
	Util.ensure_canvas(_hud, 75)

	var p = system.get_player()
	if p == null:
		return

	# 左下：血条 + 内力
	var panel := Panel.new()
	panel.position = Vector2(24, 620)
	panel.size = Vector2(320, 84)
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.05, 0.05, 0.07, 0.72)
	sb.border_color = Color(0.52, 0.40, 0.18, 0.9)
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(5)
	panel.add_theme_stylebox_override("panel", sb)
	_hud.add_child(panel)

	var name_lbl := Util.label(String(p.get_field("display_name")), 15, Color(0.95, 0.86, 0.62))
	name_lbl.position = Vector2(12, 6)
	name_lbl.size = Vector2(200, 20)
	panel.add_child(name_lbl)

	_hp_bar = ProgressBar.new()
	_hp_bar.max_value = int(p.get_field("max_hp"))
	_hp_bar.value = int(p.get_field("hp"))
	_hp_bar.show_percentage = false
	_hp_bar.position = Vector2(12, 32)
	_hp_bar.size = Vector2(296, 14)
	_hp_bar.add_theme_stylebox_override("fill", _bar_style(Color(0.80, 0.22, 0.20)))
	_hp_bar.add_theme_stylebox_override("background", _bar_style(Color(0.12, 0.10, 0.10, 0.9)))
	panel.add_child(_hp_bar)

	_mp_bar = ProgressBar.new()
	_mp_bar.max_value = int(p.get_field("max_mp"))
	_mp_bar.value = int(p.get_field("mp"))
	_mp_bar.show_percentage = false
	_mp_bar.position = Vector2(12, 52)
	_mp_bar.size = Vector2(296, 8)
	_mp_bar.add_theme_stylebox_override("fill", _bar_style(Color(0.26, 0.52, 0.86)))
	_mp_bar.add_theme_stylebox_override("background", _bar_style(Color(0.10, 0.11, 0.14, 0.9)))
	panel.add_child(_mp_bar)

	# 底部招式槽
	_skill_labels.clear()
	var x := 372
	var keys := ["J", "K", "L"]
	var names := ["普攻"]
	for sid in _skill_slots:
		var g2 := get_node_or_null("/root/Game")
		var sk: Dictionary = g2.db.get_skill(sid) if g2 != null and g2.db != null else {}
		names.append(String(sk.get("name", sid)))
	for i in keys.size():
		var slot := Panel.new()
		slot.position = Vector2(x + i * 118, 636)
		slot.size = Vector2(108, 52)
		var ssb := StyleBoxFlat.new()
		ssb.bg_color = Color(0.06, 0.06, 0.08, 0.80)
		ssb.border_color = Color(0.48, 0.38, 0.18, 0.9)
		ssb.set_border_width_all(2)
		ssb.set_corner_radius_all(4)
		slot.add_theme_stylebox_override("panel", ssb)
		_hud.add_child(slot)

		var kl := Util.label(keys[i], 13, Color(1.0, 0.92, 0.60))
		kl.position = Vector2(6, 4)
		kl.size = Vector2(24, 18)
		slot.add_child(kl)

		var nl := Util.label(names[i] if i < names.size() else "", 12, Color(0.86, 0.82, 0.70))
		nl.position = Vector2(6, 24)
		nl.size = Vector2(96, 18)
		nl.clip_text = true
		slot.add_child(nl)

		var cd := Util.label("", 14, Color(0.98, 0.72, 0.36))
		cd.position = Vector2(60, 24)
		cd.size = Vector2(42, 18)
		cd.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		slot.add_child(cd)
		_skill_labels.append(cd)

	# 飘字层
	_toast_layer = Control.new()
	_toast_layer.set_anchors_preset(Control.PRESET_FULL_RECT)
	_toast_layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hud.add_child(_toast_layer)


# ---------------------------------------------------------------------
#  每帧
# ---------------------------------------------------------------------
func _process(delta: float) -> void:
	if _finished or system == null:
		return

	_move_enemies(delta)
	_handle_input()

	# 把权威位置同步给 C++，再由它跑判定
	var positions := {"player": player_node.position if player_node != null else Vector2.ZERO,
			"enemies": _enemy_positions()}
	var events: Array = system.tick(delta, positions)
	_consume_events(events)
	_update_hud()

	if system.is_finished():
		_on_battle_end()
		return

	_refresh_key_state()


func _enemy_positions() -> Dictionary:
	var out := {}
	for uid in _unit_views.keys():
		var v: Dictionary = _unit_views[uid]
		var n: Node2D = v["node"]
		if is_instance_valid(n):
			out[uid] = n.position
	return out


func _move_enemies(delta: float) -> void:
	if player_node == null:
		return
	for uid in _unit_views.keys():
		var v: Dictionary = _unit_views[uid]
		var holder: Node2D = v["node"]
		if not is_instance_valid(holder):
			continue
		var u = system.find_unit(uid)
		if u == null or not bool(u.get_field("alive")):
			holder.visible = false
			continue
		var to: Vector2 = player_node.position - holder.position
		var d := to.length()
		# 贴到攻击距离就停，避免把玩家挤穿
		if d > ENEMY_ATTACK_GAP:
			holder.position += to.normalized() * ENEMY_SPEED * delta
		# 朝向 + y-sort
		var spr: AnimatedSprite2D = v["sprite"]
		if is_instance_valid(spr):
			spr.flip_h = to.x < 0
		holder.z_index = int(clampf(holder.position.y / 8.0, -50.0, 400.0))


func _handle_input() -> void:
	if player_node == null:
		return
	var p = system.get_player()
	if p == null:
		return

	var aim := player_node.get_node_or_null("Sprite")
	var facing := Vector2(0, 1)
	if player_node.has_method("get_facing_vector"):
		facing = player_node.get_facing_vector()

	if _just_pressed(KEY_ATTACK):
		_cast("", facing)
	elif _just_pressed(KEY_SKILL_1) and _skill_slots.size() >= 1:
		_cast(String(_skill_slots[0]), facing)
	elif _just_pressed(KEY_SKILL_2) and _skill_slots.size() >= 2:
		_cast(String(_skill_slots[1]), facing)


var _prev_keys: Dictionary = {}


## 边沿检测：本帧按下且上一帧未按下。
## 注意 _prev_keys 必须在每帧末尾统一刷新，否则会漏检或连发。
func _just_pressed(key: int) -> bool:
	return Input.is_key_pressed(key) and not bool(_prev_keys.get(key, false))


func _refresh_key_state() -> void:
	_prev_keys[KEY_ATTACK] = Input.is_key_pressed(KEY_ATTACK)
	_prev_keys[KEY_SKILL_1] = Input.is_key_pressed(KEY_SKILL_1)
	_prev_keys[KEY_SKILL_2] = Input.is_key_pressed(KEY_SKILL_2)


func _cast(skill_id: String, facing: Vector2) -> void:
	var events: Array = system.player_cast(skill_id, facing)
	var err := String(system.get_last_error())
	if events.is_empty() and err != "":
		_float_text(player_node.position + Vector2(0, -70), err, Color(0.95, 0.55, 0.45))
		return
	_consume_events(events)


func _consume_events(events: Array) -> void:
	for e in events:
		var d: Dictionary = e
		var kind := String(d.get("kind", ""))
		match kind:
			"damage":
				var uid := String(d.get("target", ""))
				var amt := int(d.get("amount", 0))
				var crit := bool(d.get("crit", false))
				_show_damage(uid, amt, crit)
			"heal":
				var uid2 := String(d.get("target", ""))
				_show_heal(uid2, int(d.get("amount", 0)))
			"died":
				var uid3 := String(d.get("target", ""))
				_on_unit_died(uid3)
			"victory":
				pass
			"defeat":
				pass


func _unit_pos(uid: String) -> Vector2:
	if uid == "player" and player_node != null:
		return player_node.position
	if _unit_views.has(uid):
		var n: Node2D = _unit_views[uid]["node"]
		if is_instance_valid(n):
			return n.position
	return Vector2.ZERO


func _show_damage(uid: String, amount: int, crit: bool) -> void:
	var pos := _unit_pos(uid) + Vector2(0, -60)
	var col := Color(1.0, 0.42, 0.34) if crit else Color(1.0, 0.86, 0.72)
	var txt := ("%d!" % amount) if crit else str(amount)
	_float_text(pos, txt, col, 18 if crit else 15)


func _show_heal(uid: String, amount: int) -> void:
	_float_text(_unit_pos(uid) + Vector2(0, -60), "+%d" % amount, Color(0.52, 0.92, 0.56))


func _float_text(pos: Vector2, text: String, color: Color, size: int = 15) -> void:
	if _toast_layer == null:
		return
	var lbl := Util.label(text, size, color)
	lbl.position = pos + Vector2(-20, 0)
	lbl.size = Vector2(90, 22)
	lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_toast_layer.add_child(lbl)
	var tw := create_tween()
	tw.set_parallel(true)
	tw.tween_property(lbl, "position:y", lbl.position.y - 34, 0.7)
	tw.tween_property(lbl, "modulate:a", 0.0, 0.7)
	tw.chain().tween_callback(lbl.queue_free)


func _on_unit_died(uid: String) -> void:
	if _unit_views.has(uid):
		var v: Dictionary = _unit_views[uid]
		var n: Node2D = v["node"]
		if is_instance_valid(n):
			_float_text(n.position + Vector2(0, -50), "击倒", Color(0.98, 0.80, 0.36), 17)
			var tw := create_tween()
			tw.tween_property(n, "modulate:a", 0.0, 0.45)
			tw.tween_callback(n.queue_free)


func _update_hud() -> void:
	var p = system.get_player()
	if p == null:
		return
	if _hp_bar != null:
		_hp_bar.max_value = max(1, int(p.get_field("max_hp")))
		_hp_bar.value = int(p.get_field("hp"))
	if _mp_bar != null:
		_mp_bar.max_value = max(1, int(p.get_field("max_mp")))
		_mp_bar.value = int(p.get_field("mp"))

	# 招式 CD
	if _skill_labels.size() >= 1:
		_update_cd_label(_skill_labels[0], p, "")
	for i in range(1, _skill_labels.size()):
		var sid := String(_skill_slots[i - 1]) if i - 1 < _skill_slots.size() else ""
		_update_cd_label(_skill_labels[i], p, sid)

	# 敌人血条
	for uid in _unit_views.keys():
		var v: Dictionary = _unit_views[uid]
		var u = system.find_unit(uid)
		var bar: ProgressBar = v["bar"]
		if u != null and is_instance_valid(bar):
			bar.max_value = max(1, int(u.get_field("max_hp")))
			bar.value = int(u.get_field("hp"))


func _update_cd_label(lbl: Label, p: Object, skill_id: String) -> void:
	if not is_instance_valid(lbl):
		return
	if skill_id == "":
		lbl.text = ""
		return
	var cd := float(p.get_skill_cd(skill_id))
	if cd > 0.05:
		lbl.text = "%.1f" % cd
	else:
		lbl.text = ""


func _on_battle_end() -> void:
	if _finished:
		return
	_finished = true
	var victory := bool(system.is_victory())
	var result := {"victory": victory, "exp": 0, "silver": 0, "drops": []}
	if victory:
		var drops: Array = system.settle()
		result["drops"] = drops
	if world != null and world.has_method("set_combat_active"):
		world.set_combat_active(false)
	battle_finished.emit(victory, result)
	# 清理敌人节点
	for uid in _unit_views.keys():
		var n: Node2D = _unit_views[uid]["node"]
		if is_instance_valid(n):
			n.queue_free()
	_unit_views.clear()
	enemy_nodes.clear()
	if _hud != null and is_instance_valid(_hud):
		_hud.queue_free()
	queue_free()
