extends Control
## 战斗界面（半即时 ATB）
## 全代码构建。所有规则在 C++ CangHaiBattleSystem；本脚本只做「取数据→画」「收输入→调方法」。
##
## C++ 缺失时的降级：用一个极简的自动战斗模拟，保证剧情流程能走通（不会卡死）。

const Util = preload("res://scripts/core/util.gd")
const Fb = preload("res://scripts/core/fallback.gd")
const Chibi = preload("res://scripts/core/chibi_sprite.gd")

# 站位（像素坐标，1280×720 基准）
#
# 布局分区（严格不重叠）：
#   ┌ 上部 y 60..430   ：单位区（我方偏左、敌方偏右，形成对峙）
#   ├ 左下 y 470..686  ：战报日志（x 16..296）
#   └ 底部 y 470..690  ：招式面板（x 316..1010）
#
# 单位 holder 尺寸 140×200（精灵 y 6..166、行动条 y 160、血条 y 172、血量字 y 184），
# 所以锚点 y 必须 ≤ 230，才能保证底部（锚点+200）不超过 430。
const ALLY_ANCHOR := Vector2(196, 186)
const ALLY_SPACING := 132.0
const ENEMY_ANCHOR := Vector2(836, 128)
const ENEMY_SPACING := 142.0

const LOG_MAX_LINES := 40

var battle: Object = null
var battle_key := ""
var cfg: Dictionary = {}

# --- UI 节点 ---
var _bg: TextureRect
var _bg_fallback: ColorRect
var _unit_layer: Control
var _log_panel: Panel
var _log_label: RichTextLabel
var _skill_panel: Panel
var _skill_list: VBoxContainer
var _target_tip: Label
var _title_label: Label
var _hint_label: Label
var _hint_bg: Panel
var _turn_label: Label

# --- 单位视觉 ---
# unit_id -> {root:Control, hp_bar:ProgressBar, hp_text:Label, gauge:ProgressBar, sprite:TextureRect}
var _unit_views: Dictionary = {}

var _finished := false
var _waiting_input := false
var _selected_skill := ""
var _selecting_target := false
var _log_lines: Array = []
var _log_dirty := false

# 降级模拟状态
var _fb_mode := false
var _fb_t := 0.0


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	if has_method("set_anchors_and_offsets_preset"):
		set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	process_mode = Node.PROCESS_MODE_PAUSABLE
	# 防重入：_ready 只跑一次（避免日志出现三条「战斗开始！」）
	if _inited:
		return
	_inited = true

	var g := get_node_or_null("/root/Game")
	if g == null:
		push_error("[Battle] 无 Game autoload")
		return

	battle_key = String(g.get_meta("battle_key", ""))
	if battle_key == "":
		battle_key = String(g.pending_battle)
	if battle_key == "":
		battle_key = "chicken_dogs"
	cfg = g.get_battle_config(battle_key)
	if cfg.is_empty():
		cfg = {
			"party": ["player"], "enemies": ["yegou"],
			"bg": "res://assets/bg/battle_bg_forest.png",
			"title": "遭遇战", "on_victory_dialogue": "", "report_kind": "kill",
		}
	# 用完就清掉，避免下次进来读错阵容
	g.set_meta("battle_key", "")

	_build_ui()
	_setup_battle()


var _inited := false


