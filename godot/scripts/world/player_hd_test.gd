extends Node2D
## =====================================================================
##  角色控制测试场（HD）
##
##  与 WalkTest.tscn 的区别：
##    WalkTest  只循环播放，不看输入 —— 用来看单条动画本身
##    这个       按方向键才动，看的是「操作手感」和「朝向切换」
##
##  资源：
##    walk_right_hd.png  向右行走（8 帧，侧视）
##    idle_front_hd.png  正面待机（4 帧）
##
##  朝向规则（用户要求）：
##    往右走 -> 侧身朝右（walk_right_hd 原图）
##    往左走 -> 侧身朝左（同一套水平翻转，像素完全对称）
##    往上走 -> 背身（用待机图的背面行；没有专门背面时退回正面）
##    往下走 -> 正面（待机图的正面）
##    停下   -> 正面待机动画
##
##  操作：
##    方向键 / WASD   移动
##    Shift           加速
##    Tab             调试信息开关
##    F               网格
##    1 2 3           显示高度 160 / 240 / 320
## =====================================================================

const WALK_RIGHT := "res://assets/char/walk_right_hd.png"
const WALK_DOWN := "res://assets/char/walk_down_hd.png"
const WALK_UP := "res://assets/char/walk_up_hd.png"
const IDLE_SHEET := "res://assets/char/idle_front_hd.png"
const GRASS := "res://assets/tiles/grass.png"
const TILE := 128

const DISPLAY_H := 160.0
const SPEED := 170.0
const RUN_MULT := 1.7
const WALK_FPS := 10.0
const WALK_FRAMES := 8

var _player: Node2D
var _sprite: AnimatedSprite2D
var _label: Label
var _grid: Node2D
var _show_debug := true
var _show_grid := false
var _facing := "down"


func _ready() -> void:
	_build_ground()
	_build_player()
	_build_overlay()


func _build_ground() -> void:
	var tex: Texture2D = load(GRASS)
	if tex == null:
		return
	var layer := Node2D.new()
	layer.name = "Ground"
	add_child(layer)
	var vp := get_viewport_rect().size
	for y in range(-1, int(ceil(vp.y * 2.0 / TILE)) + 2):
		for x in range(-1, int(ceil(vp.x * 2.0 / TILE)) + 2):
			var s := Sprite2D.new()
			s.texture = tex
			s.centered = false
			s.position = Vector2(x * TILE, y * TILE)
			layer.add_child(s)


func _build_player() -> void:
	_player = Node2D.new()
	_player.name = "Player"
	var vp := get_viewport_rect().size
	_player.position = Vector2(vp.x * 0.5, vp.y * 0.6)
	_player.z_index = 10
	add_child(_player)

	_sprite = AnimatedSprite2D.new()
	_sprite.name = "Sprite"
	_player.add_child(_sprite)

	var frames := SpriteFrames.new()
	if frames.has_animation("default"):
		frames.remove_animation("default")

	var idle: Texture2D = load(IDLE_SHEET)

	#   ---- 三个方向的行走素材，各 8 帧 ----
	#     right : 侧视（向左走时水平翻转这一套）
	#     down  : 正面朝镜头走近
	#     up    : 背身走远
	var sheets := {
		"walk_right": load(WALK_RIGHT),
		"walk_down": load(WALK_DOWN),
		"walk_up": load(WALK_UP),
	}
	for key in sheets.keys():
		var tex: Texture2D = sheets[key]
		if tex == null:
			continue
		var fw: int = tex.get_width() / WALK_FRAMES
		var fh: int = tex.get_height()
		frames.add_animation(key)
		frames.set_animation_speed(key, WALK_FPS)
		frames.set_animation_loop(key, true)
		for c in range(WALK_FRAMES):
			var at := AtlasTexture.new()
			at.atlas = tex
			at.region = Rect2(c * fw, 0, fw, fh)
			frames.add_frame(key, at)

	#   ---- 待机：正面 4 帧 ----
	if idle != null:
		var iw: int = idle.get_width() / 4
		var ih: int = idle.get_height()
		frames.add_animation("idle")
		frames.set_animation_speed("idle", 4.0)
		frames.set_animation_loop("idle", true)
		for c in range(4):
			var at2 := AtlasTexture.new()
			at2.atlas = idle
			at2.region = Rect2(c * iw, 0, iw, ih)
			frames.add_frame("idle", at2)

	if frames.get_animation_names().is_empty():
		push_error("no usable sprite sheet")
		return
	_sprite.sprite_frames = frames

	var first: String = "idle" if "idle" in frames.get_animation_names() else frames.get_animation_names()[0]
	var t: Texture2D = frames.get_frame_texture(first, 0)
	if t:
		_sprite.scale = Vector2.ONE * (DISPLAY_H / t.get_height())
	_sprite.animation = first
	#   ★ 一开始不要 play()：玩家没按键就不该有行走动画
	_sprite.frame = 0


