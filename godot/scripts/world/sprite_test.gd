extends Node2D
## =====================================================================
##  草地测试场 —— 只保留「人物 + 一片草地」，用于角色动作验证。
##
##  刻意什么都不放：没有 NPC、没有房子、没有对话、没有 UI。
##  唯一的目的：一眼看清角色的四向朝向、行走/奔跑循环、脚步对齐。
##
##  操作：
##    方向键 / WASD      移动（左=侧身、右=侧身、上=背身、下=正面）
##    Shift              奔跑
##    Tab                切换「角色调试信息」叠加层（当前朝向 / 帧号 / 速度）
##    1 / 2 / 3          缩放：1x / 2x / 3x（看像素对齐用）
##    F                  显示/隐藏脚下网格（判断有没有滑步）
## =====================================================================

const PLAYER_SHEET := "res://assets/char/player_shenqingya.png"
const PLAYER_RUN := "res://assets/char/player_shenqingya_run.png"
const PLAYER_IDLE := "res://assets/char/idle_front.png"
const GRASS := "res://assets/tiles/grass.png"

const TILE := 128
const VIEW_W := 1600
const VIEW_H := 900

var _player: Node2D
var _sprite: AnimatedSprite2D
var _label: Label
var _grid: Node2D
var _speed := 200.0
var _show_debug := true
var _show_grid := false
var _zoom := 1.0
var _last_dir := "down"
var force_dir := ""       # 非空时锁定朝向（调试/截图用）


func _ready() -> void:
	_build_ground()
	_build_grid()
	_build_player()
	_build_overlay()


# ---------------------------------------------------------------- 地面
func _build_ground() -> void:
	var tex := load(GRASS)
	if tex == null:
		push_error("missing grass texture")
		return
	var layer := Node2D.new()
	layer.name = "Ground"
	add_child(layer)
	#   铺满视口并外扩一圈，摄像机移动时不会看到边
	var cols := int(ceil(VIEW_W * 2.0 / TILE)) + 2
	var rows := int(ceil(VIEW_H * 2.0 / TILE)) + 2
	for y in range(-1, rows):
		for x in range(-1, cols):
			var s := Sprite2D.new()
			s.texture = tex
			s.centered = false
			s.position = Vector2(x * TILE, y * TILE)
			layer.add_child(s)


func _build_grid() -> void:
	_grid = Node2D.new()
	_grid.name = "Grid"
	_grid.visible = false
	add_child(_grid)


func _draw_grid_lines() -> void:
	#   32px 一格：角色脚印应该稳定落在格子上，滑步会立刻看出来
	for i in _grid.get_children():
		i.queue_free()
	var span := 40
	for y in range(-span, span):
		var l := Line2D.new()
		l.add_point(Vector2(-span * 32, y * 32))
		l.add_point(Vector2(span * 32, y * 32))
		l.width = 1.0
		l.default_color = Color(0, 0, 0, 0.18)
		_grid.add_child(l)
	for x in range(-span, span):
		var l := Line2D.new()
		l.add_point(Vector2(x * 32, -span * 32))
		l.add_point(Vector2(x * 32, span * 32))
		l.width = 1.0
		l.default_color = Color(0, 0, 0, 0.18)
		_grid.add_child(l)


# ---------------------------------------------------------------- 角色
func _build_player() -> void:
	_player = Node2D.new()
	_player.name = "Player"
	_player.position = Vector2(VIEW_W * 0.5, VIEW_H * 0.55)
	_player.z_index = 10
	add_child(_player)

	_sprite = AnimatedSprite2D.new()
	_sprite.name = "Sprite"
	_player.add_child(_sprite)

	var frames := SpriteFrames.new()
	if frames.has_animation("default"):
		frames.remove_animation("default")
	var sheet := load(PLAYER_SHEET)
	var run_sheet := load(PLAYER_RUN)
	var idle_sheet := load(PLAYER_IDLE)
	if sheet == null:
		push_error("missing player sheet")
		return

	#   行序与美术一致：0=down 1=left 2=right 3=up
	var dirs := ["down", "left", "right", "up"]
	#   ★ idle 只有 2 帧、单行（正面），单独注册；
	#     walk / run 仍是四向 4 行。
	if idle_sheet != null:
		var iw: int = idle_sheet.get_width() / 2
		var ih: int = idle_sheet.get_height()
		for row in range(4):
			var anim: String = "idle_" + str(dirs[row])
			frames.add_animation(anim)
			frames.set_animation_speed(anim, 3.5)     # 规范：待机 3~4 fps
			frames.set_animation_loop(anim, true)
			for c in range(2):
				var at := AtlasTexture.new()
				at.atlas = idle_sheet
				at.region = Rect2(c * iw, 0, iw, ih)
				frames.add_frame(anim, at)

	for anim_kind in ["walk", "run"]:
		var tex: Texture2D = sheet if anim_kind == "walk" else run_sheet
		if tex == null:
			continue
		var cols := 4 if anim_kind == "walk" else 6
		var fw := tex.get_width() / cols
		var fh := tex.get_height() / 4
		for row in range(4):
			var anim: String = "%s_%s" % [anim_kind, dirs[row]]
			frames.add_animation(anim)
			frames.set_animation_speed(anim, 10.0 if anim_kind == "walk" else 14.0)
			frames.set_animation_loop(anim, true)
			for c in range(cols):
				var at := AtlasTexture.new()
				at.atlas = tex
				at.region = Rect2(c * fw, row * fh, fw, fh)
				frames.add_frame(anim, at)
	_sprite.sprite_frames = frames
	#   屏幕高度恒定：帧高 160 → scale 1
	var fs := frames.get_frame_texture("walk_down", 0)
	if fs:
		_sprite.scale = Vector2.ONE * (160.0 / fs.get_height())
	#   ★ 不要 play() 之后立刻 stop()：那会把播放状态搞乱，
	#     后续 play() 可能不再推进帧。只需设定初始动画与帧。
	_sprite.animation = "walk_down"
	_sprite.frame = 0

	var cam := Camera2D.new()
	cam.name = "Camera"
	cam.position_smoothing_enabled = false
	_player.add_child(cam)


