extends Control
## 标题画面：背景 + logo + 金色描边按钮 + 淡入。
## 全部代码构建，缺图自动降级为水墨渐变色块。

const Util = preload("res://scripts/core/util.gd")

const INTRO_SCENE := "res://scenes/Intro.tscn"
const VILLAGE_SCENE := "res://scenes/village/Village.tscn"

var _logo: TextureRect
var _title_label: Label
var _btn_box: VBoxContainer
var _buttons: Array = []
var _ready_to_input := false


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	if has_method("set_anchors_and_offsets_preset"):
		set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_build()
	_fade_in()


# ---------------------------------------------------------------------
func _build() -> void:
	var vp := Vector2(1280, 720)

	# --- 背景（1920×1080，必须 STRETCH_SCALE + EXPAND_IGNORE_SIZE 才会铺满）---
	var bg_tex := Util.tex("res://assets/ui/title_bg.png")
	if bg_tex != null:
		var bg := TextureRect.new()
		bg.texture = bg_tex
		bg.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		bg.stretch_mode = TextureRect.STRETCH_SCALE
		bg.set_anchors_preset(Control.PRESET_FULL_RECT)
		if bg.has_method("set_anchors_and_offsets_preset"):
			bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(bg)
	else:
		_paint_fallback_bg()

	# --- 暗角（同尺寸处理）---
	var vig := Util.tex("res://assets/ui/vignette.png")
	if vig != null:
		var v := TextureRect.new()
		v.texture = vig
		v.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		v.stretch_mode = TextureRect.STRETCH_SCALE
		v.set_anchors_preset(Control.PRESET_FULL_RECT)
		if v.has_method("set_anchors_and_offsets_preset"):
			v.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		v.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(v)
	else:
		_vignette_fallback()

	# --- LOGO（900×300，缩到 560 宽左右居中）---
	var logo_tex := Util.tex("res://assets/ui/logo.png")
	if logo_tex != null:
		_logo = TextureRect.new()
		_logo.texture = logo_tex
		_logo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		_logo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		_logo.custom_minimum_size = Vector2(600, 200)
		_logo.size = Vector2(600, 200)
		_logo.position = Vector2(vp.x * 0.5 - 300, 70)
		_logo.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(_logo)
		# logo 轻柔漂浮
		var lt := create_tween().set_loops()
		lt.tween_property(_logo, "position:y", 80.0, 2.6).set_trans(Tween.TRANS_SINE)
		lt.tween_property(_logo, "position:y", 70.0, 2.6).set_trans(Tween.TRANS_SINE)
	else:
		# 无 logo 图：用文字做标题（中文字体自带）
		var holder := Control.new()
		holder.position = Vector2(0, 100)
		holder.size = Vector2(vp.x, 220)
		holder.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(holder)

		_title_label = Util.label("沧 海 行", 92, Util.GOLD_LIGHT)
		_title_label.position = Vector2(0, 0)
		_title_label.size = Vector2(vp.x, 120)
		_title_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		_title_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		_title_label.add_theme_constant_override("outline_size", 12)
		holder.add_child(_title_label)

		var sub := Util.label("C A N G   H A I   X I N G", 18, Color(0.72, 0.66, 0.52))
		sub.position = Vector2(0, 128)
		sub.size = Vector2(vp.x, 26)
		sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		holder.add_child(sub)

		var tag := Util.label("一 柄 断 剑 · 半 卷 江 湖", 21, Color(0.82, 0.76, 0.62))
		tag.position = Vector2(0, 168)
		tag.size = Vector2(vp.x, 30)
		tag.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		holder.add_child(tag)

	# --- 按钮组 ---
	_btn_box = VBoxContainer.new()
	_btn_box.add_theme_constant_override("separation", 18)
	_btn_box.position = Vector2(vp.x * 0.5 - 140, 400)
	_btn_box.custom_minimum_size = Vector2(280, 0)
	add_child(_btn_box)

	var g := get_node_or_null("/root/Game")
	var has_save: bool = g != null and g.has_method("has_save") and bool(g.has_save(1))

	_add_button("开 始 游 戏", _on_start)
	_add_button("继 续 行 程", _on_continue, not has_save)
	_add_button("退 出 江 湖", _on_quit)

	# 底部版本信息
	var ver := Util.label("《沧海行》 Demo v0.1   ·   Godot 4.7 + C++ GDExtension", 14,
			Color(0.55, 0.52, 0.46))
	ver.position = Vector2(24, vp.y - 34)
	ver.size = Vector2(700, 22)
	add_child(ver)

	var tip := Util.label("序章 · 雨夜破庙 —— 至 梧桐村章节终", 14, Color(0.55, 0.52, 0.46))
	tip.position = Vector2(vp.x - 380, vp.y - 34)
	tip.size = Vector2(360, 22)
	tip.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	add_child(tip)


