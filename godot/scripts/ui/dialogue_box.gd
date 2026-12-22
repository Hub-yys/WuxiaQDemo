extends Control
## 对话框：水墨横幅底 + 菱形立绘框 + 说话人名条 + 打字机正文 + 水墨选项
## 全代码构建 UI，不依赖 tscn 细节。
##
## 素材来源（原版 UI 接入）：
##   jh_dialog_panel.png   1024×131 水墨笔触深色半透明横幅（整幅拉伸，不做九宫格）
##   jh_portrait_frame.png 425×208  菱形头像框 + 水墨飘带
##   jh_choice_bg.png      379×252  选项组底框（水墨摊开）
##   jh_choice_n/h/p.png   420/349/420×54 选项按钮三态（深墨 / 宣纸白 / 深墨）
##   jh_choice_arrow.png   32×22    续行箭头
##
## 用法：
##   var box = DLG.create(self)                              # 挂到当前场景
##   box.play("liubo_main1")                                 # 播完后自动 queue_free
##   box.play("ahe_greet", Callable(self, "_on_done"))       # 带结束回调

const Util = preload("res://scripts/core/util.gd")

signal finished()

## 立绘显示尺寸：原版立绘 400×500（4:5），这里保持比例
const PORTRAIT_SIZE := Vector2(264, 330)
const TYPE_SPEED := 0.012          # 每字秒数（0.028 太慢，玩家会以为按键没反应）

## 对话框体在屏幕上的位置（1280×720 基准）
const PANEL_RECT := Rect2(48, 720 - 196, 1280 - 96, 164)

var _panel: Panel
var _panel_tex: TextureRect          # 水墨横幅贴图（垫在 _panel 底下，保证笔触不被九宫格切碎）
var _name_bg: Panel
var _name_label: Label
var _text: RichTextLabel
var _portrait: TextureRect
var _arrow: TextureRect              # 原版续行箭头
var _arrow_tween: Tween
var _choice_bg: TextureRect          # 原版选项组底框
var _choice_box: VBoxContainer
var _next_hint: Label

var _runner: Object = null
var _typing := false
var _type_tween: Tween
var _full_text := ""
var _advance_cb: Callable = Callable()
var _closing := false
var _choice_focused := false

## 中文名占两个字符宽，估算名条宽度用
const NAME_PAD := 46


static func create(parent: Node, data: Dictionary = {}) -> Control:
	var dlg = load("res://scripts/ui/dialogue_box.gd").new()
	dlg.set_anchors_preset(Control.PRESET_FULL_RECT)
	if dlg.has_method("set_anchors_and_offsets_preset"):
		dlg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	parent.add_child(dlg)
	return dlg


func _ready() -> void:
	# 自救：world_base.start_dialogue() 是 add_child 到 Node2D 上的，
	# 那样会被 Camera2D 缩放/平移、size 归零而完全不可见。这里重挂到 CanvasLayer 下。
	Util.ensure_canvas(self, 70)
	set_anchors_preset(Control.PRESET_FULL_RECT)
	if has_method("set_anchors_and_offsets_preset"):
		set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	_build()
	visible = false
	_runner = _get_runner()
	if _runner != null:
		_connect_runner()


