extends Control
## 序章开场：黑屏白字逐行淡入（「十年前，沧浪剑派一夜覆灭……」）。
## 播完自动进破庙场景（Shrine），由 Shrine 播放 intro_shrine 对话。
## 任意键可跳过。

const Util = preload("res://scripts/core/util.gd")

const LINES := [
	"十年前，沧浪剑派一夜覆灭。",
	"山上火起，映红了半个夜空。",
	"有人说是仇家寻来，",
	"也有人说，是山门里出了别的东西。",
	"",
	"那一夜之后，江湖上再没人提起「沧浪」二字。",
	"",
	"……",
	"",
	"十年后。雨夜。",
	"一个背剑的年轻人，在梧桐村外的破庙里醒了过来。",
]

const LINE_DELAY := 1.35
const FADE_TIME := 0.75

var _label: Label
var _skip := false
var _done := false


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	if has_method("set_anchors_and_offsets_preset"):
		set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	# 纯黑幕
	var bg := ColorRect.new()
	bg.color = Color(0, 0, 0, 1)
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	if bg.has_method("set_anchors_and_offsets_preset"):
		bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(bg)

	_label = Util.label("", 30, Color(0.92, 0.90, 0.84))
	_label.set_anchors_preset(Control.PRESET_FULL_RECT)
	if _label.has_method("set_anchors_and_offsets_preset"):
		_label.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_label.add_theme_constant_override("outline_size", 4)
	_label.modulate.a = 0.0
	add_child(_label)

	# 跳过提示
	var skip := Util.label("按任意键跳过", 15, Color(0.42, 0.40, 0.36))
	skip.position = Vector2(1100, 676)
	skip.size = Vector2(160, 22)
	add_child(skip)

	_play()


func _play() -> void:
	await get_tree().create_timer(0.6).timeout
	for i in LINES.size():
		if _done:
			return
		var text := String(LINES[i])
		if _skip:
			break

		if text == "":
			await get_tree().create_timer(0.35).timeout
			continue

		_label.text = text
		_label.modulate.a = 0.0
		var tw := create_tween()
		tw.tween_property(_label, "modulate:a", 1.0, FADE_TIME)
		await tw.finished
		if _done or _skip:
			break
		await get_tree().create_timer(LINE_DELAY).timeout

		if _done or _skip:
			break
		var tw2 := create_tween()
		tw2.tween_property(_label, "modulate:a", 0.0, FADE_TIME * 0.8)
		await tw2.finished

	if _done:
		return
	_go_next()


func _go_next() -> void:
	if _done:
		return
	_done = true
	var g := get_node_or_null("/root/Game")
	if g == null:
		return
	# 序章结束后进破庙（醒来处）
	g.next_spawn = "start"
	g.goto_scene_key("shrine", "start")


func _input(event: InputEvent) -> void:
	if _done:
		return
	var pressed := false
	if event is InputEventKey and event.pressed and not event.echo:
		pressed = true
	elif event is InputEventMouseButton and event.pressed:
		pressed = true
	if not pressed:
		return
	if not _skip:
		_skip = true
		get_viewport().set_input_as_handled()
		# 立刻快进到结束
		if is_instance_valid(_label):
			_label.text = LINES[LINES.size() - 1]
			_label.modulate.a = 1.0
		var tw := create_tween()
		tw.tween_interval(1.2)
		tw.tween_callback(_go_next)
	else:
		_go_next()