# =====================================================================
#  UI 构建
# =====================================================================
func _build_ui() -> void:
	# --- 背景 ---
	_bg_fallback = ColorRect.new()
	_bg_fallback.color = Color("1d2620")
	_bg_fallback.set_anchors_preset(Control.PRESET_FULL_RECT)
	if _bg_fallback.has_method("set_anchors_and_offsets_preset"):
		_bg_fallback.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_bg_fallback.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_bg_fallback)

	var bg_tex := Util.tex(String(cfg.get("bg", "")))
	if bg_tex != null:
		_bg = TextureRect.new()
		_bg.texture = bg_tex
		_bg.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		_bg.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		_bg.set_anchors_preset(Control.PRESET_FULL_RECT)
		if _bg.has_method("set_anchors_and_offsets_preset"):
			_bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		_bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(_bg)

	# 顶部/底部渐变遮罩，让 UI 文字可读
	_gradient_strip(true)
	_gradient_strip(false)

	# --- 单位层 ---
	_unit_layer = Control.new()
	_unit_layer.set_anchors_preset(Control.PRESET_FULL_RECT)
	if _unit_layer.has_method("set_anchors_and_offsets_preset"):
		_unit_layer.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_unit_layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_unit_layer)

	# --- 标题 ---
	_title_label = Util.label(String(cfg.get("title", "战斗")), 28, Util.GOLD_LIGHT)
	_title_label.position = Vector2(0, 20)
	_title_label.size = Vector2(1280, 40)
	_title_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add_child(_title_label)

	# --- 战斗日志（左下）---
	# 单位区下限 430 → 日志从 470 起；底部提示条在 674，日志底边到 664。
	var log_top := 470.0
	var log_h := 664.0 - log_top
	_log_panel = Util.panel("res://assets/ui/panel_main.png",
			Color(0.05, 0.05, 0.07, 0.80), Color(0.42, 0.36, 0.20), 0.42)
	_log_panel.position = Vector2(16, log_top)
	_log_panel.size = Vector2(280, log_h)
	_log_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_log_panel)

	var log_title := Util.label("战 报", 15, Util.GOLD)
	log_title.position = Vector2(10, 4)
	log_title.size = Vector2(120, 20)
	_log_panel.add_child(log_title)

	_log_label = RichTextLabel.new()
	_log_label.bbcode_enabled = true
	_log_label.scroll_active = true
	_log_label.scroll_following = true
	_log_label.position = Vector2(10, 26)
	_log_label.size = Vector2(260, log_h - 36)
	_log_label.add_theme_font_size_override("normal_font_size", 14)
	_log_label.add_theme_color_override("default_color", Color(0.84, 0.81, 0.73))
	_log_label.add_theme_constant_override("line_separation", 4)
	_log_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_log_panel.add_child(_log_label)

	# --- 回合 / 提示（右上）---
	_turn_label = Util.label("", 17, Color(0.72, 0.68, 0.58))
	_turn_label.position = Vector2(1280 - 220, 70)
	_turn_label.size = Vector2(200, 26)
	_turn_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	add_child(_turn_label)

	# --- 招式面板（底部中右，默认隐藏）---
	# 左侧 16..296 被「战报」日志占用，面板从 306 开始，避免重叠。
	# 单位区下限约 y=386（我方锚点 186 + holder 200），血条在 358..382，
	# 所以面板从 424 起是安全的；底部到 660（提示条在 674）。
	# 列表区 188px 高，按钮 34px + 间距 5 → 放得下 4~5 项（多了滚动）。
	_skill_panel = Util.panel("res://assets/ui/panel_dialogue.png",
			Color(0.06, 0.06, 0.08, 0.94), Util.GOLD_DARK, 0.42)
	# 面板从 y=396 起、高 268：底部留出操作提示条，顶部不挡住主角血条。
	# 高度计算见下方 scroll.size 注释 —— 要保证常见 4~5 个招式能一次看全。
	_skill_panel.position = Vector2(306, 396)
	_skill_panel.size = Vector2(688, 268)
	_skill_panel.visible = false
	_skill_panel.clip_contents = true    # 超出面板的按钮必须被裁掉
	add_child(_skill_panel)

	# 招式列表放进 ScrollContainer，招式多时滚动
	# 高度 = 面板高 268 - 顶部 34 - 底部留白 14 = 220
	# 按钮 34 + 间距 5 => 5 个约 190，6 个约 229 —— 5 个稳、6 个起滚动
	var scroll := ScrollContainer.new()
	scroll.position = Vector2(14, 34)
	scroll.size = Vector2(446, 220)
	scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.add_theme_stylebox_override("panel", Util.box(Color(0, 0, 0, 0)))
	_skill_panel.add_child(scroll)

	_skill_list = VBoxContainer.new()
	_skill_list.add_theme_constant_override("separation", 5)
	_skill_list.custom_minimum_size = Vector2(430, 0)
	scroll.add_child(_skill_list)

	var sp_title := Util.label("选择招式", 20, Util.GOLD_LIGHT)
	sp_title.position = Vector2(16, 6)
	sp_title.size = Vector2(160, 26)
	_skill_panel.add_child(sp_title)

	# 招式详情：放在标题行右侧的同一行，不再压在按钮旁边
	_target_tip = Util.label("", 14, Color(0.78, 0.74, 0.62))
	_target_tip.position = Vector2(180, 9)
	_target_tip.size = Vector2(490, 22)
	_target_tip.autowrap_mode = TextServer.AUTOWRAP_OFF
	_target_tip.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_target_tip.clip_text = true
	_skill_panel.add_child(_target_tip)

	# --- 底部操作提示（加金色底条，醒目）---
	_hint_bg = Panel.new()
	_hint_bg.add_theme_stylebox_override("panel",
			Util.box(Color(0.08, 0.07, 0.05, 0.90), Util.GOLD_DARK, 6, 2))
	_hint_bg.position = Vector2(320, 674)
	_hint_bg.size = Vector2(640, 34)
	_hint_bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_hint_bg)

	_hint_label = Util.label("", 16, Util.GOLD_LIGHT)
	_hint_label.position = Vector2(320, 679)
	_hint_label.size = Vector2(640, 24)
	_hint_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_hint_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	add_child(_hint_label)
	_hint_bg.visible = false


func _gradient_strip(top: bool) -> void:
	var gt := GradientTexture2D.new()
	gt.width = 4
	gt.height = 64
	var grad := Gradient.new()
	if top:
		grad.set_color(0, Color(0, 0, 0, 0.62))
		grad.set_color(1, Color(0, 0, 0, 0))
	else:
		grad.set_color(0, Color(0, 0, 0, 0))
		grad.set_color(1, Color(0, 0, 0, 0.75))
	gt.gradient = grad
	gt.fill_from = Vector2(0, 0)
	gt.fill_to = Vector2(0, 1)

	var tr := TextureRect.new()
	tr.texture = gt
	tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tr.stretch_mode = TextureRect.STRETCH_SCALE
	tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	tr.set_anchors_preset(Control.PRESET_TOP_WIDE if top else Control.PRESET_BOTTOM_WIDE)
	if tr.has_method("set_anchors_and_offsets_preset"):
		tr.set_anchors_and_offsets_preset(Control.PRESET_TOP_WIDE if top else Control.PRESET_BOTTOM_WIDE)
	if top:
		tr.offset_top = 0
		tr.offset_bottom = 110
	else:
		tr.offset_top = -150
		tr.offset_bottom = 0
	add_child(tr)


# =====================================================================
#  战斗初始化
# =====================================================================
func _setup_battle() -> void:
	var g := get_node_or_null("/root/Game")
	if ClassDB.class_exists("CangHaiBattleSystem"):
		battle = ClassDB.instantiate("CangHaiBattleSystem")
	else:
		battle = Fb.FbBattleSystem.new()
		_fb_mode = true

	if battle == null:
		push_error("[Battle] 无法创建 BattleSystem")
		_abort_battle()
		return

	battle.name = "BattleSystem"
	add_child(battle)

	if battle.has_method("setup"):
		var party: Array = []
		for p in cfg.get("party", ["player"]):
			party.append(String(p))
		var enemies: Array = []
		for e in cfg.get("enemies", ["yegou"]):
			enemies.append(String(e))
		battle.setup(party, enemies, g.db, g.gs)

	_connect_battle_signals()

	# 建单位视觉
	_build_unit_views()

	if battle.has_method("start"):
		battle.start()


func _abort_battle() -> void:
	_finished = true
	var g := get_node_or_null("/root/Game")
	if g != null:
		g.finish_battle(battle_key, false)


func _connect_battle_signals() -> void:
	var map := {
		"battle_started": Callable(self, "_on_battle_started"),
		"turn_ready": Callable(self, "_on_turn_ready"),
		"action_performed": Callable(self, "_on_action_performed"),
		"unit_damaged": Callable(self, "_on_unit_damaged"),
		"unit_healed": Callable(self, "_on_unit_healed"),
		"unit_died": Callable(self, "_on_unit_died"),
		"log_added": Callable(self, "_on_log_added"),
		"battle_finished": Callable(self, "_on_battle_finished"),
	}
	for sig in map.keys():
		if battle.has_signal(sig):
			battle.connect(sig, map[sig])