# ---------------------------------------------------------------------
#  构建 UI
# ---------------------------------------------------------------------
func _build() -> void:
	# --- 底部渐变压暗：水墨横幅本身 alpha 只有 0.61，压在夜景/雪景上读不出来。
	#     先垫一层"上透明下黑"的渐变，横幅笔触就会浮出来，文字也稳了。---
	var grad := Gradient.new()
	grad.set_color(0, Color(0, 0, 0, 0.0))
	grad.set_color(1, Color(0, 0, 0, 0.88))
	grad.add_point(0.42, Color(0, 0, 0, 0.40))
	var gt := GradientTexture2D.new()
	gt.gradient = grad
	gt.fill_from = Vector2(0, 0)
	gt.fill_to = Vector2(0, 1)
	gt.width = 8
	gt.height = 128
	var scrim := TextureRect.new()
	scrim.texture = gt
	scrim.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	scrim.stretch_mode = TextureRect.STRETCH_SCALE
	scrim.mouse_filter = Control.MOUSE_FILTER_IGNORE
	scrim.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	scrim.offset_top = -300
	scrim.offset_bottom = 0
	scrim.offset_left = 0
	scrim.offset_right = 0
	add_child(scrim)

	# --- 水墨横幅底（整幅拉伸，保留笔刷两端）---
	# 用一个 Container 承载：_panel 提供命中区，_panel_tex 提供视觉
	_panel = Panel.new()
	_panel.add_theme_stylebox_override("panel",
			Util.box(Color(0.04, 0.04, 0.05, 0.55), Color(0, 0, 0, 0), 0, 0))
	_panel.position = PANEL_RECT.position
	_panel.size = PANEL_RECT.size
	_panel.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(_panel)

	_panel_tex = Util.picture(Util.UI_DIALOG, false)
	_panel_tex.position = Vector2.ZERO
	_panel_tex.size = PANEL_RECT.size
	_panel_tex.stretch_mode = TextureRect.STRETCH_SCALE
	_panel_tex.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_panel.add_child(_panel_tex)

	# --- 立绘（左侧，底部压进横幅里）---
	# 用原版 jh_portrait_frame 直接套会把它压成怪形状（425×208 横图 vs 4:5 立绘），
	# 所以这里只放纯立绘，靠底边与横幅重叠来"坐"进画面。
	_portrait = TextureRect.new()
	_portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_portrait.size = PORTRAIT_SIZE
	_portrait.position = Vector2(
			PANEL_RECT.position.x + 10,
			PANEL_RECT.position.y - PORTRAIT_SIZE.y + 26)
	_portrait.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_portrait.modulate = Color(1.0, 1.0, 1.0, 0.0)
	add_child(_portrait)

	# --- 说话人名条（自绘金边小匾，压在横幅左端）---
	_name_bg = Panel.new()
	_name_bg.add_theme_stylebox_override("panel",
			Util.box(Color(0.10, 0.08, 0.05, 0.94), Util.GOLD, 3, 2))
	_name_bg.position = Vector2(22, -18)
	_name_bg.size = Vector2(120, 38)
	_name_bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	# 立绘是 _panel 的后加兄弟节点，默认会盖住 _panel 的所有子节点（含这块名条），
	# 说话人名就被立绘的下半身挡掉了。名条必须压在立绘上面。
	_name_bg.z_index = 5
	_panel.add_child(_name_bg)

	_name_label = Util.label("", 23, Util.GOLD_LIGHT)
	_name_label.position = Vector2(NAME_PAD * 0.5 - 6, 4)
	_name_label.size = Vector2(240, 30)
	_name_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_name_bg.add_child(_name_label)

	# --- 正文 ---
	_text = RichTextLabel.new()
	_text.bbcode_enabled = true
	_text.scroll_active = false
	_text.fit_content = false
	_text.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_text.add_theme_font_size_override("normal_font_size", 23)
	_text.add_theme_color_override("default_color", Util.PAPER)
	_text.add_theme_constant_override("line_separation", 9)
	_text.set_anchors_preset(Control.PRESET_FULL_RECT)
	if _text.has_method("set_anchors_and_offsets_preset"):
		_text.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	# 横幅两端是笔刷形状，正文左右各留出 56px 避免压在笔触上
	_text.offset_left = 56
	_text.offset_top = 38
	_text.offset_right = -56
	_text.offset_bottom = -22
	_panel.add_child(_text)

	# --- 继续提示箭头（原版 32×22 白色向下箭头，上下浮动）---
	_arrow = Util.picture(Util.UI_CHOICE_ARROW, false)
	_arrow.size = Vector2(26, 18)
	_arrow.position = Vector2(PANEL_RECT.size.x - 52, PANEL_RECT.size.y - 30)
	_arrow.stretch_mode = TextureRect.STRETCH_SCALE
	_arrow.visible = false
	_panel.add_child(_arrow)

	# --- 选项组底框（原版水墨摊开，垫在选项按钮后面）---
	_choice_bg = Util.picture(Util.UI_CHOICE_BG, false)
	_choice_bg.stretch_mode = TextureRect.STRETCH_SCALE
	_choice_bg.visible = false
	_choice_bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_choice_bg)

	# --- 选项按钮容器 ---
	_choice_box = VBoxContainer.new()
	_choice_box.name = "Choices"
	_choice_box.add_theme_constant_override("separation", 8)
	_choice_box.custom_minimum_size = Vector2(560, 0)
	_choice_box.visible = false
	add_child(_choice_box)

	# --- 右下角操作提示 ---
	_next_hint = Util.label("空格 / E 继续", 15, Color(0.72, 0.68, 0.57))
	_next_hint.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	_next_hint.offset_left = -180
	_next_hint.offset_top = -210
	_next_hint.offset_right = -56
	_next_hint.offset_bottom = -188
	_next_hint.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_next_hint)


