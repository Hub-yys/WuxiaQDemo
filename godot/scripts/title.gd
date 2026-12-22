extends Control
## =====================================================================
##  主菜单（GameMenuDesign 强制规范）
##
##  结构（与主题无关，不可改）：
##    Backdrop  ← 动态主题背景
##    Scrim     ← 半透明遮罩 alpha≈0.48
##    RootBox   ← VBoxContainer，整块居中，**没有卡片框**
##      ├ TitleRow  ← logo + 游戏名
##      ├ Body      ← 菜单项（开始/继续/图鉴/设置/退出）
##      └ Back      ← 子页才有，在内容流里，不钉底
##
##  交互：悬浮 scale 1.08 + 变强调色（不改 font_size，避免重排版抖动）
##  主题：配色/logo/背景三样可换；无资源时降级，结构不变
## =====================================================================

const Util = preload("res://scripts/core/util.gd")

const INTRO_SCENE := "res://scenes/Intro.tscn"

# --- 主题槽（有项目资源就用项目的，没有就降级）---
const LOGO_PATH := "res://assets/ui/logo.png"
const THEME := {
	"bg_top": Color(0.10, 0.08, 0.07),
	"bg_bot": Color(0.03, 0.03, 0.04),
	"text": Color(0.90, 0.87, 0.80),
	"dim": Color(0.62, 0.58, 0.50),
	"accent": Color("f0d18a"),
	"accent_dim": Color("9c7c2e"),
}

# --- 交互常量（强制）---
const HOVER_SCALE := 1.08
const ANIM_TIME := 0.12
const ROW_HEIGHT := 52.0
const LOGO_H := 128.0

# 双语字典（只做中英两种，不引入完整本地化系统）
const STRINGS := {
	"title": {"zh": "沧 海 行", "en": "Cang Hai Xing"},
	"subtitle": {"zh": "一柄断剑 · 半卷江湖", "en": "A Broken Blade, A Half-Written Tale"},
	"start": {"zh": "开 始 游 戏", "en": "New Game"},
	"continue": {"zh": "继 续 行 程", "en": "Continue"},
	"gallery": {"zh": "图 鉴", "en": "Gallery"},
	"settings": {"zh": "设 置", "en": "Settings"},
	"quit": {"zh": "退 出 江 湖", "en": "Quit"},
	"back": {"zh": "返 回", "en": "Back"},
	"lang": {"zh": "语言", "en": "Language"},
	"window": {"zh": "窗口模式", "en": "Window Mode"},
	"volume": {"zh": "音量", "en": "Volume"},
	"windowed": {"zh": "窗口", "en": "Windowed"},
	"fullscreen": {"zh": "全屏", "en": "Fullscreen"},
	"lang_zh": {"zh": "简体中文", "en": "简体中文"},
	"lang_en": {"zh": "English", "en": "English"},
	"tab_char": {"zh": "角色", "en": "Characters"},
	"tab_item": {"zh": "道具", "en": "Items"},
	"tab_skill": {"zh": "武学", "en": "Skills"},
	"locked": {"zh": "尚未解锁", "en": "Locked"},
	"empty": {"zh": "尚未收集任何条目", "en": "Nothing collected yet"},
	"unlocked": {"zh": "已解锁", "en": "Unlocked"},
}

var _lang := "zh"

var root_box: VBoxContainer
var title_row: HBoxContainer
var body: VBoxContainer
var back_btn: Button

var _item_width := 300.0
var _buttons: Array = []
var _menu_root: Control
var _page := "main"


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	if has_method("set_anchors_and_offsets_preset"):
		set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var g := get_node_or_null("/root/Game")
	if g != null and g.settings.has("lang"):
		_lang = String(g.settings["lang"])

	_build_backdrop()
	_build_scrim()
	_build_root_box()
	_show_page("main")
	_fade_in()


func t(key: String) -> String:
	var row: Variant = STRINGS.get(key)
	if typeof(row) != TYPE_DICTIONARY:
		return key
	return String((row as Dictionary).get(_lang, key))