# =====================================================================
#  单位视觉
# =====================================================================
func _unit_views_data() -> Array:
	var out: Array = []
	if battle == null:
		return out
	if battle.has_method("get_allies"):
		for u in battle.get_allies():
			out.append({"unit": u, "ally": true})
	if battle.has_method("get_enemies"):
		for u in battle.get_enemies():
			out.append({"unit": u, "ally": false})
	return out


func _build_unit_views() -> void:
	for c in _unit_layer.get_children():
		c.queue_free()
	_unit_views.clear()

	var data := _unit_views_data()
	var ai := 0
	var ei := 0
	for d in data:
		var u: Object = d["unit"]
		var is_ally: bool = d["ally"]
		var pos: Vector2
		if is_ally:
			pos = ALLY_ANCHOR + Vector2(-ALLY_SPACING * 0.4 * ai, ALLY_SPACING * 0.5 * ai)
			ai += 1
		else:
			pos = ENEMY_ANCHOR + Vector2(ENEMY_SPACING * ei, -ENEMY_SPACING * 0.28 * ei)
			ei += 1
		_make_unit_view(u, is_ally, pos)


func _make_unit_view(u: Object, is_ally: bool, pos: Vector2) -> void:
	var uid := u_id(u)
	var holder := Control.new()
	holder.name = "U_" + uid
	holder.position = pos
	holder.size = Vector2(140, 200)
	holder.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_unit_layer.add_child(holder)

	# 立绘/小人
	# 注意：角色是 384×480 的 4×4 spritesheet，必须用 AtlasTexture 裁单帧 96×120，
	#       否则整张 16 帧图会挤在一起变成一团马赛克。敌人是 96×120 单帧，整图即可。
	#       裁剪逻辑统一在 chibi_sprite.gd 里（is_sheet() 自动判断要不要切）。
	var sprite_path := u_sprite(u)
	var tex_ := Chibi.make_texture(sprite_path, "down", 0)
	var tr: TextureRect
	if tex_ != null:
		tr = TextureRect.new()
		tr.texture = tex_
		tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		tr.size = Vector2(128, 160)
		tr.position = Vector2(6, 6)
		tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
		holder.add_child(tr)
	else:
		# 占位：带描边的色块人形
		var r := ColorRect.new()
		r.color = Color("4a6ea8") if is_ally else Color("8a3a3a")
		r.size = Vector2(72, 110)
		r.position = Vector2(34, 34)
		r.mouse_filter = Control.MOUSE_FILTER_IGNORE
		holder.add_child(r)
		var rl := Util.label(u_name(u), 15, Util.PAPER)
		rl.position = Vector2(0, 52)
		rl.size = Vector2(140, 22)
		rl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		holder.add_child(rl)

	# 受击闪白用
	var flash := ColorRect.new()
	flash.color = Color(1, 1, 1, 0)
	flash.size = Vector2(128, 160)
	flash.position = Vector2(6, 6)
	flash.mouse_filter = Control.MOUSE_FILTER_IGNORE
	holder.add_child(flash)

	# 名字（用 display_name 的中文名，绝不用 unit.id）
	var nl := Util.label(u_name(u), 17,
			Util.GOLD_LIGHT if is_ally else Color(0.95, 0.72, 0.68))
	nl.position = Vector2(0, -22)
	nl.size = Vector2(140, 22)
	nl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	holder.add_child(nl)

	# 待机呼吸：轻微上下浮动，让画面不死板
	if tr != null:
		var bob := create_tween().set_loops()
		var base_y := tr.position.y
		var amp := 3.0 if is_ally else 2.5
		var dur := 1.1 + randf() * 0.4
		bob.tween_property(tr, "position:y", base_y + amp, dur).set_trans(Tween.TRANS_SINE)
		bob.tween_property(tr, "position:y", base_y, dur).set_trans(Tween.TRANS_SINE)

	# 血条
	var hp := Util.gauge("res://assets/ui/hp_bar_fill.png", "res://assets/ui/hp_bar_bg.png",
			Color("c0392b") if not is_ally else Color("3f9e5a"),
			Color(0.10, 0.08, 0.08, 0.9))
	hp.position = Vector2(14, 172)
	hp.size = Vector2(112, 11)
	hp.max_value = maxf(1.0, u_num(u, "max_hp", 1.0))
	hp.value = u_num(u, "hp", 1.0)
	holder.add_child(hp)

	var hpt := Util.label("%d/%d" % [int(u_num(u, "hp", 0.0)), int(u_num(u, "max_hp", 0.0))],
			12, Util.PAPER)
	hpt.position = Vector2(14, 184)
	hpt.size = Vector2(112, 16)
	hpt.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	holder.add_child(hpt)

	# 行动条（ATB）
	var gb := Util.gauge("res://assets/ui/gauge_fill.png", "res://assets/ui/gauge_bg.png",
			Util.GOLD, Color(0.10, 0.10, 0.10, 0.85))
	gb.position = Vector2(14, 160)
	gb.size = Vector2(112, 7)
	gb.max_value = 1000.0
	gb.value = u_num(u, "gauge", 0.0)
	holder.add_child(gb)

	# 选中光圈
	var ring := Panel.new()
	var rsb := Util.box(Color(0, 0, 0, 0), Util.GOLD, 10, 3)
	ring.add_theme_stylebox_override("panel", rsb)
	ring.position = Vector2(2, 20)
	ring.size = Vector2(136, 148)
	ring.visible = false
	ring.mouse_filter = Control.MOUSE_FILTER_IGNORE
	holder.add_child(ring)

	_unit_views[uid] = {
		"root": holder, "hp": hp, "hp_text": hpt, "gauge": gb,
		"sprite": tr, "flash": flash, "ring": ring, "name": nl, "unit": u,
	}


func _refresh_units() -> void:
	for uid in _unit_views.keys():
		var v: Dictionary = _unit_views[uid]
		var u: Object = v.get("unit")
		if u == null:
			u = _find_unit(String(uid))
		if u == null:
			continue
		var hp_bar: ProgressBar = v["hp"]
		hp_bar.max_value = maxf(1.0, u_num(u, "max_hp", 1.0))
		hp_bar.value = u_num(u, "hp", 0.0)
		(v["hp_text"] as Label).text = "%d/%d" % [
			int(u_num(u, "hp", 0.0)), int(u_num(u, "max_hp", 0.0))]
		var gb: ProgressBar = v["gauge"]
		gb.value = u_num(u, "gauge", 0.0)

		var holder: Control = v["root"]
		var alive := u_bool(u, "is_alive", true)
		holder.modulate = Color(1, 1, 1, 1) if alive else Color(0.35, 0.35, 0.35, 0.55)