# ---------------------------------------------------------------------
#  播放
# ---------------------------------------------------------------------
## 播放一段对话。done_cb 在对话结束（含所有分支跑完）后调用。
func play(dialogue_id: String, done_cb: Callable = Callable()) -> void:
	_advance_cb = done_cb
	_closing = false
	visible = true
	modulate.a = 0.0
	var tw := create_tween()
	tw.tween_property(self, "modulate:a", 1.0, 0.18)

	if _runner == null:
		_runner = _get_runner()
		if _runner != null:
			_connect_runner()
	if _runner == null:
		push_warning("[DialogueBox] 无 DialogueRunner，无法播放: " + dialogue_id)
		_close()
		return
	_clear_choices()
	_runner.load_dialogue(dialogue_id)


func _get_runner() -> Object:
	var g := get_node_or_null("/root/Game")
	if g != null:
		return g.dialogue
	return null


func _connect_runner() -> void:
	# 用 Callable 连接；信号名以 API 契约 + Lead 补充为准
	var pairs := {
		"line_shown": Callable(self, "_on_line_shown"),
		"choices_shown": Callable(self, "_on_choices_shown"),
		"dialogue_finished": Callable(self, "_on_dialogue_finished"),
		"action_triggered": Callable(self, "_on_action"),
	}
	for sig in pairs.keys():
		if _runner.has_signal(sig):
			if not _runner.is_connected(sig, pairs[sig]):
				_runner.connect(sig, pairs[sig])


func _on_action(action: String) -> void:
	var g := get_node_or_null("/root/Game")
	if g != null and g.has_method("run_action"):
		g.run_action(action)


# ---------------------------------------------------------------------
#  行显示
# ---------------------------------------------------------------------
func _on_line_shown(line: Dictionary) -> void:
	if not visible:
		visible = true

	# C++ 会在选项行也发 line_shown，且 kind == "choice"
	var kind := String(line.get("kind", "line"))
	if line.has("choices") and (line["choices"] as Array).size() > 0:
		_on_choices_shown(line["choices"])
		return
	if kind == "choice" or kind == "end":
		return

	var speaker := String(line.get("speaker", ""))
	var text := String(line.get("text", ""))
	var portrait := String(line.get("portrait", ""))

	# 纯动作行（无文本）：C++ 已在内部触发 action_triggered，需要手动推进
	if text == "" and speaker == "":
		call_deferred("_advance_after_auto")
		return

	# 说话人
	if speaker == "":
		_name_bg.visible = false
		# 旁白：改用白色宣纸底的水墨横幅，正文颜色转深，形成"念白"层次
		_swap_panel(true)
	else:
		_name_bg.visible = true
		_name_label.text = speaker
		# 中文按 23px 估算：每字约 23px，两侧留白
		var w := maxf(96.0, speaker.length() * 23.0 + NAME_PAD)
		_name_bg.size = Vector2(w, 38)
		_name_label.size = Vector2(w - 16, 30)
		# 主角用蓝色名，NPC 用金色
		var c := Util.BLUE if speaker == "沈青崖" else Util.GOLD_LIGHT
		_name_label.add_theme_color_override("font_color", c)
		_swap_panel(false)

	# 立绘：换图时淡入，避免生硬跳变
	var pt := Util.tex(portrait)
	if pt != null:
		var changed: bool = _portrait.texture != pt
		_portrait.texture = pt
		_portrait.visible = true
		if changed:
			_portrait.modulate.a = 0.0
			var ptw := create_tween()
			ptw.tween_property(_portrait, "modulate:a", 1.0, 0.22)
		else:
			_portrait.modulate.a = 1.0
	else:
		_portrait.visible = false

	# 无说话人的旁白 -> 斜体灰白
	_clear_choices()
	_full_text = text
	_hide_arrow()
	_typewriter(text, speaker == "")


## 切换横幅贴图：false=深色对话(说话人)，true=宣纸白独白(旁白)
## 白色版文字必须转深，否则读不清。
func _swap_panel(is_narration: bool) -> void:
	var path: String = Util.UI_DIALOG_W if is_narration else Util.UI_DIALOG
	var t := Util.tex(path)
	if t == null:
		t = Util.tex(Util.UI_DIALOG)
	if t != null:
		_panel_tex.texture = t
	# 白底时容器底衬要更亮一点，否则笔触边缘发灰
	if is_narration:
		_panel.add_theme_stylebox_override("panel",
				Util.box(Color(0.90, 0.87, 0.80, 0.30), Color(0, 0, 0, 0), 0, 0))
	else:
		_panel.add_theme_stylebox_override("panel",
				Util.box(Color(0.04, 0.04, 0.05, 0.55), Color(0, 0, 0, 0), 0, 0))