# ---------------------------------------------------------------------
#  背景（动态主题层，在 Scrim 之下）
# ---------------------------------------------------------------------
func _build_backdrop() -> void:
	var bg_tex := Util.tex("res://assets/ui/title_bg.png")
	if bg_tex != null:
		var bg := TextureRect.new()
		bg.name = "Backdrop"
		bg.texture = bg_tex
		bg.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		bg.stretch_mode = TextureRect.STRETCH_SCALE
		bg.set_anchors_preset(Control.PRESET_FULL_RECT)
		if bg.has_method("set_anchors_and_offsets_preset"):
			bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(bg)
	else:
		# 降级：静态垂直渐变
		var grad := ColorRect.new()
		grad.name = "Backdrop"
		grad.set_anchors_preset(Control.PRESET_FULL_RECT)
		grad.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var sh := Shader.new()
		sh.code = """
shader_type canvas_item;
uniform vec4 top_c : source_color = vec4(0.10, 0.08, 0.07, 1.0);
uniform vec4 bot_c : source_color = vec4(0.03, 0.03, 0.04, 1.0);
void fragment() {
    COLOR = mix(top_c, bot_c, UV.y);
}"""
		var mat := ShaderMaterial.new()
		mat.shader = sh
		grad.material = mat
		add_child(grad)

	# 漂浮光点（主题动效：萤火 / 尘埃）
	var motes := _Motes.new()
	motes.name = "Motes"
	motes.set_anchors_preset(Control.PRESET_FULL_RECT)
	motes.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(motes)


func _build_scrim() -> void:
	var scrim := ColorRect.new()
	scrim.name = "Scrim"
	scrim.color = Color(0.02, 0.02, 0.03, 0.48)
	scrim.set_anchors_preset(Control.PRESET_FULL_RECT)
	if scrim.has_method("set_anchors_and_offsets_preset"):
		scrim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	scrim.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(scrim)


# ---------------------------------------------------------------------
#  居中的内容流
# ---------------------------------------------------------------------
func _build_root_box() -> void:
	root_box = VBoxContainer.new()
	root_box.name = "RootBox"
	root_box.alignment = BoxContainer.ALIGNMENT_BEGIN
	root_box.add_theme_constant_override("separation", 10)
	add_child(root_box)

	title_row = HBoxContainer.new()
	title_row.name = "TitleRow"
	title_row.alignment = BoxContainer.ALIGNMENT_CENTER
	title_row.add_theme_constant_override("separation", 18)
	root_box.add_child(title_row)

	body = VBoxContainer.new()
	body.name = "Body"
	body.add_theme_constant_override("separation", 6)
	root_box.add_child(body)


## item_width 唯一来源：所有子项宽度都从它来，禁止各自算系数
func item_width() -> float:
	var vw := size.x if size.x > 0 else 1280.0
	return clampf(vw - 88.0, 280.0, 620.0)


## 居中的唯一写法：用实际最小尺寸，不是期望宽度
func relayout() -> void:
	if root_box == null:
		return
	root_box.custom_minimum_size = Vector2(item_width(), 0)
	root_box.queue_sort()
	var real := root_box.get_combined_minimum_size()
	root_box.size = Vector2(maxf(real.x, item_width()), real.y)
	var vp := size
	if vp.x <= 0:
		vp = Vector2(1280, 720)
	root_box.position = (vp - root_box.size) * 0.5


func _notification(what: int) -> void:
	if what == NOTIFICATION_RESIZED:
		relayout()


# ---------------------------------------------------------------------
#  页面
# ---------------------------------------------------------------------
func _show_page(page: String) -> void:
	_page = page
	_buttons.clear()
	for c in body.get_children():
		c.queue_free()
	for c in title_row.get_children():
		c.queue_free()

	_build_title_row(page)

	match page:
		"main":
			_build_main_items()
		"settings":
			_build_settings_items()
		"gallery":
			_build_gallery_items()

	relayout()
	# 切页后下一帧再校正一次，避免容器尺寸归零后算错
	await get_tree().process_frame
	relayout()