func _find_unit(uid: String) -> Object:
	if battle == null:
		return null
	for arr in [battle.get_allies(), battle.get_enemies()]:
		for u in arr:
			if u_id(u) == uid:
				return u
	return null


func _all_units() -> Array:
	var out: Array = []
	if battle == null:
		return out
	out.append_array(battle.get_allies())
	out.append_array(battle.get_enemies())
	return out


# =====================================================================
#  单位字段安全读取
#  C++ 的 CangHaiBattleUnit 只给了一部分字段绑 ADD_PROPERTY（如 sprite / portrait
#  只有 get_sprite()/get_portrait() 方法，没有属性）。所以统一走"属性→方法→to_dict"三级回退。
# =====================================================================
func u_str(u: Object, prop: String, method: String, default_value: String = "") -> String:
	if u == null:
		return default_value
	# 1) 直接属性（GDScript 对象 / 已绑定的 C++ 属性）
	if u.get(prop) != null:
		return String(u.get(prop))
	# 2) 方法
	if u.has_method(method):
		var v: Variant = u.call(method)
		if v != null:
			return String(v)
	# 3) to_dict 兜底
	if u.has_method("to_dict"):
		var d: Variant = u.call("to_dict")
		if d is Dictionary and (d as Dictionary).has(prop):
			return String((d as Dictionary)[prop])
	return default_value


func u_num(u: Object, prop: String, default_value: float = 0.0) -> float:
	if u == null:
		return default_value
	var v: Variant = u.get(prop)
	if v == null:
		return default_value
	if v is int or v is float:
		return float(v)
	if v is String and (v as String).is_valid_float():
		return float(v)
	return default_value


func u_bool(u: Object, prop: String, default_value: bool = true) -> bool:
	if u == null:
		return default_value
	var v: Variant = u.get(prop)
	if v == null:
		return default_value
	return bool(v)


func u_id(u: Object) -> String:
	return u_str(u, "id", "get_id_str")


func u_name(u: Object) -> String:
	return u_str(u, "display_name", "get_display_name")


func u_sprite(u: Object) -> String:
	return u_str(u, "sprite", "get_sprite")


# =====================================================================
#  主循环
# =====================================================================
func _process(delta: float) -> void:
	if _finished or battle == null:
		return

	if not bool(battle.is_finished()):
		if battle.has_method("tick"):
			battle.tick(delta)

	# 行动条 / 血量每帧刷新（纯 UI 读，开销小）
	_refresh_units()

	if _log_dirty:
		_sync_log()
		_log_dirty = false

	if _fb_mode:
		_fb_tick(delta)
		return

	# 玩家输入等待
	var waiting: bool = battle.is_waiting_player_input()
	if waiting and not _waiting_input:
		_waiting_input = true
		_open_skill_panel()
	elif not waiting and _waiting_input and not _selecting_target:
		_waiting_input = false
		_skill_panel.visible = false

	if waiting:
		var actor: Object = battle.get_actor()
		if actor != null:
			_turn_label.text = "%s 回合" % u_name(actor)
			_highlight_actor(u_id(actor))


func _highlight_actor(uid: String) -> void:
	for u in _unit_views.keys():
		var v: Dictionary = _unit_views[u]
		(v["ring"] as Panel).visible = (String(u) == uid)


# =====================================================================
#  招式面板
# =====================================================================
func _open_skill_panel() -> void:
	for c in _skill_list.get_children():
		c.queue_free()

	var actor: Object = battle.get_actor()
	if actor == null:
		return

	_skill_panel.visible = true
	_target_tip.text = ""
	_title_label.text = String(cfg.get("title", "战斗"))

	var skills: Array = []
	if battle.has_method("get_actor_skills"):
		skills = battle.get_actor_skills()
	elif actor.has_method("get_skills"):
		for sid in actor.get_skills():
			var d: Dictionary = get_node("/root/Game").db.get_skill(String(sid))
			d["id"] = String(sid)
			skills.append(d)

	if skills.is_empty():
		# 没有招式：直接普通攻击
		var b := Util.button("普通攻击", 20)
		b.custom_minimum_size = Vector2(400, 34)
		b.pressed.connect(_on_skill_chosen.bind("basic"))
		_skill_list.add_child(b)
	else:
		for s in skills:
			var sd: Dictionary = s
			var sid := String(sd.get("id", ""))
			var nm := String(sd.get("name", sid))
			var cost := int(sd.get("mp_cost", 0))
			# C++ 的 get_actor_skills() 用的是 "affordable"，兜底实现用 "usable"
			var usable := true
			if sd.has("affordable"):
				usable = bool(sd["affordable"])
			elif sd.has("usable"):
				usable = bool(sd["usable"])
			var label_txt := nm
			if cost > 0:
				label_txt += "   （内力 %d）" % cost
			else:
				label_txt += "   （无消耗）"
			if not usable:
				label_txt += "  [内力不足]"

			var b := Util.button(label_txt, 19)
			b.custom_minimum_size = Vector2(400, 34)
			b.alignment = HORIZONTAL_ALIGNMENT_LEFT
			b.disabled = not usable

			# 招式图标（优先用 C++ 给的 icon，其次按 skill_<id>.png 约定）
			var icon_path := String(sd.get("icon", ""))
			if icon_path == "":
				icon_path = "res://assets/ui/skill_%s.png" % sid
			var icon := Util.tex(icon_path)
			if icon != null:
				b.icon = icon
				b.expand_icon = true
				b.add_theme_constant_override("icon_max_width", 32)
				b.add_theme_constant_override("h_separation", 10)

			if sd.has("desc") and String(sd.get("desc", "")) != "":
				b.tooltip_text = String(sd.get("desc", ""))

			b.pressed.connect(_on_skill_chosen.bind(sid))
			b.mouse_entered.connect(_show_skill_info.bind(sd))
			_skill_list.add_child(b)

	# 防御/逃跑
	var def_btn := Util.button("凝 神 蓄 势（防御，回复行动条）", 17)
	def_btn.custom_minimum_size = Vector2(400, 32)
	def_btn.pressed.connect(_on_skill_chosen.bind("__defend"))
	_skill_list.add_child(def_btn)

	# 逃跑：BOSS 战不给逃（C++ try_flee 会拒绝，这里也不必要地给按钮）
	if battle_key != "boss_night" and battle != null and battle.has_method("try_flee"):
		var flee_btn := Util.button("退 走（尝试脱离战斗）", 17)
		flee_btn.custom_minimum_size = Vector2(400, 30)
		flee_btn.pressed.connect(_on_flee)
		_skill_list.add_child(flee_btn)

	_set_hint("点击招式 → 点击目标 → 确认     [Esc] 取消")