func _typewriter(text: String, is_narration: bool) -> void:
	_typing = true
	_text.text = ""
	if is_narration:
		# 白底 → 深墨字
		_text.add_theme_color_override("default_color", Color("2a2419"))
		_text.add_theme_font_size_override("normal_font_size", 22)
	else:
		_text.add_theme_color_override("default_color", Util.PAPER)
		_text.add_theme_font_size_override("normal_font_size", 23)

	if _type_tween != null and _type_tween.is_valid():
		_type_tween.kill()
	_type_tween = create_tween()
	# 逐字：用 visible_characters 推进最省事
	_text.text = text
	_text.visible_characters = 0
	var total := text.length()
	var dur: float = maxf(0.05, total * TYPE_SPEED)
	_type_tween.tween_property(_text, "visible_characters", total, dur)
	_type_tween.finished.connect(_on_type_done)


func _on_type_done() -> void:
	_typing = false
	_text.visible_characters = -1
	_show_arrow()


func _show_arrow() -> void:
	if _arrow == null:
		return
	_arrow.visible = true
	_arrow.modulate.a = 1.0
	if _arrow_tween != null and _arrow_tween.is_valid():
		_arrow_tween.kill()
	var base: Vector2 = _arrow.position
	_arrow_tween = create_tween().set_loops(0)
	_arrow_tween.tween_property(_arrow, "position:y", base.y + 5.0, 0.55)
	_arrow_tween.parallel().tween_property(_arrow, "modulate:a", 0.55, 0.55)
	_arrow_tween.tween_property(_arrow, "position:y", base.y, 0.55)
	_arrow_tween.parallel().tween_property(_arrow, "modulate:a", 1.0, 0.55)


func _hide_arrow() -> void:
	if _arrow == null:
		return
	if _arrow_tween != null and _arrow_tween.is_valid():
		_arrow_tween.kill()
	_arrow.visible = false


func _skip_typing() -> void:
	if _type_tween != null and _type_tween.is_valid():
		_type_tween.kill()
	_text.visible_characters = -1
	_typing = false
	_show_arrow()


# ---------------------------------------------------------------------
#  选项
# ---------------------------------------------------------------------
func _on_choices_shown(choices: Array) -> void:
	if choices == null or choices.is_empty():
		return
	_skip_typing()
	_clear_choices()
	_choice_focused = false

	var n: int = choices.size()
	var btn_h := 50
	var gap := 8
	var box_w := 560
	var box_h: int = n * btn_h + maxi(0, n - 1) * gap

	# 选项组整体定位：贴在对话框上方，水平居中
	var vp := get_viewport_rect().size
	var cx: float = vp.x * 0.5
	var bottom: float = PANEL_RECT.position.y - 14
	var top: float = bottom - box_h
	_choice_box.position = Vector2(cx - box_w * 0.5, maxf(90.0, top))
	_choice_box.custom_minimum_size = Vector2(box_w, box_h)
	_choice_box.visible = true

	# 原版水墨底框（比按钮组大一圈）
	if _choice_bg.texture != null:
		_choice_bg.visible = true
		_choice_bg.position = _choice_box.position + Vector2(-58, -50)
		_choice_bg.size = Vector2(box_w + 116, box_h + 100)

	for i in n:
		var c: Dictionary = choices[i]
		var txt := String(c.get("text", "……"))
		var b := Util.button_choice(txt, 21)
		b.custom_minimum_size = Vector2(box_w, btn_h)
		b.size = Vector2(box_w, btn_h)
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.pressed.connect(_on_choice_pressed.bind(i))
		# 保留原始下标（C++ 的 choice 项带 index 字段）
		if c.has("index"):
			b.set_meta("choice_index", int(c["index"]))
		_choice_box.add_child(b)

	# 选项淡入
	_choice_box.modulate.a = 0.0
	var tw := create_tween()
	tw.tween_property(_choice_box, "modulate:a", 1.0, 0.16)
	if _choice_bg.visible:
		_choice_bg.modulate.a = 0.0
		tw.parallel().tween_property(_choice_bg, "modulate:a", 1.0, 0.2)

	# 自动聚焦第一个选项，方便键盘操作
	await get_tree().process_frame
	if is_instance_valid(_choice_box) and _choice_box.visible:
		var btns := _choice_box.get_children()
		if not btns.is_empty():
			(btns[0] as Button).grab_focus()
			_choice_focused = true


func _on_choice_pressed(index: int) -> void:
	if _runner == null:
		return
	var real_index := index
	if index < _choice_box.get_child_count():
		var b := _choice_box.get_child(index)
		if b != null and b.has_meta("choice_index"):
			real_index = int(b.get_meta("choice_index"))
	_clear_choices()
	_runner.choose(real_index)