func _build_title_row(page: String) -> void:
	# 标题行整体居中。logo 与文字不并排 —— logo.png 本身已含「沧海行」字样，
	# 再并一行文字会成了"双标题"，而且会把标题行的视觉重心推偏。
	var col := VBoxContainer.new()
	col.alignment = BoxContainer.ALIGNMENT_CENTER
	col.add_theme_constant_override("separation", 2)
	col.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	title_row.add_child(col)

	# 主菜单标题行 = logo（logo.png 本身含「沧海行」字样）。
	# ★ 不要再并一行文字：两者都画「沧海行」会变成双标题，
	#   并把标题行的视觉重心推偏（实测偏差 +135px）。
	var logo_tex := Util.tex(LOGO_PATH)
	if page == "main" and logo_tex != null:
		var logo := TextureRect.new()
		logo.name = "Logo"
		logo.texture = logo_tex
		logo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		logo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		logo.custom_minimum_size = Vector2(LOGO_H * 3.0, LOGO_H)
		logo.size = Vector2(LOGO_H * 3.0, LOGO_H)
		logo.mouse_filter = Control.MOUSE_FILTER_IGNORE
		col.add_child(logo)

		var sub := Util.label(t("subtitle"), 15, THEME["dim"])
		sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		col.add_child(sub)
		return

	# 子页 / 无 logo 降级：纯文字标题
	var nl0 := Util.label(name_text_for(page) if page != "main" else t("title"),
		40 if page != "main" else 58, THEME["accent"])
	nl0.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	nl0.add_theme_constant_override("outline_size", 8)
	nl0.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.55))
	col.add_child(nl0)

	if page == "main":
		var sub := Util.label(t("subtitle"), 15, THEME["dim"])
		sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		col.add_child(sub)


func name_text_for(page: String) -> String:
	if page == "gallery":
		return "图 鉴" if _lang == "zh" else t("gallery")
	return "设 置" if _lang == "zh" else t("settings")


func _build_main_items() -> void:
	var g := get_node_or_null("/root/Game")
	var has_save: bool = g != null and g.has_method("has_save") and bool(g.has_save(1))

	_add_menu_item(t("start"), _on_start)
	_add_menu_item(t("continue"), _on_continue, not has_save)
	_add_menu_item(t("gallery"), func(): _show_page("gallery"))
	_add_menu_item(t("settings"), func(): _show_page("settings"))
	_add_menu_item(t("quit"), _on_quit)


func _build_settings_items() -> void:
	var g := get_node_or_null("/root/Game")

	# 语言
	var lang_row := _make_labeled_row(t("lang"), 130.0)
	var lang_ob := _make_option_button(260.0)
	lang_ob.add_item(t("lang_zh"))
	lang_ob.add_item(t("lang_en"))
	lang_ob.selected = 0 if _lang == "zh" else 1
	lang_ob.item_selected.connect(func(idx: int):
		_lang = "zh" if idx == 0 else "en"
		if g != null:
			g.set_setting("lang", _lang)
		_show_page("settings")
	)
	lang_row.add_child(lang_ob)
	body.add_child(lang_row)

	# 窗口模式
	var win_row := _make_labeled_row(t("window"), 130.0)
	var win_ob := _make_option_button(260.0)
	win_ob.add_item(t("windowed"))
	win_ob.add_item(t("fullscreen"))
	var is_full := g != null and String(g.settings.get("window_mode", "windowed")) == "fullscreen"
	win_ob.selected = 1 if is_full else 0
	win_ob.item_selected.connect(func(idx: int):
		var gg = load("res://scripts/core/golden_geometry.gd")
		if gg != null:
			gg.set_display_mode(idx == 1)
		if g != null:
			g.set_setting("window_mode", "fullscreen" if idx == 1 else "windowed")
	)
	win_row.add_child(win_ob)
	body.add_child(win_row)

	# 音量：喇叭按钮 + 滑块 + 百分比
	var vol_row := HBoxContainer.new()
	vol_row.custom_minimum_size = Vector2(item_width(), 44)
	vol_row.add_theme_constant_override("separation", 10)

	var vol_lbl := Util.label(t("volume"), 20, THEME["text"])
	vol_lbl.custom_minimum_size = Vector2(130.0, 0)
	vol_lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	vol_row.add_child(vol_lbl)

	var mute_btn := Button.new()
	mute_btn.name = "MuteBtn"
	mute_btn.text = "◁))"
	mute_btn.flat = true
	mute_btn.custom_minimum_size = Vector2(42, 42)
	mute_btn.add_theme_font_size_override("font_size", 16)
	mute_btn.add_theme_color_override("font_color", THEME["accent"])
	vol_row.add_child(mute_btn)

	var slider := HSlider.new()
	slider.name = "VolumeSlider"
	slider.min_value = 0.0
	slider.max_value = 1.0
	slider.step = 0.01
	var cur_vol := 1.0
	if g != null and g.settings.has("volume"):
		cur_vol = float(g.settings["volume"])
	slider.value = cur_vol
	slider.custom_minimum_size = Vector2(160, 42)
	slider.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	vol_row.add_child(slider)

	var pct := Util.label("%d%%" % int(round(cur_vol * 100.0)), 18, THEME["text"])
	pct.name = "VolumePct"
	pct.custom_minimum_size = Vector2(64, 0)
	pct.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	vol_row.add_child(pct)

	var _mute_restore := cur_vol if cur_vol > 0.0 else 1.0
	# 滑块联动：数字实时跟着变
	slider.value_changed.connect(func(v: float):
		pct.text = "%d%%" % int(round(v * 100.0))
		if v > 0.0:
			_mute_restore = v
		if g != null:
			g.set_setting("volume", v)
	)
	# 静音：滑块归零 + 数字 0%（不重建页面）
	mute_btn.pressed.connect(func():
		if slider.value > 0.0:
			_mute_restore = slider.value
			slider.value = 0.0
		else:
			slider.value = _mute_restore if _mute_restore > 0.0 else 1.0
	)
	body.add_child(vol_row)

	_add_back_item()