func _show_skill_info(sd: Dictionary) -> void:
	var parts: Array = []
	if sd.has("desc") and String(sd.get("desc", "")) != "":
		parts.append(String(sd["desc"]))
	var t := String(sd.get("type", ""))
	var tmap := {"external": "外功", "internal": "内功", "light": "轻功"}
	if tmap.has(t):
		parts.append("类型：" + tmap[t])
	var el := String(sd.get("element", ""))
	var emap := {"gang": "刚", "rou": "柔", "xun": "迅"}
	if emap.has(el):
		parts.append("属性：" + emap[el])
	if sd.has("power"):
		parts.append("威力：%d" % int(sd["power"]))
	if sd.has("mp_cost") and int(sd["mp_cost"]) > 0:
		parts.append("内力消耗：%d" % int(sd["mp_cost"]))
	var tgmap := {"single": "单体", "all_enemy": "全体敌方", "self": "自身", "ally": "我方单体"}
	if tgmap.has(String(sd.get("target", ""))):
		parts.append("目标：" + tgmap[String(sd.get("target", ""))])
	_target_tip.text = "\n".join(parts)


func _on_skill_chosen(skill_id: String) -> void:
	if _finished:
		return
	_selected_skill = skill_id
	_selecting_target = true
	_skill_panel.visible = false
	_set_hint("点击高亮的目标（或按 1-9 选择）")

	if skill_id == "__defend":
		_do_defend()
		return

	if skill_id != "basic" and battle.has_method("select_skill"):
		battle.select_skill(skill_id)

	# 自身目标类型：直接确认
	var sd: Dictionary = _skill_data(skill_id)
	if String(sd.get("target", "")) == "self":
		_do_confirm()
		return

	_mark_valid_targets()


func _skill_data(sid: String) -> Dictionary:
	var g := get_node_or_null("/root/Game")
	if g == null or g.db == null:
		return {}
	return g.db.get_skill(sid)


func _mark_valid_targets() -> void:
	var valid: Array = []
	if battle.has_method("get_valid_targets"):
		valid = battle.get_valid_targets()
	else:
		# 默认：敌方全体
		valid = battle.get_enemies()

	for u in _unit_views.keys():
		var v: Dictionary = _unit_views[u]
		var ring: Panel = v["ring"]
		var is_valid := false
		for t in valid:
			if u_id(t) == String(u) and u_bool(t, "is_alive", true):
				is_valid = true
				break
		ring.visible = is_valid
		if is_valid:
			ring.add_theme_stylebox_override("panel",
					Util.box(Color(0, 0, 0, 0), Color("ffd966"), 10, 3))

	# 给合法目标挂 click 区域
	_enable_target_click(valid)


var _target_btns: Array = []


func _enable_target_click(valid: Array) -> void:
	_clear_target_btns()
	for t in valid:
		if not u_bool(t, "is_alive", true):
			continue
		var v: Dictionary = _unit_views.get(u_id(t), {})
		if v.is_empty():
			continue
		var holder: Control = v["root"]
		var btn := Button.new()
		btn.flat = true
		btn.position = Vector2(0, 0)
		btn.size = Vector2(140, 200)
		btn.mouse_filter = Control.MOUSE_FILTER_STOP
		btn.pressed.connect(_on_target_picked.bind(u_id(t)))
		holder.add_child(btn)
		# 注意：这里必须用 holder.move_child()，不是 self.move_child()
		# （btn 是 holder 的子节点，不是 battle 控制器的子节点）
		holder.move_child(btn, holder.get_child_count() - 1)
		_target_btns.append(btn)


func _clear_target_btns() -> void:
	for b in _target_btns:
		if is_instance_valid(b):
			b.queue_free()
	_target_btns.clear()


func _on_target_picked(uid: String) -> void:
	if _finished:
		return
	if battle.has_method("select_target"):
		battle.select_target(uid)
	_do_confirm()


func _do_confirm() -> void:
	_clear_target_btns()
	_selecting_target = false
	_waiting_input = false
	if battle.has_method("confirm_action"):
		battle.confirm_action()
	_set_hint("")
	_skill_panel.visible = false


func _do_defend() -> void:
	_clear_target_btns()
	_selecting_target = false
	_waiting_input = false
	var actor: Object = battle.get_actor()
	if actor != null and battle.has_method("confirm_action"):
		# 契约里没有"防御"，用 cancel + 直接推进；若 C++ 支持 select_skill("__defend") 则用之
		if battle.has_method("defend"):
			battle.call("defend")
		else:
			battle.cancel_action()
			_battle_log("%s 凝神蓄势。" % u_name(actor), Util.DIM)
	_set_hint("")
	_skill_panel.visible = false


## 尝试逃跑（C++ try_flee 返回 bool）
func _on_flee() -> void:
	_clear_target_btns()
	_selecting_target = false
	_waiting_input = false
	_skill_panel.visible = false
	if battle == null or not battle.has_method("try_flee"):
		return
	var ok: bool = bool(battle.try_flee())
	if ok:
		_battle_log("你退出了战斗。", Util.GOLD)
		_finished = true
		var g := get_node_or_null("/root/Game")
		if g != null:
			g.call_deferred("finish_battle", battle_key, false)
	else:
		_battle_log("退路被封死了，逃不掉。", Color(0.85, 0.6, 0.45))
		_set_hint("")


# =====================================================================
#  战斗信号
# =====================================================================
## C++ 的 battle_started 信号 / 兜底实现都会调到这里。
## 只记一次，避免日志出现两条「战斗开始！」。
func _on_battle_started() -> void:
	if _battle_started_logged:
		return
	_battle_started_logged = true
	_battle_log("战斗开始！", Util.GOLD)


