extends Control
## 任务日志（Tab 开关）。原版双栏布局：
##   全屏云纹暗底 → 左列表 646×882 → 右详情 811×882
##
## 原版素材接入：
##   jh_panel_main.png        1024×576 云纹暗底（全屏铺，压暗）
##   jh_panel_quest.png       646×882  左列表底板（竖向渐变，上半透明下半实）
##   jh_panel_desc.png        811×882  右详情底板
##   jh_panel_quest_title.png 644×45   左标题条
##   jh_panel_desc_title.png  809×45   右标题条
##   jh_icon_quest.png        111×109  菱形任务图标（标题左侧）
##   jh_choice_mark.png       189×25   选中指示横线
##   jh_ornament_v.png        37×733   竖花纹分隔线（旋转 90°）

const Util = preload("res://scripts/core/util.gd")

## 双栏布局（1280×720 画布）
const PANEL_RECT := Rect2(48, 40, 1184, 640)
const LEFT_RECT := Rect2(56, 96, 384, 576)     # 左列表
const RIGHT_RECT := Rect2(452, 96, 712, 576)   # 右详情
const TITLE_H := 40

var _root_panel: Panel
var _bg: Control
var _list_scroll: ScrollContainer
var _list: VBoxContainer
var _empty_hint: Label
var _detail_title: Label
var _detail_name: Label
var _detail_kind: Label
var _detail_desc: RichTextLabel
var _obj_box: VBoxContainer
var _reward_label: RichTextLabel
var _selected_id := ""
var _btns: Dictionary = {}       # quest_id -> Button


func _ready() -> void:
	# 自救：world_base._toggle_quest_log() 也是 add_child 到 Node2D 上的，同对话框架遇。
	Util.ensure_canvas(self, 72)
	set_anchors_preset(Control.PRESET_FULL_RECT)
	if has_method("set_anchors_and_offsets_preset"):
		set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	_build()
	visible = false