func _build_gallery_items() -> void:
	var tabs := HBoxContainer.new()
	tabs.name = "TabBar"
	tabs.custom_minimum_size = Vector2(item_width(), 40)
	tabs.alignment = BoxContainer.ALIGNMENT_CENTER
	tabs.add_theme_constant_override("separation", 8)
	body.add_child(tabs)

	var gallery = load("res://scripts/ui/gallery_view.gd")
	if gallery == null:
		return
	var view := Control.new()
	view.name = "GalleryView"
	view.set_script(gallery)
	view.custom_minimum_size = Vector2(item_width(), 420)
	body.add_child(view)
	view.build(str(_tab_current), _lang, tabs, self)

	_add_back_item()


var _tab_current := "char"


func set_tab(tab: String) -> void:
	_tab_current = tab
	_show_page("gallery")


func _add_back_item() -> void:
	back_btn = Button.new()
	back_btn.name = "Back"
	back_btn.text = t("back")
	back_btn.flat = true
	back_btn.custom_minimum_size = Vector2(item_width(), 42)
	back_btn.add_theme_font_size_override("font_size", 20)
	back_btn.add_theme_color_override("font_color", THEME["dim"])
	back_btn.add_theme_color_override("font_hover_color", THEME["accent"])
	for st in ["normal", "hover", "pressed", "focus", "disabled"]:
		back_btn.add_theme_stylebox_override(st, Util.box(Color(0, 0, 0, 0)))
	back_btn.pressed.connect(func(): _show_page("main"))
	body.add_child(back_btn)


func _make_labeled_row(label_text: String, label_w: float) -> HBoxContainer:
	var row := HBoxContainer.new()
	row.custom_minimum_size = Vector2(item_width(), 44)
	row.add_theme_constant_override("separation", 12)
	var lb := Util.label(label_text, 20, THEME["text"])
	lb.custom_minimum_size = Vector2(label_w, 0)
	lb.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	row.add_child(lb)
	return row


func _make_option_button(w: float) -> OptionButton:
	var ob := OptionButton.new()
	ob.custom_minimum_size = Vector2(w, 40)
	ob.add_theme_font_size_override("font_size", 17)
	var sb := Util.box(Color(0.09, 0.08, 0.07, 0.94), THEME["accent_dim"], 8, 1)
	sb.content_margin_right = 16
	sb.content_margin_left = 12
	for st in ["normal", "hover", "pressed", "focus"]:
		ob.add_theme_stylebox_override(st, sb)
	var pop := Util.box(Color(0.07, 0.07, 0.08, 0.98), THEME["accent_dim"], 8, 1)
	ob.get_popup().add_theme_stylebox_override("panel", pop)
	ob.add_theme_color_override("font_color", THEME["text"])
	return ob