var _battle_started_logged := false


func _on_turn_ready(unit_id: String) -> void:
	var u := _find_unit(unit_id)
	if u != null:
		_battle_log("%s 行动条已满。" % u_name(u), Color(0.72, 0.78, 0.90))


func _on_action_performed(actor_id: String, skill_id: String, targets: Array) -> void:
	var a := _find_unit(actor_id)
	var an := u_name(a) if a != null else actor_id
	var sd := _skill_data(skill_id)
	var sn := String(sd.get("name", skill_id))
	if skill_id == "basic":
		sn = "普通攻击"
	_battle_log("%s 使出「%s」。" % [an, sn], Color(0.92, 0.88, 0.72))

	# 按招式播对应技能特效（见 SKILL_FX 映射）
	var av: Dictionary = _unit_views.get(actor_id, {})
	if not av.is_empty():
		var holder: Control = av["root"]
		var is_player := true
		if a != null and a.get("is_player") != null:
			is_player = bool(a.get("is_player"))
		var dir := 1.0 if is_player else -1.0
		var fx := String(SKILL_FX.get(skill_id, "fx_slash"))
		var base := holder.position + (holder.get("size") as Vector2) * 0.5
		# 出招者在左、目标在右时，特效往右推；反过来往左推
		_play_fx(fx, base + Vector2(64.0 * dir, -8.0))


func _on_unit_damaged(unit_id: String, damage: int, element: String) -> void:
	var u := _find_unit(unit_id)
	var n := u_name(u) if u != null else unit_id
	var col := Color(0.95, 0.55, 0.50)
	_battle_log("%s 受到 %d 点伤害。" % [n, damage], col)

	# 飘伤害数字 + 闪白 + 抖动 + 打击特效
	var v: Dictionary = _unit_views.get(unit_id, {})
	if not v.is_empty():
		var holder: Control = v["root"]
		_popup_damage(holder, damage, col)
		_flash_unit(v, Color(1, 0.35, 0.35, 0.85))
		_shake_view(holder, 8.0)
		_play_fx("fx_hit", holder.position + (holder.get("size") as Vector2) * 0.5 + Vector2(0, -26))


## 设置底部操作提示（空字符串 = 隐藏提示条）
func _set_hint(text: String, color: Color = Util.GOLD_LIGHT) -> void:
	if _hint_label == null:
		return
	_hint_label.text = text
	_hint_label.add_theme_color_override("font_color", color)
	if _hint_bg != null and is_instance_valid(_hint_bg):
		_hint_bg.visible = (text != "")


## 播放一个一次性特效贴图（用完自动消失）
func _spawn_fx(path: String, at: Vector2, start_scale: float = 1.0, dur: float = 0.3) -> void:
	var tex_ := Util.tex(path)
	if tex_ == null:
		return
	var s := Sprite2D.new()
	s.texture = tex_
	s.position = at
	s.z_index = 1000
	s.scale = Vector2(start_scale * 0.7, start_scale * 0.7)
	_unit_layer.add_child(s)
	var tw := create_tween()
	tw.set_parallel(true)
	tw.tween_property(s, "scale", Vector2(start_scale * 1.25, start_scale * 1.25), dur)
	tw.tween_property(s, "modulate:a", 0.0, dur)
	tw.chain().tween_callback(s.queue_free)


# ---------------------------------------------------------------- 逐帧技能特效
#
# `godot/assets/fx/fx_*.png` 由 `tools/art/gen_fx.py` 生成，每张是 8 帧横向排布
# （2048x256，单帧 256x256）。这里切成 SpriteFrames 逐帧播放，
# 比原来「单张图淡出」有真正的演出感（刀光扫过 / 冲击环扩散 / 毒雾翻涌）。
const FX_DIR := "res://assets/fx/"
const FX_SHEET_W := 2048
const FX_FRAME := 256
const FX_COUNT := 8

## 特效缓存：name -> SpriteFrames
var _fx_cache: Dictionary = {}

## 特效名 → 播放参数（fps、缩放、偏移倍率、是否跟随单位）
const FX_PRESET := {
	# 剑法：大刀光，从出招者身前扫出
	"fx_slash": {"fps": 26.0, "scale": 1.15, "offset": Vector2(64, -16), "dur": 0.30},
	# 掌法/拳劲：冲击环，稍微大一点，出现在双方之间
	"fx_thrust": {"fps": 24.0, "scale": 1.25, "offset": Vector2(70, -6), "dur": 0.33},
	# 毒：地面翻涌的雾
	"fx_poison": {"fps": 18.0, "scale": 1.05, "offset": Vector2(0, 40), "dur": 0.44},
	# 治疗：脚下的绿光环
	"fx_heal": {"fps": 20.0, "scale": 1.00, "offset": Vector2(0, 34), "dur": 0.40},
	# 轻功：横向残影
	"fx_step": {"fps": 30.0, "scale": 1.10, "offset": Vector2(0, -6), "dur": 0.27},
	# 受击迸溅
	"fx_hit": {"fps": 28.0, "scale": 0.85, "offset": Vector2(0, -30), "dur": 0.28},
}

## 招式 id → 特效
const SKILL_FX := {
	"liuyun_zhan": "fx_slash",
	"po_feng_jue": "fx_thrust",
	"canglang_jianqi": "fx_slash",
	"wutong_jianfa": "fx_slash",
	"qinggong_shanbu": "fx_step",
	"zhi_xue_jue": "fx_heal",
	"sixiang": "fx_hit",
	"shanzei_kan": "fx_slash",
	"yezhu_chong": "fx_thrust",
	"duzhang": "fx_thrust",
	"bianfu_si": "fx_slash",
	"duye_pen": "fx_poison",
	"kuanglong_zhan": "fx_slash",
	"yao_ji": "fx_poison",
}


## 取（并缓存）某个特效的 SpriteFrames
func _fx_frames(fx_name: String) -> SpriteFrames:
	if _fx_cache.has(fx_name):
		return _fx_cache[fx_name]
	var sf := SpriteFrames.new()
	sf.remove_animation("default")
	sf.add_animation("play")
	sf.set_animation_speed("play", float(FX_PRESET.get(fx_name, {}).get("fps", 24.0)))
	sf.set_animation_loop("play", false)
	var tex_ := Util.tex(FX_DIR + fx_name + ".png")
	if tex_ == null:
		return null
	for i in FX_COUNT:
		var at := AtlasTexture.new()
		at.atlas = tex_
		at.region = Rect2(i * FX_FRAME, 0, FX_FRAME, FX_FRAME)
		at.filter_clip = true
		sf.add_frame("play", at)
	_fx_cache[fx_name] = sf
	return sf