func _build_overlay() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	_label = Label.new()
	_label.position = Vector2(16, 12)
	_label.add_theme_font_size_override("font_size", 18)
	_label.add_theme_color_override("font_color", Color(0.05, 0.05, 0.08))
	_label.add_theme_color_override("font_outline_color", Color(1, 1, 1, 0.92))
	_label.add_theme_constant_override("outline_size", 6)
	layer.add_child(_label)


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
	var moving := v.length() > 0.0
	var spd := SPEED * (RUN_MULT if running else 1.0)
	if moving:
		v = v.normalized()
		_player.position += v * spd * delta
		#   ★ 朝向：横向优先（左右显示侧身），纵向才显示正/背面
		if absf(v.x) > 0.1:
			_facing = "right" if v.x > 0.0 else "left"
		elif v.y < -0.1:
			_facing = "up"
		else:
			_facing = "down"

	var want := "idle"
	if moving:
		match _facing:
			"up":
				want = "walk_up"
			"down":
				want = "walk_down"
			_:
				want = "walk_right"      # 左右共用侧视素材
	var names := _sprite.sprite_frames.get_animation_names()
	if not (want in names):
		want = "idle" if "idle" in names else names[0]

	#    ★ 只有动画名变了才 play()：play() 每帧调会把播放头重置到 0
	if _sprite.animation != want:
		_sprite.play(want)
	elif moving and not _sprite.is_playing():
		_sprite.play(want)

	#    只有侧视素材需要镜像；正面/背面本身是对称的朝向
	_sprite.flip_h = (_facing == "left" and want == "walk_right")

	if _show_debug:
		_label.text = "朝向: %s    动画: %s    帧: %d/%d    速度: %.0f px/s\n" % [
			_facing, _sprite.animation, _sprite.frame,
			max(1, _sprite.sprite_frames.get_frame_count(_sprite.animation)),
			spd if moving else 0.0]
		_label.text += "方向键/WASD 移动 · Shift 加速 · Tab 调试 · F 网格 · 1-3 缩放"


func _input(e: InputEvent) -> void:
	if not (e is InputEventKey and e.pressed and not e.echo):
		return
	match e.keycode:
		KEY_TAB:
			_show_debug = not _show_debug
			_label.visible = _show_debug
		KEY_F:
			_show_grid = not _show_grid
			if _show_grid and _grid == null:
				_draw_grid()
			elif _grid:
				_grid.visible = _show_grid
		KEY_1:
			_set_display(160.0)
		KEY_2:
			_set_display(240.0)
		KEY_3:
			_set_display(320.0)


func _set_display(h: float) -> void:
	var t := _sprite.sprite_frames.get_frame_texture(_sprite.animation, 0)
	if t:
		_sprite.scale = Vector2.ONE * (h / t.get_height())


func _draw_grid() -> void:
	_grid = Node2D.new()
	_grid.name = "Grid"
	add_child(_grid)
	for y in range(0, 30):
		var l := Line2D.new()
		l.add_point(Vector2(-500, y * 32))
		l.add_point(Vector2(2200, y * 32))
		l.width = 1.0
		l.default_color = Color(0, 0, 0, 0.15)
		_grid.add_child(l)