func _build() -> void:
	# ---------- 全屏云纹暗底 ----------
	_bg = Util.backdrop(Util.UI_MAIN, 0.55)
	add_child(_bg)

	var scrim := ColorRect.new()
	scrim.color = Color(0, 0, 0, 0.42)
	scrim.mouse_filter = Control.MOUSE_FILTER_IGNORE
	scrim.set_anchors_preset(Control.PRESET_FULL_RECT)
	if scrim.has_method("set_anchors_and_offsets_preset"):
		scrim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(scrim)

	# ---------- 外框（细金边，把双栏框起来） ----------
	_root_panel = Panel.new()
	_root_panel.add_theme_stylebox_override("panel",
			Util.box(Color(0.04, 0.04, 0.05, 0.55), Color(0.52, 0.43, 0.22, 0.85), 4, 2))
	_root_panel.position = PANEL_RECT.position
	_root_panel.size = PANEL_RECT.size
	_root_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_root_panel)

	# 顶部标题「任 务 日 志」
	var head := Panel.new()
	head.add_theme_stylebox_override("panel",
			Util.nine(Util.UI_TITLE_BAR, Color(0.08, 0.07, 0.05, 0.94), Util.GOLD_DARK, 26, 0.98))
	head.position = Vector2(16, 8)
	head.size = Vector2(420, 40)
	head.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root_panel.add_child(head)

	var head_label := Util.label("任 务 日 志", 22, Util.GOLD_LIGHT)
	head_label.position = Vector2(46, 6)
	head_label.size = Vector2(340, 30)
	head_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	head.add_child(head_label)

	var icon := Util.picture(Util.UI_ICON_QUEST, true)
	if icon.texture != null:
		icon.size = Vector2(30, 30)
		icon.position = Vector2(10, 5)
		icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
		head.add_child(icon)

	var close_hint := Util.label("[Tab] / [Esc] 关闭", 14, Color(0.72, 0.67, 0.56))
	close_hint.position = Vector2(PANEL_RECT.size.x - 180, 18)
	close_hint.size = Vector2(160, 22)
	close_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_root_panel.add_child(close_hint)

	# ---------- 左：任务列表 ----------
	# 注意：jh_panel_quest/desc 实测是**近黑 RGB(4,0,0) + alpha 自下而上渐增的遮罩**
	# （顶部 alpha=0 → 底部 alpha=153）。当九宫格底板会被切成三段、渐变断裂，
	# 正确用法：暖木色底 Panel → 整幅拉伸叠这层黑色渐变 → 顶部透暖、底部沉墨。
	var left_panel := Panel.new()
	left_panel.add_theme_stylebox_override("panel",
			Util.box(Color(0.135, 0.120, 0.092, 0.96), Color(0.46, 0.38, 0.20, 0.95), 3, 2))
	left_panel.position = LEFT_RECT.position
	left_panel.size = LEFT_RECT.size
	left_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(left_panel)
	_add_gradient_overlay(left_panel, Util.UI_QUEST_LIST, Color.WHITE)

	# 左标题条
	var lt := Panel.new()
	lt.add_theme_stylebox_override("panel",
			Util.nine(Util.UI_TITLE_WOOD, Color(0.10, 0.09, 0.06, 0.92), Util.GOLD_DARK, 14, 0.95))
	lt.position = Vector2(2, 0)
	lt.size = Vector2(LEFT_RECT.size.x - 4, TITLE_H)
	lt.mouse_filter = Control.MOUSE_FILTER_IGNORE
	left_panel.add_child(lt)
	var lt_label := Util.label("任务列表", 16, Util.GOLD_LIGHT)
	lt_label.position = Vector2(0, 4)
	lt_label.size = Vector2(LEFT_RECT.size.x - 4, 24)
	lt_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	lt.add_child(lt_label)

	# 列表滚动区
	_list_scroll = ScrollContainer.new()
	_list_scroll.position = Vector2(10, TITLE_H + 10)
	_list_scroll.size = Vector2(LEFT_RECT.size.x - 20, LEFT_RECT.size.y - TITLE_H - 22)
	_list_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	left_panel.add_child(_list_scroll)

	_list = VBoxContainer.new()
	_list.add_theme_constant_override("separation", 6)
	_list.custom_minimum_size = Vector2(_list_scroll.size.x, 0)
	_list_scroll.add_child(_list)

	_empty_hint = Util.label("（尚无任务。\n 去和村里的人聊聊吧。）", 16, Util.DIM)
	_empty_hint.position = Vector2(20, 110)
	_empty_hint.size = Vector2(LEFT_RECT.size.x - 40, 120)
	_empty_hint.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	left_panel.add_child(_empty_hint)

	# ---------- 右：任务详情 ----------
	# 同左栏：暖木色底 + 整幅拉伸的黑色渐变遮罩
	var right_panel := Panel.new()
	right_panel.add_theme_stylebox_override("panel",
			Util.box(Color(0.135, 0.120, 0.092, 0.96), Color(0.46, 0.38, 0.20, 0.95), 3, 2))
	right_panel.position = RIGHT_RECT.position
	right_panel.size = RIGHT_RECT.size
	right_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(right_panel)
	_add_gradient_overlay(right_panel, Util.UI_QUEST_DESC, Color.WHITE)

	var rt := Panel.new()
	rt.add_theme_stylebox_override("panel",
			Util.nine(Util.UI_TITLE_WOOD, Color(0.10, 0.09, 0.06, 0.92), Util.GOLD_DARK, 14, 0.95))
	rt.position = Vector2(2, 0)
	rt.size = Vector2(RIGHT_RECT.size.x - 4, TITLE_H)
	rt.mouse_filter = Control.MOUSE_FILTER_IGNORE
	right_panel.add_child(rt)
	_detail_title = Util.label("任务详情", 16, Util.GOLD_LIGHT)
	_detail_title.position = Vector2(0, 4)
	_detail_title.size = Vector2(RIGHT_RECT.size.x - 4, 24)
	_detail_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	rt.add_child(_detail_title)

	# 任务名 + 类型
	_detail_name = Util.label("", 26, Util.GOLD_LIGHT)
	_detail_name.position = Vector2(24, TITLE_H + 16)
	_detail_name.size = Vector2(RIGHT_RECT.size.x - 48, 36)
	right_panel.add_child(_detail_name)

	_detail_kind = Util.label("", 15, Color(0.78, 0.72, 0.58))
	_detail_kind.position = Vector2(24, TITLE_H + 54)
	_detail_kind.size = Vector2(RIGHT_RECT.size.x - 48, 22)
	right_panel.add_child(_detail_kind)

	# 花纹分隔线
	var dv := Util.divider_h(RIGHT_RECT.size.x - 48)
	dv.position = Vector2(24, TITLE_H + 82)
	right_panel.add_child(dv)

	# 描述
	_detail_desc = RichTextLabel.new()
	_detail_desc.bbcode_enabled = true
	_detail_desc.scroll_active = false
	_detail_desc.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_detail_desc.add_theme_font_size_override("normal_font_size", 17)
	_detail_desc.add_theme_constant_override("line_separation", 7)
	_detail_desc.add_theme_color_override("default_color", Color(0.86, 0.82, 0.72))
	_detail_desc.position = Vector2(24, TITLE_H + 96)
	_detail_desc.size = Vector2(RIGHT_RECT.size.x - 48, 110)
	right_panel.add_child(_detail_desc)

	# 目标
	var obj_title := Util.label("◆ 目 标", 17, Util.GOLD)
	obj_title.position = Vector2(24, TITLE_H + 214)
	obj_title.size = Vector2(200, 24)
	right_panel.add_child(obj_title)

	_obj_box = VBoxContainer.new()
	_obj_box.add_theme_constant_override("separation", 8)
	_obj_box.position = Vector2(24, TITLE_H + 244)
	_obj_box.size = Vector2(RIGHT_RECT.size.x - 48, 150)
	right_panel.add_child(_obj_box)

	# 奖励
	var rw_title := Util.label("◆ 奖 励", 17, Util.GOLD)
	rw_title.position = Vector2(24, TITLE_H + 424)
	rw_title.size = Vector2(200, 24)
	right_panel.add_child(rw_title)

	_reward_label = RichTextLabel.new()
	_reward_label.bbcode_enabled = true
	_reward_label.scroll_active = false
	_reward_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_reward_label.add_theme_font_size_override("normal_font_size", 16)
	_reward_label.add_theme_constant_override("line_separation", 3)
	_reward_label.add_theme_color_override("default_color", Color(0.84, 0.80, 0.68))
	# 底边留 12px 余量，避免压到面板下边框（面板高 RIGHT_RECT.size.y=576）
	_reward_label.position = Vector2(24, TITLE_H + 452)
	_reward_label.size = Vector2(RIGHT_RECT.size.x - 48, RIGHT_RECT.size.y - TITLE_H - 464)
	right_panel.add_child(_reward_label)