## 在指定屏幕位置播一个逐帧特效
func _play_fx(fx_name: String, at: Vector2, extra_scale: float = 1.0) -> void:
	var sf := _fx_frames(fx_name)
	if sf == null:
		return
	var p: Dictionary = FX_PRESET.get(fx_name, {})
	var spr := AnimatedSprite2D.new()
	spr.sprite_frames = sf
	spr.animation = "play"
	spr.centered = true
	spr.z_index = 1000
	var sc := float(p.get("scale", 1.0)) * extra_scale
	spr.scale = Vector2(sc, sc)
	spr.position = at + (p.get("offset", Vector2.ZERO) as Vector2) * extra_scale
	_unit_layer.add_child(spr)
	spr.play("play")
	var dur := float(p.get("dur", 0.32))
	# 播到 70% 后开始淡出，避免"啪"地消失
	var tw := create_tween()
	tw.tween_interval(dur * 0.70)
	tw.tween_property(spr, "modulate:a", 0.0, dur * 0.30)
	tw.tween_callback(spr.queue_free)


func _on_unit_died(unit_id: String) -> void:
	var u := _find_unit(unit_id)
	var n := u_name(u) if u != null else unit_id
	_battle_log("%s 倒下了。" % n, Color(0.85, 0.55, 0.55))
	var v: Dictionary = _unit_views.get(unit_id, {})
	if not v.is_empty():
		var holder: Control = v["root"]
		var tw := create_tween()
		tw.tween_property(holder, "modulate:a", 0.3, 0.5)


## C++ 有 unit_healed 信号：治疗飘绿字
func _on_unit_healed(unit_id: String, amount: int) -> void:
	var u := _find_unit(unit_id)
	var n := u_name(u) if u != null else unit_id
	_battle_log("%s 回复 %d 点气血。" % [n, amount], Color(0.6, 0.9, 0.6))
	var v: Dictionary = _unit_views.get(unit_id, {})
	if not v.is_empty():
		var holder: Control = v["root"]
		_popup_damage(holder, amount, Color(0.55, 0.95, 0.55))
		_flash_unit(v, Color(0.45, 1.0, 0.55, 0.7))
		_play_fx("fx_heal", holder.position + (holder.get("size") as Vector2) * 0.5 + Vector2(0, 20))


## C++ 的 log_added：把 C++ 侧战斗日志直接并进 UI 日志区
##
## 去重注意：C++ 与 GDScript 的文案标点可能不同（"！" vs "!"），
## 所以做「归一化」后再比较——去掉所有标点与空白，只比中文字/字母/数字。
func _on_log_added(text: String) -> void:
	var t := text.strip_edges()
	if t == "":
		return
	var norm := _normalize_log(t)
	for e in _log_lines:
		if _normalize_log(String(e.get("text", ""))) == norm:
			return
	_battle_log(t, Color(0.78, 0.76, 0.68))


## 归一化：只保留中文、字母、数字，用于日志去重比较
func _normalize_log(s: String) -> String:
	var out := ""
	for i in s.length():
		var ch := s.unicode_at(i)
		# 中日韩统一表意文字 / 字母 / 数字
		if (ch >= 0x4E00 and ch <= 0x9FFF) \
				or (ch >= 0x30 and ch <= 0x39) \
				or (ch >= 0x41 and ch <= 0x5A) \
				or (ch >= 0x61 and ch <= 0x7A):
			out += char(ch)
	return out


func _on_battle_finished(victory: bool, result: Dictionary) -> void:
	if _finished:
		return
	_finished = true
	_waiting_input = false
	_clear_target_btns()
	_skill_panel.visible = false
	_set_hint("")

	_battle_log("—— 战斗结束 ——", Util.GOLD)
	if victory:
		_battle_log("胜！", Color(0.95, 0.85, 0.45))
	else:
		_battle_log("败……", Color(0.85, 0.45, 0.45))

	# 注意：奖惩（exp/silver/drops）由 C++ BattleSystem 已写进 GameState，此处不重复结算
	await get_tree().create_timer(0.5).timeout
	_show_result(victory, result)


func _show_result(victory: bool, result: Dictionary) -> void:
	var panel := Util.panel("res://assets/ui/panel_main.png",
			Color(0.06, 0.06, 0.08, 0.96),
			Util.GOLD if victory else Color(0.6, 0.3, 0.3), 0.42)
	panel.position = Vector2(390, 200)
	panel.size = Vector2(500, 300)
	panel.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(panel)

	var title := Util.label("胜  利" if victory else "败  北", 42,
			Util.GOLD_LIGHT if victory else Color(0.85, 0.5, 0.5))
	title.position = Vector2(0, 18)
	title.size = Vector2(500, 52)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	panel.add_child(title)

	var lines: Array = []
	var exp := int(result.get("exp", 0))
	var silver := int(result.get("silver", 0))
	if exp > 0:
		lines.append("经验  +%d" % exp)
	if silver > 0:
		lines.append("银两  +%d" % silver)
	var drops: Array = result.get("drops", [])
	if not drops.is_empty():
		var g := get_node_or_null("/root/Game")
		var names: Array = []
		for d in drops:
			var dd: Dictionary = d if d is Dictionary else {"id": String(d)}
			var iid := String(dd.get("id", dd.get("item", "")))
			var cnt := int(dd.get("count", 1))
			var nm := iid
			if g != null and g.db != null:
				var it: Dictionary = g.db.get_item(iid)
				if not it.is_empty():
					nm = String(it.get("name", iid))
			names.append("%s ×%d" % [nm, cnt])
		if not names.is_empty():
			lines.append("获得：" + "、".join(names))

	if lines.is_empty():
		lines.append("（无收获）")

	var body := Util.label("\n".join(lines), 20, Util.PAPER)
	body.position = Vector2(0, 92)
	body.size = Vector2(500, 130)
	body.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	body.vertical_alignment = VERTICAL_ALIGNMENT_TOP
	panel.add_child(body)

	var btn := Util.button("继  续", 24)
	btn.position = Vector2(170, 232)
	btn.size = Vector2(160, 48)
	btn.pressed.connect(_exit_battle.bind(victory))
	panel.add_child(btn)
	btn.grab_focus()

	_set_hint("按 空格 / 回车 继续")
	_waiting_continue = {"victory": victory, "btn": btn}