# ---------------------------------------------------------------- 叠加层
func _build_overlay() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	_label = Label.new()
	_label.position = Vector2(16, 12)
	_label.add_theme_font_size_override("font_size", 18)
	_label.add_theme_color_override("font_color", Color(0.05, 0.05, 0.08))
	_label.add_theme_color_override("font_outline_color", Color(1, 1, 1, 0.9))
	_label.add_theme_constant_override("outline_size", 6)
	layer.add_child(_label)


# ---------------------------------------------------------------- 逻辑
func _process(delta: float) -> void:
	var v := Vector2(
		Input.get_axis("ui_left", "ui_right"),
		Input.get_axis("ui_up", "ui_down"))
	if Input.is_key_pressed(KEY_A):
		v.x = -1.0
	if Input.is_key_pressed(KEY_D):
		v.x = 1.0
	if Input.is_key_pressed(KEY_W):
		v.y = -1.0
	if Input.is_key_pressed(KEY_S):
		v.y = 1.0

	var running := Input.is_key_pressed(KEY_SHIFT)
	var spd := _speed * (1.55 if running else 1.0)
	var moving := v.length() > 0.0
	if moving:
		v = v.normalized()
		_player.position += v * spd * delta

	var dir := _dir_for(v) if moving else _last_dir
	if force_dir != "":
		dir = force_dir
	if moving:
		_last_dir = dir
	var anim := "idle_" + dir if not moving else (("run_" if running else "walk_") + dir)

	#   ★★★ 动画切换只有一条规则：
	#     只在**动画名变了**时调 play()。play() 每次都把播放头重置到第 0 帧，
	#     每帧调一次就会永远停在第 0 帧（"手脚不动"）。
	#
	#     ★ 另外绝对不能对 idle 做 pause() + frame=0 ——
	#     idle 本身就是一个要循环播放的动画（2 帧呼吸），
	#     把它暂停在第 0 帧就等于「静态图」，这正是待机看起来不动的原因。
	if _sprite.animation != anim:
		_sprite.play(anim)

	if _show_debug:
		_label.text = "朝向: %s    动画: %s    帧: %d/%d    速度: %.0f px/s    缩放: %.1fx\n" % [
			dir, _sprite.animation, int(_sprite.frame),
			max(1, _sprite.sprite_frames.get_frame_count(_sprite.animation)),
			spd if moving else 0.0, _zoom]
		_label.text += "方向键/WASD 移动 · Shift 奔跑 · Tab 调试 · 1/2/3 缩放 · F 网格"


func _dir_for(v: Vector2) -> String:
	#   横向优先：斜向移动时显示侧身（更接近 2D 游戏惯例）
	if absf(v.x) > 0.1:
		return "left" if v.x < 0.0 else "right"
	if v.y < -0.1:
		return "up"
	return "down"


func _current_dir_name() -> String:
	var a := _sprite.animation
	for d in ["down", "left", "right", "up"]:
		if a.ends_with(d):
			return d
	return a


func _input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		match event.keycode:
			KEY_TAB:
				_show_debug = not _show_debug
				_label.visible = _show_debug
			KEY_F:
				_show_grid = not _show_grid
				_grid.visible = _show_grid
				if _show_grid and _grid.get_child_count() == 0:
					_draw_grid_lines()
			KEY_1:
				_set_zoom(1.0)
			KEY_2:
				_set_zoom(2.0)
			KEY_3:
				_set_zoom(3.0)


func _set_zoom(z: float) -> void:
	_zoom = z
	var cam: Camera2D = _player.get_node("Camera")
	cam.zoom = Vector2.ONE / z
