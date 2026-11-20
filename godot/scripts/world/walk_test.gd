extends Node2D
## =====================================================================
##  HD 行走测试场
##
##  这个场景只做一件事：把从视频抽帧得到的 HD 行走序列放到草地上跑起来，
##  让「看起来像不像在走路」可以直接用眼睛判断。
##
##  与 SpriteTest.tscn 的区别：
##    SpriteTest  是 128x160 四向全身测试场
##    这个       是单方向 HD（384x512）序列播放器，可调帧率/缩放/网格
##
##  资源约定（全部可选，缺哪个就跳过）：
##    walk_right_hd.png   向右行走，横向排列，帧宽 = 图宽 / 帧数
##    idle_front_hd.png   正面待机
##
##  操作：
##    Space        暂停 / 继续
##    ← →          逐帧后退 / 前进（暂停时）
##    ↑ ↓          加快 / 减慢播放帧率
##    1 2 3 4      显示尺寸：160 / 240 / 320 / 屏幕高度
##    F            脚下网格
##    H            水平翻转（同一套素材当“向左走”看）
## =====================================================================

const WALK_SHEET := "res://assets/char/walk_right_hd.png"
const IDLE_SHEET := "res://assets/char/idle_front_hd.png"
const GRASS := "res://assets/tiles/grass.png"
const TILE := 128

const FRAME_H := 512.0          # 素材帧高
const DISPLAY_H := 160.0        # 屏幕上的显示高度（与 player.gd 一致）

var _sprite: AnimatedSprite2D
var _label: Label
var _grid: Node2D
var _paused := false
var _fps := 10.0
var _scale_step := 0
var _flip := false
var _show_grid := false
var _show_idle := false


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
	var spr := AnimatedSprite2D.new()
	spr.name = "Sprite"
	var vp := get_viewport_rect().size
	spr.position = Vector2(vp.x * 0.5, vp.y * 0.72)
	spr.z_index = 10
	add_child(spr)
	_sprite = spr

	var frames := SpriteFrames.new()
	if frames.has_animation("default"):
		frames.remove_animation("default")

	var walk: Texture2D = load(WALK_SHEET)
	if walk != null:
		var n := 8
		var fw: int = walk.get_width() / n
		var fh: int = walk.get_height()
		frames.add_animation("walk")
		frames.set_animation_speed("walk", _fps)
		frames.set_animation_loop("walk", true)
		for c in range(n):
			var at := AtlasTexture.new()
			at.atlas = walk
			at.region = Rect2(c * fw, 0, fw, fh)
			frames.add_frame("walk", at)

	var idle: Texture2D = load(IDLE_SHEET)
	if idle != null:
		var n2 := 4
		var fw2: int = idle.get_width() / n2
		var fh2: int = idle.get_height()
		frames.add_animation("idle")
		frames.set_animation_speed("idle", 4.0)
		frames.set_animation_loop("idle", true)
		for c in range(n2):
			var at := AtlasTexture.new()
			at.atlas = idle
			at.region = Rect2(c * fw2, 0, fw2, fh2)
			frames.add_frame("idle", at)

	if frames.get_animation_names().is_empty():
		push_error("no sprite sheet loaded")
		return
	_sprite.sprite_frames = frames

	#   屏幕上恒定 160px 高：scale = DISPLAY_H / 素材帧高
	var first: String = "walk" if "walk" in frames.get_animation_names() else frames.get_animation_names()[0]
	var fs := frames.get_frame_texture(first, 0)
	if fs:
		_sprite.scale = Vector2.ONE * (DISPLAY_H / fs.get_height())
	_sprite.animation = first
	_sprite.play()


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


func _process(_delta: float) -> void:
	if _label == null or _sprite.sprite_frames == null:
		return
	if _sprite.sprite_frames.get_animation_names().is_empty():
		return
	_label.text = "动画: %s   帧: %d/%d   %.1f fps   显示高度: %d px   翻转: %s\n" % [
		_sprite.animation, _sprite.frame,
		_sprite.sprite_frames.get_frame_count(_sprite.animation),
		_sprite.sprite_frames.get_animation_speed(_sprite.animation),
		int(FRAME_H * _sprite.scale.y), str(_flip)]
	_label.text += "空格 暂停 · ←→ 逐帧 · ↑↓ 调帧率 · 1-4 缩放 · F 网格 · H 翻转 · I 待机/行走"


func _input(e: InputEvent) -> void:
	if not (e is InputEventKey and e.pressed and not e.echo):
		return
	match e.keycode:
		KEY_SPACE:
			_paused = not _paused
			_sprite.paused = _paused
		KEY_F:
			_show_grid = not _show_grid
			if _show_grid and _grid == null:
				_draw_grid()
			elif _grid:
				_grid.visible = _show_grid
		KEY_H:
			_flip = not _flip
			_sprite.flip_h = _flip
		KEY_I:
			_toggle_idle()
		KEY_UP:
			_set_fps(_fps + 1.0)
		KEY_DOWN:
			_set_fps(max(1.0, _fps - 1.0))
		KEY_LEFT:
			if not _paused:
				_paused = true
				_sprite.paused = true
			_sprite.frame = max(0, _sprite.frame - 1)
		KEY_RIGHT:
			if not _paused:
				_paused = true
				_sprite.paused = true
			var c := _sprite.sprite_frames.get_frame_count(_sprite.animation)
			_sprite.frame = min(c - 1, _sprite.frame + 1)
		KEY_1:
			_set_display(160.0)
		KEY_2:
			_set_display(240.0)
		KEY_3:
			_set_display(320.0)
		KEY_4:
			_set_display(get_viewport_rect().size.y * 0.8)


func _set_fps(v: float) -> void:
	_fps = v
	if _sprite.sprite_frames:
		_sprite.sprite_frames.set_animation_speed(_sprite.animation, _fps)


func _set_display(h: float) -> void:
	var fs := _sprite.sprite_frames.get_frame_texture(_sprite.animation, 0)
	if fs:
		_sprite.scale = Vector2.ONE * (h / fs.get_height())


func _toggle_idle() -> void:
	var names := _sprite.sprite_frames.get_animation_names()
	_show_idle = not _show_idle
	var target := "idle" if _show_idle else "walk"
	if target in names:
		_sprite.play(target)


func _draw_grid() -> void:
	_grid = Node2D.new()
	_grid.name = "Grid"
	add_child(_grid)
	for y in range(0, 26):
		var l := Line2D.new()
		l.add_point(Vector2(-400, y * 32))
		l.add_point(Vector2(2000, y * 32))
		l.width = 1.0
		l.default_color = Color(0, 0, 0, 0.15)
		_grid.add_child(l)