var _waiting_continue: Dictionary = {}


func _exit_battle(victory: bool) -> void:
	if _finished and not _waiting_continue.is_empty():
		_waiting_continue = {}
	var g := get_node_or_null("/root/Game")
	if g == null:
		get_tree().change_scene_to_file("res://scenes/village/Village.tscn")
		return

	# 上报击杀事件给任务系统
	var kind := String(cfg.get("report_kind", "kill"))
	if victory and battle != null:
		var enemies: Array = game_enemy_ids()
		for eid in enemies:
			g.report_event(kind, String(eid), 1)

	# 剧情推进（含胜利后对话 / 回村）
	g.call_deferred("finish_battle", battle_key, victory)


func game_enemy_ids() -> Array:
	var out: Array = []
	for e in cfg.get("enemies", []):
		out.append(String(e))
	return out


# =====================================================================
#  反馈：伤害飘字 / 闪白 / 抖动
# =====================================================================
func _popup_damage(holder: Control, dmg: int, col: Color) -> void:
	if holder == null or not is_instance_valid(holder):
		return
	var l := Util.label(("-%d" % dmg) if dmg > 0 else "0", 34, col)
	l.position = Vector2(30, 40)
	l.size = Vector2(90, 44)
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.add_theme_constant_override("outline_size", 6)
	holder.add_child(l)
	var tw := create_tween()
	tw.set_parallel(true)
	tw.tween_property(l, "position:y", 0.0, 0.6)
	tw.tween_property(l, "modulate:a", 0.0, 0.7).set_delay(0.25)
	tw.chain().tween_callback(l.queue_free)


func _flash_unit(v: Dictionary, col: Color) -> void:
	var f: ColorRect = v.get("flash")
	if f == null or not is_instance_valid(f):
		return
	f.color = col
	var tw := create_tween()
	tw.tween_property(f, "color:a", 0.0, 0.28)


func _shake_view(holder: Control, amount: float) -> void:
	if holder == null or not is_instance_valid(holder):
		return
	var base: Vector2 = holder.position
	var tw := create_tween()
	for i in 3:
		tw.tween_property(holder, "position",
				base + Vector2(randf_range(-amount, amount), randf_range(-amount * 0.5, amount * 0.5)),
				0.045)
	tw.tween_property(holder, "position", base, 0.05)


# =====================================================================
#  战斗日志
# =====================================================================
func _battle_log(text: String, col: Color = Color(0.82, 0.79, 0.71)) -> void:
	# 同一条日志（归一化后相同）在连续两条内不重复记录
	if not _log_lines.is_empty():
		var last: Dictionary = _log_lines[_log_lines.size() - 1]
		if _normalize_log(String(last.get("text", ""))) == _normalize_log(text):
			return
	_log_lines.append({"text": text, "color": col})
	if _log_lines.size() > LOG_MAX_LINES:
		_log_lines.pop_front()
	_log_dirty = true


func _sync_log() -> void:
	var parts: Array = []
	for e in _log_lines:
		var c: Color = e["color"]
		parts.append("[color=#%s]%s[/color]" % [c.to_html(false), String(e["text"])])
	_log_label.text = "\n".join(parts)


# =====================================================================
#  降级自动战斗（C++ 不可用时保证剧情能走下去）
# =====================================================================
func _fb_tick(delta: float) -> void:
	if battle == null:
		return
	if bool(battle.is_finished()):
		if not _finished:
			_on_battle_finished(bool(battle.get_result().get("victory", false)), battle.get_result())
		return
	var waiting: bool = battle.is_waiting_player_input()
	if waiting:
		var act: Object = battle.get_actor()
		if act != null and act.has_method("get_skills"):
			var sk: Array = act.get_skills()
			if not sk.is_empty():
				battle.select_skill(String(sk[0]))
		var tg: Array = battle.get_valid_targets() if battle.has_method("get_valid_targets") else battle.get_enemies()
		if tg.is_empty():
			tg = battle.get_enemies()
		for t in tg:
			if u_bool(t, "is_alive", true):
				battle.select_target(u_id(t))
				break
		battle.confirm_action()
		return

	_fb_t += delta
	if _fb_t > 0.4:
		_fb_t = 0.0
		var u: Object = battle.get_actor()
		if u != null:
			_turn_label.text = "%s 行动" % u_name(u)


# =====================================================================
#  输入
# =====================================================================
func _input(event: InputEvent) -> void:
	if _finished:
		if not _waiting_continue.is_empty():
			if event is InputEventKey and event.pressed and not event.echo:
				if event.keycode in [KEY_SPACE, KEY_ENTER, KEY_KP_ENTER]:
					get_viewport().set_input_as_handled()
					_exit_battle(bool(_waiting_continue.get("victory", false)))
			elif event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
				pass
		return

	if event is InputEventKey and event.pressed and not event.echo:
		# Esc 取消目标选择
		if event.keycode == KEY_ESCAPE and _selecting_target:
			get_viewport().set_input_as_handled()
			_cancel_selection()
			return
		# 数字键选目标
		if _selecting_target and event.keycode >= KEY_1 and event.keycode <= KEY_9:
			var idx: int = int(event.keycode) - int(KEY_1)
			var valid: Array = battle.get_valid_targets() if battle.has_method("get_valid_targets") else battle.get_enemies()
			var alive: Array = []
			for t in valid:
				if u_bool(t, "is_alive", true):
					alive.append(t)
			if idx < alive.size():
				get_viewport().set_input_as_handled()
				_on_target_picked(u_id(alive[idx]))


func _cancel_selection() -> void:
	_selecting_target = false
	_selected_skill = ""
	_clear_target_btns()
	if battle != null and battle.has_method("cancel_action"):
		battle.cancel_action()
	_waiting_input = false
	_skill_panel.visible = false
	_set_hint("")


func _exit_tree() -> void:
	if is_instance_valid(_unit_layer):
		pass