func _add_button(text: String, cb: Callable, disabled: bool = false) -> void:
	var b := Util.button(text, 25)
	b.custom_minimum_size = Vector2(260, 52)
	b.disabled = disabled
	b.pressed.connect(cb)
	_btn_box.add_child(b)
	_buttons.append(b)


func _paint_fallback_bg() -> void:
	# 水墨山水感：三层渐变色块 + 远山剪影
	var base := ColorRect.new()
	base.color = Color("161a20")
	base.set_anchors_preset(Control.PRESET_FULL_RECT)
	if base.has_method("set_anchors_and_offsets_preset"):
		base.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	base.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(base)

	# 天空渐变
	var sky := GradientTexture2D.new()
	sky.width = 4
	sky.height = 256
	var grad := Gradient.new()
	grad.set_color(0, Color("2a3a4a"))
	grad.set_color(1, Color("0d1015"))
	sky.gradient = grad
	sky.fill_from = Vector2(0, 0)
	sky.fill_to = Vector2(0, 1)

	var sky_rect := TextureRect.new()
	sky_rect.texture = sky
	sky_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	sky_rect.stretch_mode = TextureRect.STRETCH_SCALE
	sky_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	if sky_rect.has_method("set_anchors_and_offsets_preset"):
		sky_rect.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	sky_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(sky_rect)

	# 远山（程序化多边形）
	_mountain(Vector2(0, 560), 720, Color("1a232c"), 0.6)
	_mountain(Vector2(-100, 620), 800, Color("141b22"), 1.0)
	_mountain(Vector2(760, 600), 700, Color("111820"), 0.9)


func _mountain(origin: Vector2, w: float, c: Color, scale_f: float) -> void:
	var poly := Polygon2D.new()
	var pts := PackedVector2Array()
	pts.append(origin)
	var steps := 9
	var rng := RandomNumberGenerator.new()
	rng.seed = int(origin.x * 7 + origin.y)
	for i in range(steps + 1):
		var t := float(i) / float(steps)
		var x := origin.x + t * w
		var h := (sin(t * 3.1) * 0.6 + 0.4) * 150.0 * scale_f + rng.randf() * 30.0
		pts.append(Vector2(x, origin.y - h))
	pts.append(Vector2(origin.x + w, origin.y + 400))
	pts.append(Vector2(origin.x, origin.y + 400))
	poly.polygon = pts
	poly.color = c
	poly.z_index = -5
	add_child(poly)


func _vignette_fallback() -> void:
	var v := ColorRect.new()
	v.color = Color(0, 0, 0, 0.35)
	v.set_anchors_preset(Control.PRESET_FULL_RECT)
	if v.has_method("set_anchors_and_offsets_preset"):
		v.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(v)


# ---------------------------------------------------------------------
func _fade_in() -> void:
	modulate.a = 0.0
	var tw := create_tween()
	tw.tween_property(self, "modulate:a", 1.0, 0.7)

	# 标题轻微漂浮
	if _title_label != null:
		var t2 := create_tween().set_loops()
		t2.tween_property(_title_label, "position:y", 116.0, 2.4).set_trans(Tween.TRANS_SINE)
		t2.tween_property(_title_label, "position:y", 110.0, 2.4).set_trans(Tween.TRANS_SINE)

	await get_tree().create_timer(0.5).timeout
	_ready_to_input = true
	if not _buttons.is_empty():
		for b in _buttons:
			if not (b as Button).disabled:
				(b as Button).grab_focus()
				break


# ---------------------------------------------------------------------
func _on_start() -> void:
	var g := get_node_or_null("/root/Game")
	if g == null:
		get_tree().change_scene_to_file(INTRO_SCENE)
		return
	# 全新游戏：重置状态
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
	if key == "" or key == "title" or key == "chapter_end":
		key = "village"
	g.goto_scene_key("village", "start")


func _on_quit() -> void:
	get_tree().quit()


func _unhandled_input(event: InputEvent) -> void:
	if not _ready_to_input:
		return
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == KEY_ESCAPE:
			_on_quit()