func _clear_choices() -> void:
	if _choice_box == null:
		return
	for c in _choice_box.get_children():
		c.queue_free()
	_choice_box.visible = false
	if _choice_bg != null:
		_choice_bg.visible = false
	_choice_focused = false


## 纯动作行自动推进（延迟一帧，避免在信号回调里递归）
## 注意：不能叫 _auto_advance，那个名字已被成员变量占用。
func _advance_after_auto() -> void:
	if not visible or _runner == null:
		return
	if _closing:
		return
	await get_tree().process_frame
	if not is_instance_valid(self) or not visible or _closing:
		return
	_runner.advance()


# ---------------------------------------------------------------------
#  结束
# ---------------------------------------------------------------------
func _on_dialogue_finished(_id: String) -> void:
	# C++ 在 choose() 跳段 / _finish_or_next() 里都可能发 dialogue_finished，
	# 且跳段时紧接着 load_dialogue 会再发 dialogue_started。
	# 用延迟一帧确认"真的结束了"，避免误关。
	if _closing:
		return
	await get_tree().process_frame
	if not is_instance_valid(self) or _closing:
		return
	if _runner != null and not bool(_runner.is_finished()):
		return   # 已经跳到下一段了
	_close()


func _close() -> void:
	if _closing:
		return
	_closing = true
	_clear_choices()
	visible = false
	var cb := _advance_cb
	_advance_cb = Callable()
	finished.emit()
	if cb.is_valid():
		cb.call_deferred()
	queue_free()


# ---------------------------------------------------------------------
#  输入
# ---------------------------------------------------------------------
func _input(event: InputEvent) -> void:
	if not visible:
		return

	# --- 选项期间：键盘也要能选，不能只靠鼠标 ---
	# 之前这里直接 return，只做了 grab_focus，
	# 导致玩家按 E / 空格永远推进不了，对话卡死在选项行，
	# 而玩家被 freeze(true) 冻住 => 表现为「人物不能动」。
	if _choice_box != null and _choice_box.visible:
		_handle_choice_input(event)
		return

	var clicked := false
	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		clicked = true
	elif event is InputEventKey and event.pressed and not event.echo:
		if event.keycode in [KEY_SPACE, KEY_E, KEY_ENTER, KEY_KP_ENTER, KEY_Z]:
			clicked = true

	if not clicked:
		return
	get_viewport().set_input_as_handled()

	# 打字中按 E：直接跳到本行结尾，并**同时推进到下一行**。
	# 原实现是「先跳过打字，下次按键才推进」，玩家要按两次；
	# 加上打字机本身耗时，实际体感就是「按了没反应，人物不能动」。
	if _typing:
		_skip_typing()

	if _runner != null:
		_runner.advance()


## 选项期间的键盘操作：
##   上/下(W/S)  移动焦点
##   E / 空格 / 回车 / Z   激活当前焦点项
##   1..9        直接选第 N 项
func _handle_choice_input(event: InputEvent) -> void:
	if not (event is InputEventKey) or not event.pressed or event.echo:
		return
	var key: int = event.keycode
	var btns := _choice_box.get_children()
	if btns.is_empty():
		return

	var idx := _focused_choice_index(btns)

	match key:
		KEY_UP, KEY_W:
			get_viewport().set_input_as_handled()
			idx = (idx - 1 + btns.size()) % btns.size()
			_focus_choice(btns, idx)
		KEY_DOWN, KEY_S:
			get_viewport().set_input_as_handled()
			idx = (idx + 1) % btns.size()
			_focus_choice(btns, idx)
		KEY_E, KEY_SPACE, KEY_ENTER, KEY_KP_ENTER, KEY_Z:
			get_viewport().set_input_as_handled()
			_focus_choice(btns, idx)
			var b := btns[idx] as Button
			if b != null and not b.disabled:
				b.emit_signal("pressed")
		_:
			# 数字键 1..9 直接选
			if key >= KEY_1 and key <= KEY_9:
				var n: int = int(key) - int(KEY_1)
				if n < btns.size():
					get_viewport().set_input_as_handled()
					var b2 := btns[n] as Button
					if b2 != null and not b2.disabled:
						b2.emit_signal("pressed")


func _focused_choice_index(btns: Array) -> int:
	for i in btns.size():
		var b := btns[i] as Button
		if b != null and b.has_focus():
			return i
	return 0


func _focus_choice(btns: Array, idx: int) -> void:
	if idx < 0 or idx >= btns.size():
		return
	var b := btns[idx] as Button
	if b != null:
		b.grab_focus()
		_choice_focused = true