## 在暖色底板上叠一层原版的"自下而上压暗渐变"。
## 实测 jh_panel_quest / jh_panel_desc 的像素是 RGB≈(4,0,0) 的近黑色、
## alpha 从顶部 0 线性升到底部 153（≈60%），本质是**纯黑 alpha 渐变遮罩**。
## 所以不能拿它当"白色蒙版染色"，正确用法是：
##   暖色底板（宣纸/木色）→ 叠这层黑色渐变 → 顶部透出暖色、底部沉入墨黑。
## 必须整幅拉伸（EXPAND_IGNORE_SIZE + STRETCH_SCALE），九宫格会把渐变切成三截。
func _add_gradient_overlay(host: Panel, path: String, tint: Color) -> void:
	if not ResourceLoader.exists(path):
		return
	var t: Texture2D = load(path)
	if t == null:
		return
	var tr := TextureRect.new()
	tr.texture = t
	tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tr.stretch_mode = TextureRect.STRETCH_SCALE
	tr.modulate = tint
	tr.set_anchors_preset(Control.PRESET_FULL_RECT)
	tr.offset_left = 3
	tr.offset_top = 3
	tr.offset_right = -3
	tr.offset_bottom = -3
	tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	host.add_child(tr)


## 空提示先加到 left_panel 之外也能用；这里只是占位，避免动到空壳
func empty_children_guard() -> void:
	pass


# ---------------------------------------------------------------------
#  开关与刷新
# ---------------------------------------------------------------------
func toggle() -> void:
	visible = not visible
	if visible:
		_rebuild()
		modulate.a = 0.0
		var tw := create_tween()
		tw.tween_property(self, "modulate:a", 1.0, 0.15)


func open() -> void:
	if visible:
		return
	visible = true
	_rebuild()
	modulate.a = 0.0
	var tw := create_tween()
	tw.tween_property(self, "modulate:a", 1.0, 0.15)


func close() -> void:
	visible = false


func _rebuild() -> void:
	for c in _list.get_children():
		c.queue_free()
	_btns.clear()

	var g := get_node_or_null("/root/Game")
	if g == null or g.quests == null:
		_empty_hint.visible = true
		_clear_detail()
		return

	# get_active_quests 只给进行中的；已完成的从 QuestSystem 拿不到，
	# 所以这里展示「进行中」即可（与 HUD 一致）
	var act: Array = g.quests.get_active_quests()
	if act.is_empty():
		_empty_hint.visible = true
		_clear_detail()
		return
	_empty_hint.visible = false

	for q in act:
		var qd: Dictionary = q
		var qid := String(qd.get("id", ""))
		var qtype := String(qd.get("type", "side"))
		var tag := "主线" if qtype == "main" else "支线"
		var b := Util.button("%s  %s" % [tag, String(qd.get("name", ""))], 17)
		b.custom_minimum_size = Vector2(_list_scroll.size.x - 8, 42)
		b.size = Vector2(_list_scroll.size.x - 8, 42)
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.pressed.connect(_select.bind(qid))
		_list.add_child(b)
		_btns[qid] = b

	# 自动选中：保持上次选择，否则选第一个
	var first_id := String((act[0] as Dictionary).get("id", ""))
	var target_id := _selected_id if _selected_id != "" else first_id
	if not _btns.has(target_id):
		target_id = first_id
	_select(target_id)


