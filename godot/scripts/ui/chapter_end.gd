extends Control
## 章节结束卡：「第一章 · 梧桐村 完」淡入淡出。
## 也支持 ChapterEnd.tscn 直接作为场景加载。
##
## 原版素材接入：
##   jh_panel_main.png        1024×576 云纹暗底（放大铺满，压暗后当星空纹理）
##   jh_panel_title_bar.png   423×56   金边黑底云纹标题条（两端尖角 → 九宫格边距 26）
##   jh_ornament_v.png        37×733   竖花纹线，旋转成横线当分隔
##
## 时序（全部用 await 串行，便于整体调快/调慢）：
##   0.4s 黑 → 1.1s 主标题 → 0.5s 停 → 0.9s 副标题 → 0.35s → 0.8s 落款
##   → 1.0s → 0.6s 提示 → 无限闪烁，任意键返回标题

const Util = preload("res://scripts/core/util.gd")

const ChapterText := "第一章 · 梧桐村 完"
const SubText := "梧桐叶落时，江湖路始开。"
const QuoteText := "「宝剑无锋，其志在野。」"

var _bg: Control
var _scrim: ColorRect
var _bar_main: Panel
var _bar_sub: Panel
var _title: Label
var _subtitle: Label
var _quote: Label
var _hint: Label
var _hint_tween: Tween
var _guard_ms := 0


func _ready() -> void:
	# village.gd 目前是把它挂在 CanvasLayer 下的，这里兜一手：
	# 万一将来改成直接 add_child 到 Node2D（如对话/任务日志那样），也不会被相机带走。
	Util.ensure_canvas(self, 100)
	set_anchors_preset(Control.PRESET_FULL_RECT)
	if has_method("set_anchors_and_offsets_preset"):
		set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	_build()
	_guard_ms = Time.get_ticks_msec()
	_play()


func _build() -> void:
	# ---------- 黑底 ----------
	_scrim = ColorRect.new()
	_scrim.color = Color(0, 0, 0, 1)
	_scrim.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_scrim.set_anchors_preset(Control.PRESET_FULL_RECT)
	if _scrim.has_method("set_anchors_and_offsets_preset"):
		_scrim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(_scrim)

	# ---------- 云纹底（放大超出屏幕，铺满无接缝感） ----------
	_bg = Util.backdrop(Util.UI_MAIN, 0.42)
	_bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	if _bg.has_method("set_anchors_and_offsets_preset"):
		_bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	# 放大一点避免看到边缘
	_bg.scale = Vector2(1.35, 1.35)
	_bg.pivot_offset = Vector2(640, 360)
	_bg.position = Vector2(-224, -126)
	_bg.modulate.a = 0.0
	add_child(_bg)

	# ---------- 主标题条 ----------
	_bar_main = Panel.new()
	_bar_main.add_theme_stylebox_override("panel",
			Util.nine(Util.UI_TITLE_BAR, Color(0.07, 0.06, 0.05, 0.90), Util.GOLD_DARK, 26, 1.0))
	_bar_main.size = Vector2(480, 64)
	_bar_main.position = Vector2(640 - 240, 244)
	_bar_main.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_bar_main.modulate.a = 0.0
	add_child(_bar_main)

	# ---------- 副标题条（窄一些） ----------
	_bar_sub = Panel.new()
	_bar_sub.add_theme_stylebox_override("panel",
			Util.nine(Util.UI_TITLE_BAR, Color(0.07, 0.06, 0.05, 0.82), Color(0.42, 0.35, 0.18), 26, 0.95))
	_bar_sub.size = Vector2(620, 44)
	_bar_sub.position = Vector2(640 - 310, 470)
	_bar_sub.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_bar_sub.modulate.a = 0.0
	add_child(_bar_sub)

	# ---------- 主标题 ----------
	_title = Util.label(ChapterText, 52, Util.GOLD_LIGHT)
	_title.size = Vector2(480, 60)
	_title.position = Vector2(0, 2)
	_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_title.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_title.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.8))
	_title.add_theme_constant_override("shadow_offset_x", 2)
	_title.add_theme_constant_override("shadow_offset_y", 3)
	_bar_main.add_child(_title)

	# ---------- 副标题 ----------
	_subtitle = Util.label(SubText, 24, Color(0.86, 0.80, 0.66))
	_subtitle.size = Vector2(620, 40)
	_subtitle.position = Vector2(0, 2)
	_subtitle.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_subtitle.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_subtitle.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.8))
	_subtitle.add_theme_constant_override("shadow_offset_x", 2)
	_subtitle.add_theme_constant_override("shadow_offset_y", 2)
	_bar_sub.add_child(_subtitle)

	# ---------- 中间花纹分隔 ----------
	var mid_div := Util.divider_h(360)
	mid_div.position = Vector2(640 - 180, 336)
	mid_div.modulate.a = 0.75
	add_child(mid_div)

	# ---------- 落款 ----------
	_quote = Util.label(QuoteText, 19, Color(0.62, 0.58, 0.50))
	_quote.size = Vector2(600, 28)
	_quote.position = Vector2(640 - 300, 366)
	_quote.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_quote.modulate.a = 0.0
	add_child(_quote)

	# ---------- 提示 ----------
	_hint = Util.label("按任意键返回标题", 17, Color(0.52, 0.50, 0.45))
	_hint.size = Vector2(600, 26)
	_hint.position = Vector2(640 - 300, 556)
	_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_hint.modulate.a = 0.0
	add_child(_hint)