# ---------------------------------------------------------------------
#  菜单项：扁平无框 + 悬浮放大变色
# ---------------------------------------------------------------------
func _add_menu_item(text: String, cb: Callable, disabled: bool = false) -> void:
	var b := Button.new()
	b.name = "Item_" + text.replace(" ", "")
	b.text = text
	b.flat = true
	b.disabled = disabled
	b.custom_minimum_size = Vector2(item_width(), ROW_HEIGHT)
	b.add_theme_font_size_override("font_size", 26)
	for st in ["normal", "hover", "pressed", "focus", "disabled"]:
		b.add_theme_stylebox_override(st, Util.box(Color(0, 0, 0, 0)))
	b.add_theme_color_override("font_color", THEME["dim"] if disabled else THEME["text"])
	b.add_theme_color_override("font_hover_color", THEME["accent"])
	b.add_theme_color_override("font_pressed_color", THEME["accent"])
	b.add_theme_color_override("font_disabled_color", Color(0.38, 0.36, 0.33))

	# pivot 必须先设，否则从左上角"长出去"
	b.resized.connect(func(): b.pivot_offset = b.size * 0.5)
	b.mouse_entered.connect(func(): _hover(b, true))
	b.mouse_exited.connect(func(): _hover(b, false))
	b.focus_entered.connect(func(): _hover(b, true))
	b.focus_exited.connect(func(): _hover(b, false))
	if not disabled:
		b.pressed.connect(cb)

	body.add_child(b)
	_buttons.append(b)


func _hover(b: Button, on: bool) -> void:
	if not is_instance_valid(b):
		return
	if b.disabled:
		return
	if b.pivot_offset == Vector2.ZERO:
		b.pivot_offset = b.size * 0.5
	var tw := create_tween()
	tw.set_parallel(true)
	tw.tween_property(b, "scale", Vector2.ONE * (HOVER_SCALE if on else 1.0), ANIM_TIME)
	# 颜色直接写，不依赖可读回的 theme 值
	b.add_theme_color_override("font_color", THEME["accent"] if on else THEME["text"])


# ---------------------------------------------------------------------
#  动作
# ---------------------------------------------------------------------
func _on_start() -> void:
	var g := get_node_or_null("/root/Game")
	if g != null:
		g.gs.from_dict({})
		g.gs.set_player_name("沈青崖")
		g.next_spawn = "start"
		g.current_scene_key = "intro"
		g.goto_scene(INTRO_SCENE)


func _on_continue() -> void:
	var g := get_node_or_null("/root/Game")
	if g == null:
		return
	if not g.load_game(1):
		return
	var key := String(g.current_scene_key)
	if key == "" or key == "title" or key == "chapter_end" or key == "main":
		key = "village"
	g.goto_scene_key(key, "start")


func _on_quit() -> void:
	get_tree().quit()


func _fade_in() -> void:
	modulate.a = 0.0
	var tw := create_tween()
	tw.tween_property(self, "modulate:a", 1.0, 0.45)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == KEY_ESCAPE:
			if _page != "main":
				_show_page("main")
			else:
				_on_quit()


# ---------------------------------------------------------------------
#  背景漂浮光点（主题动效，只改位置，不碰游戏状态）
# ---------------------------------------------------------------------
class _Motes extends Control:
	var _pts: Array = []
	var _t := 0.0

	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		var n := 46
		for i in n:
			_pts.append({
				"x": randf(),
				"y": randf(),
				"spd": 0.006 + randf() * 0.014,
				"r": 1.0 + randf() * 2.2,
				"a": 0.10 + randf() * 0.22,
			})

	func _process(delta: float) -> void:
		_t += delta
		for p in _pts:
			var d: Dictionary = p
			d["y"] = float(d["y"]) - float(d["spd"]) * delta
			if float(d["y"]) < -0.02:
				d["y"] = 1.02
				d["x"] = randf()
		queue_redraw()

	func _draw() -> void:
		var sz := size
		if sz.x <= 0:
			return
		for p in _pts:
			var d: Dictionary = p
			var pos := Vector2(float(d["x"]) * sz.x, float(d["y"]) * sz.y)
			var a := float(d["a"]) * (0.65 + 0.35 * sin(_t * 1.6 + float(d["x"]) * 12.0))
			draw_circle(pos, float(d["r"]), Color(1.0, 0.88, 0.62, a))