func _select(quest_id: String) -> void:
	_selected_id = quest_id
	var g := get_node_or_null("/root/Game")
	if g == null or g.quests == null or not g.quests.has_method("get_quest_state"):
		return
	# 注意：契约里 get_quest_state() 返回的是 String（"active"/"ready"/
	# "completed"/"inactive"），不是 Dictionary。详情的静态字段要从
	# db.get_quest(id) 取，进度从 get_quest_objectives(id) 取。
	var state_str := String(g.quests.get_quest_state(quest_id))
	if state_str == "inactive" or state_str == "":
		_clear_detail()
		return
	var quest: Dictionary = {}
	if g.db != null:
		quest = g.db.get_quest(quest_id)
	if quest.is_empty():
		_clear_detail()
		return
	var objectives: Array = []
	if g.quests.has_method("get_quest_objectives"):
		objectives = g.quests.get_quest_objectives(quest_id)

	var qtype := String(quest.get("type", "side"))
	var tag := "【主线】" if qtype == "main" else "【支线】"
	var state_tag := ""
	match state_str:
		"ready":
			state_tag = "  [color=#7aa87a]（可交付）[/color]"
		"completed":
			state_tag = "  [color=#8a8577]（已完成）[/color]"
	_detail_name.text = String(quest.get("name", ""))
	_detail_kind.text = tag + "任务编号：" + quest_id
	_detail_kind.add_theme_color_override("font_color",
			Util.GOLD if qtype == "main" else Color(0.70, 0.78, 0.86))

	_detail_desc.text = "[color=#d8d2c2]%s[/color]%s" % [
			String(quest.get("desc", "（暂无描述）")), state_tag]

	# 目标列表
	for c in _obj_box.get_children():
		c.queue_free()
	if objectives.is_empty():
		var l := Util.label("（无目标）", 16, Util.DIM)
		l.custom_minimum_size = Vector2(0, 26)
		_obj_box.add_child(l)
	else:
		for o in objectives:
			var od: Dictionary = o
			var done := bool(od.get("done", false))
			var need2 := int(od.get("need", 1))
			var cur := int(od.get("current", 0))
			var mark := "✔" if done else "○"
			var col := "#7aa87a" if done else "#d8d2c2"
			var suffix := ""
			if need2 > 1:
				suffix = "  [color=#8a8577](%d/%d)[/color]" % [cur, need2]
			var lbl := RichTextLabel.new()
			lbl.bbcode_enabled = true
			lbl.scroll_active = false
			lbl.fit_content = true
			lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
			lbl.add_theme_font_size_override("normal_font_size", 16)
			lbl.add_theme_constant_override("line_separation", 4)
			lbl.custom_minimum_size = Vector2(_obj_box.size.x, 24)
			lbl.text = "[color=%s]%s  %s[/color]%s" % [col, mark,
					String(od.get("desc", "")), suffix]
			_obj_box.add_child(lbl)

	# 奖励
	var rewards: Dictionary = quest.get("rewards", {})
	var rparts: Array = []
	var silver := int(rewards.get("silver", 0))
	var exp := int(rewards.get("exp", 0))
	if silver > 0:
		rparts.append("[color=#e8c46a]银两[/color] %d" % silver)
	if exp > 0:
		rparts.append("[color=#8fb4dc]修为[/color] %d" % exp)
	if rewards.has("items"):
		for it in rewards["items"]:
			var itd: Dictionary = it
			var iid := String(itd.get("id", ""))
			var iname := iid
			if g.db != null and g.db.has_method("get_item"):
				var itd2: Dictionary = g.db.get_item(iid)
				if not itd2.is_empty():
					iname = String(itd2.get("name", iid))
			rparts.append("[color=#d8d2c2]%s[/color] ×%d"
					% [iname, int(itd.get("count", 1))])
	if rparts.is_empty():
		_reward_label.text = "[color=#8a8577]（无）[/color]"
	else:
		_reward_label.text = "\n".join(rparts)

	# 高亮选中的按钮
	for qid in _btns.keys():
		var b: Button = _btns[qid]
		if b == null:
			continue
		if qid == quest_id:
			b.add_theme_color_override("font_color", Color("1a1408"))
			b.modulate = Color(1.15, 1.10, 0.92)
		else:
			b.add_theme_color_override("font_color", Color("23201a"))
			b.modulate = Color.WHITE


func _clear_detail() -> void:
	_detail_name.text = ""
	_detail_kind.text = ""
	_detail_desc.text = "[color=#8a8577]（左侧选择一个任务）[/color]"
	for c in _obj_box.get_children():
		c.queue_free()
	_reward_label.text = ""


func _unhandled_input(event: InputEvent) -> void:
	if not visible:
		return
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode in [KEY_TAB, KEY_ESCAPE, KEY_Q]:
			get_viewport().set_input_as_handled()
			close()