# ---------------------------------------------------------------------
#  演出
# ---------------------------------------------------------------------
func _play() -> void:
	# 1) 黑场稍停
	await get_tree().create_timer(0.4).timeout
	# 2) 云纹底淡入
	var tw := create_tween()
	tw.tween_property(_bg, "modulate:a", 0.32, 1.0)
	# 3) 主标题条 + 主标题
	var tw2 := create_tween()
	tw2.set_parallel(true)
	tw2.tween_property(_bar_main, "modulate:a", 1.0, 1.1)
	tw2.tween_property(_bar_main, "position:x", _bar_main.position.x, 1.1)
	await get_tree().create_timer(1.1).timeout
	await get_tree().create_timer(0.5).timeout

	# 4) 副标题条
	var tw3 := create_tween()
	tw3.tween_property(_bar_sub, "modulate:a", 1.0, 0.9)
	await get_tree().create_timer(0.9).timeout
	await get_tree().create_timer(0.35).timeout

	# 5) 落款
	var tw4 := create_tween()
	tw4.tween_property(_quote, "modulate:a", 1.0, 0.8)
	await get_tree().create_timer(0.8).timeout
	await get_tree().create_timer(1.0).timeout

	# 6) 提示（呼吸闪烁）
	var tw5 := create_tween()
	tw5.tween_property(_hint, "modulate:a", 1.0, 0.6)
	await get_tree().create_timer(0.6).timeout
	_hint_tween = create_tween().set_loops(0)
	_hint_tween.tween_property(_hint, "modulate:a", 0.35, 1.1)
	_hint_tween.tween_property(_hint, "modulate:a", 1.0, 1.1)


# ---------------------------------------------------------------------
#  输入：任意键返回标题（1.2s 防误触）
# ---------------------------------------------------------------------
func _input(event: InputEvent) -> void:
	var ok := false
	if event is InputEventKey and event.pressed and not event.echo:
		ok = true
	elif event is InputEventMouseButton and event.pressed:
		ok = true
	if not ok:
		return
	if Time.get_ticks_msec() - _guard_ms < 1200:
		return
	get_viewport().set_input_as_handled()
	_back_to_title()


func _back_to_title() -> void:
	if _hint_tween != null and _hint_tween.is_valid():
		_hint_tween.kill()
	var g := get_node_or_null("/root/Game")
	if g != null and g.has_method("goto_scene"):
		g.goto_scene("res://scenes/Title.tscn")
	else:
		get_tree().change_scene_to_file("res://scenes/Title.tscn")
