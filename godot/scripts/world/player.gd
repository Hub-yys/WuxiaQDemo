extends CharacterBody2D
## 玩家控制器：八向移动 + 四向行走动画 + 碰撞 + 摄像机跟随。
## 角色贴图是 4 行 × 4 列的 spritesheet，单帧尺寸由 Chibi 按真实像素自动推导
## （384×480 → 96×120 / 512×640 → 128×160 / 768×960 → 192×240 都吃）。
## ⚠️ 这里**不存在**写死的帧宽高：sheet 分辨率只是画质旋钮，屏幕尺寸由
##    LEGACY_FRAME_H + sprite.scale 恒定（见 _ready 里的 k）。
## 缺图时用纯色小方块占位，保证逻辑照常跑。

const Util = preload("res://scripts/core/util.gd")
const Chibi = preload("res://scripts/core/chibi_sprite.gd")

const SHEET := "res://assets/char/player_shenqingya_hd.png"
const SHEET_IDLE := "res://assets/char/player_shenqingya_hd_idle.png"
## HD 立绘没有跑动序列（只有行走 4×4）；留空即走「加速回退」：
## 按住 Shift 仍然跑得更快，只是动画用走路表快放。
const SHEET_RUN := ""

## 屏幕尺寸基线：单帧高 160px（128×160 时代的值）时 scale 恰好 1.0。
## 换成更高分辨率的 sheet 只提升清晰度 —— 屏幕上的角色永远显示成这么高，
## 由 _ready() 里 k = LEGACY_FRAME_H / frame_h 抵消。
##   128×160 → k = 1.000
##   192×240 → k = 0.667
##   256×320 → k = 0.500（HD 立绘）
const LEGACY_FRAME_H := 160.0
## 脚底落在节点下方多少像素。必须与脚下的阴影（36）和碰撞体（34）对齐，
## 否则影子会孤零零悬在角色脚下。
const FOOT_Y := 34.0
# spritesheet 行顺序（若 art 改了顺序，只改这里）
const ROW_DOWN := 0
const ROW_LEFT := 1
const ROW_RIGHT := 2
const ROW_UP := 3

const SPEED := 200.0
const RUN_MULT := 1.55
# 8fps：4 帧一步 = 0.5s 一个完整步态（两步），比 10fps 的"碎步"更像走而不是滑。
const ANIM_FPS := 8.0
const RUN_FPS := 14.0
# 没有跑动表时，Shift 走路动画的快放倍数
const RUN_ANIM_BOOST := 1.6

var facing := "down"
var can_move := true
var _facing_dir := ROW_DOWN
var _anim_t := 0.0
var _moving := false
var _has_run := false
var _running := false

# 调试用：记录最近一次被冻住的原因与堆栈，便于在画面上直接看到
var debug_frozen_by := ""
var debug_move_vec := Vector2.ZERO
var debug_velocity := Vector2.ZERO

var sprite: AnimatedSprite2D
var _fallback_rect: ColorRect
var camera: Camera2D

## 生成时（场景 _ready 里）会调用，注入四个方向的帧
func setup_frames(frames: Array) -> void:
	if sprite == null:
		return
	var sf := SpriteFrames.new()
	if sf.has_animation("default"):
		sf.remove_animation("default")

	# 走路：4 向各一组，动画名 = "walk_down"/"walk_left"/...
	_add_dir_anims(sf, frames, "walk", ANIM_FPS)

	# 待机：单独一张站姿表（每行同一张站姿），站住时不再定格在迈步帧上
	var idle_frames := Chibi.build_frames(SHEET_IDLE)
	if not idle_frames.is_empty():
		_add_dir_anims(sf, idle_frames, "idle", 1.0)

	# 跑动：如果 art 出了 *_run.png（6 列跑动表），加一组 "run_*" 动画
	var run_frames := Chibi.build_run_frames(SHEET_RUN)
	if not run_frames.is_empty():
		_add_dir_anims(sf, run_frames, "run", RUN_FPS)
		_has_run = true
	else:
		_has_run = false

	sprite.sprite_frames = sf
	var first := "idle_down"
	if not sf.has_animation(first):
		first = "walk_down"
	if sf.has_animation(first) and sf.get_frame_count(first) > 0:
		sprite.play(first)
		sprite.visible = true
		if _fallback_rect != null:
			_fallback_rect.visible = false


func _add_dir_anims(sf: SpriteFrames, frames: Array, prefix: String, fps: float) -> void:
	var dirs := {"down": ROW_DOWN, "left": ROW_LEFT, "right": ROW_RIGHT, "up": ROW_UP}
	for dname in dirs.keys():
		var row: int = dirs[dname]
		var aname := "%s_%s" % [prefix, dname]
		sf.add_animation(aname)
		sf.set_animation_speed(aname, fps)
		sf.set_animation_loop(aname, true)
		if row < frames.size():
			var rowarr: Array = frames[row]
			for t in rowarr:
				if t != null:
					sf.add_frame(aname, t)
		if sf.get_frame_count(aname) == 0 and not frames.is_empty():
			var first_row: Array = frames[0]
			if not first_row.is_empty() and first_row[0] != null:
				sf.add_frame(aname, first_row[0])


func _ready() -> void:
	collision_layer = 1
	collision_mask = 1
	# 初始 z 由 _process 里的 y-sort 持续更新（见 _update_ysort）
	z_index = 0

	# 碰撞体：脚下的一个小圆（贴图 96×120，脚在偏底部）
	var shape := CollisionShape2D.new()
	var circle := CircleShape2D.new()
	circle.radius = 16.0
	shape.shape = circle
	shape.position = Vector2(0, 34)
	add_child(shape)

	# 缺图占位
	_fallback_rect = ColorRect.new()
	_fallback_rect.color = Color(0.24, 0.36, 0.55, 1.0)
	_fallback_rect.size = Vector2(44, 66)
	_fallback_rect.position = Vector2(-22, -46)
	_fallback_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_fallback_rect)

	sprite = AnimatedSprite2D.new()
	sprite.name = "Sprite"
	sprite.centered = true
	sprite.offset = Vector2(0, -26)   # 让脚底大致对齐节点原点
	sprite.visible = false
	add_child(sprite)

	# 摄像机
	# zoom < 1 = 视野更广。Q 版小人 96×120 在 1280×720 下 1:1 时画面太"近"，
	# 0.8 能看到 1600×900 的世界区域，村子布局才立得起来。
	camera = Camera2D.new()
	camera.name = "Camera"
	camera.position_smoothing_enabled = true
	camera.position_smoothing_speed = 7.0
	camera.zoom = Vector2(0.8, 0.8)
	# 相机边界在场景装配时由 world_base 按地图实际像素尺寸写入（见 set_camera_limits）。
	# 不设边界时，玩家走到地图边缘会看到大片黑色（世界之外）。
	# 注意 zoom 影响视口（zoom>1 视野小、zoom<1 视野大），必须在 setup 后立刻
	# 把视口尺寸缓存下来，set_camera_limits 才能算对「半个视口」。
	get_viewport().size_changed.connect(_on_viewport_resized)
	add_child(camera)
	camera.make_current()

	# 尝试注入帧（art 生成后用 .import 转好即可生效；存在但未 import 时 load 会失败 → 保持占位）
	# 用 Chibi 工具统一走 AtlasTexture 切片，避免整张 16 帧挤在一起
	var frames := _build_frames()
	if not frames.is_empty():
		setup_frames(frames)
		# ── 屏幕尺寸锁死（sheet 分辨率→纯画质旋钮）────────────────────────
		# 帧变大多少，scale 就缩回去多少。offset 是**帧内像素坐标**、会跟着
		# scale 一起缩放，所以脚底锚在这个变换下依然成立：
		#   屏幕上的脚底 y = scale * (offset.y + frame_h/2 - 下缘留白)
		var fs := Chibi.frame_size(Chibi.load_tex(SHEET))
		var k := LEGACY_FRAME_H / float(fs.y)
		sprite.scale = Vector2(k, k)
		# 下缘留白 2px：hd_character.py 的 place() 把脚底锁在 BASE_Y = cell_h - 2
		sprite.offset = Vector2(0, FOOT_Y / k - float(fs.y) * 0.5 + 2.0)

	# 脚下一圈淡淡的投影，Q 版更立体
	var shadow := _make_shadow()
	add_child(shadow)


func _make_shadow() -> Node2D:
	var s := Node2D.new()
	s.name = "Shadow"
	s.z_index = -1
	var poly := Polygon2D.new()
	var pts := PackedVector2Array()
	for i in 20:
		var a := TAU * float(i) / 20.0
		pts.append(Vector2(cos(a) * 20.0, 36.0 + sin(a) * 8.0))
	poly.polygon = pts
	poly.color = Color(0, 0, 0, 0.28)
	s.add_child(poly)
	return s


func set_facing_to(dir: Vector2) -> void:
	if dir.length_squared() < 0.001:
		return
	if absf(dir.x) > absf(dir.y):
		facing = "right" if dir.x > 0.0 else "left"
	else:
		facing = "down" if dir.y > 0.0 else "up"
	_facing_dir = {"down": ROW_DOWN, "left": ROW_LEFT, "right": ROW_RIGHT, "up": ROW_UP}[facing]


func _physics_process(delta: float) -> void:
	# 调试信息：即使不能动也记录输入，方便在屏幕上看出是「输入没到」还是「被冻住」
	debug_move_vec = Util.move_vector()

	if not can_move:
		velocity = Vector2.ZERO
		debug_velocity = velocity
		_set_idle()
		_update_ysort()
		return

	var dir := debug_move_vec
	if dir.length_squared() < 0.001:
		velocity = Vector2.ZERO
		debug_velocity = velocity
		_set_idle()
		move_and_slide()
		_update_ysort()
		return

	var spd := SPEED
	# Shift 一定加速；有没有跑动动画只影响「播哪套帧」，不影响速度
	_running = Input.is_key_pressed(KEY_SHIFT)
	if _running:
		spd *= RUN_MULT
	velocity = dir * spd
	debug_velocity = velocity
	set_facing_to(dir)
	_play_walk()
	move_and_slide()
	_update_ysort()


## 与 world_ground.ysort_z() 保持完全一致，保证能看到"走到房子/井/树后面被挡住"。
## 基准必须是**脚底**（position.y + FOOT_Y），不是节点原点：房子/树/道具的排序线
## 都是贴图底边（落地的那条线），玩家用原点的话会提前 34px 被判成"在后面"，
## 于是站在房子正面贴住碰撞体时，整栋房子会盖住玩家上半身。
func _update_ysort() -> void:
	var z := int(clampf((position.y + FOOT_Y) / 8.0, -50.0, 400.0))
	z_as_relative = false
	if z != z_index:
		z_index = z


func _build_frames() -> Array:
	# 返回 [row0_frames, row1_frames, row2_frames, row3_frames]
	# 单帧尺寸由 chibi_sprite.gd 按图的真实像素自动推导（512×640 → 128×160，
	# 旧资产 384×480 → 96×120），这里绝不能再写死帧宽高。
	return Chibi.build_frames(SHEET)


func _anim_name(for_facing: String) -> String:
	if _running and _has_run:
		return "run_" + for_facing
	return "walk_" + for_facing


func _play_walk() -> void:
	if sprite == null or sprite.sprite_frames == null:
		return
	var an := _anim_name(facing)
	if not sprite.sprite_frames.has_animation(an):
		return
	# 关键：不能只在「动画名变化」时 play()。
	# _set_idle() 里调过 sprite.stop()，此时 sprite.animation 仍是旧名字，
	# 若这里判断名字没变就跳过，动画将永远不再启动 -> 人物滑行但不动腿。
	if sprite.animation != an:
		sprite.play(an)
	elif not sprite.is_playing():
		sprite.play(an)
	# 没有跑动表时，Shift 靠快放走路动画来表现「跑」
	sprite.speed_scale = RUN_ANIM_BOOST if (_running and not _has_run) else 1.0
	_moving = true


func _set_idle() -> void:
	if sprite == null or sprite.sprite_frames == null:
		return
	var an := "idle_" + facing
	if not sprite.sprite_frames.has_animation(an):
		an = "walk_" + facing        # 没有站姿表时退回行走表第 0 帧
	if not sprite.sprite_frames.has_animation(an):
		return
	if sprite.animation != an:
		sprite.play(an)
	sprite.stop()          # 站住时定格在第一帧
	sprite.frame = 0
	sprite.speed_scale = 1.0
	_moving = false


## 交互时的朝向（用于 NPC 面向玩家等）
func get_facing_vector() -> Vector2:
	match facing:
		"left": return Vector2.LEFT
		"right": return Vector2.RIGHT
		"up": return Vector2.UP
	return Vector2.DOWN


func freeze(v: bool) -> void:
	if v == can_move == false and not v:
		return
	can_move = not v
	velocity = Vector2.ZERO
	if v:
		# 记录是谁把玩家冻住的（调试叠加层会显示）
		debug_frozen_by = str(get_stack())
		_set_idle()
	else:
		debug_frozen_by = ""


## 由场景按地图像素尺寸调用，把相机限制在地图内，避免走到边缘看到黑边。
##
## ⚠️ 两个必须按顺序做的修正：
## 1) Camera2D.zoom 是「放大倍数」：zoom=0.8 是把世界缩小显示，屏幕上能看到的世界
##    宽度 = viewport_width / zoom（**除**，不是乘）。早期写成 viewport * zoom，
##    zoom=0.8 时算成 512 而非 800，判断「地图是否比视野窄」时全错 → 左右黑边。
## 2) 小地图（如破庙 20×15 格 = 1280×960）比视口（zoom 0.8 时可见 1600×900）还窄，
##    无论怎么限制 limit 都必然露黑。此时必须**收紧 zoom**（放大），
##    让可见世界尺寸 ≤ 地图尺寸。公式：zoom ≥ viewport / map。
func set_camera_limits(map_px: Vector2) -> void:
	if camera == null:
		return
	var vp := get_viewport_rect().size
	if vp.x <= 0.0 or vp.y <= 0.0 or map_px.x <= 0.0 or map_px.y <= 0.0:
		return

	# ---- 1) 收紧 zoom，保证世界铺满视口（黑边的根因修复）----
	var min_zoom := maxf(vp.x / map_px.x, vp.y / map_px.y)
	var z := maxf(camera.zoom.x, min_zoom)
	camera.zoom = Vector2(z, z)

	# ---- 2) 用最终 zoom 算可见半宽/半高，再写 limit ----
	var half := vp / camera.zoom * 0.5

	if map_px.x <= half.x * 2.0:
		# 世界比视口还窄（理论上被上面的 zoom 收紧挡住了，兜底用）
		var cx := map_px.x * 0.5
		camera.limit_left = int(cx - half.x)
		camera.limit_right = int(cx + half.x)
	else:
		camera.limit_left = 0
		camera.limit_right = int(map_px.x)

	if map_px.y <= half.y * 2.0:
		var cy := map_px.y * 0.5
		camera.limit_top = int(cy - half.y)
		camera.limit_bottom = int(cy + half.y)
	else:
		camera.limit_top = 0
		camera.limit_bottom = int(map_px.y)

	camera.limit_smoothed = true
	# 立即把相机对齐到合法区间，避免第一帧从非法位置缓动过来又露一次黑
	camera.reset_smoothing()


func _on_viewport_resized() -> void:
	# 窗口尺寸变化时重新算边界（limits 依赖视口）
	var g := get_node_or_null("/root/Game")
	if g == null:
		return
	var world := get_parent()
	if world != null and world.has_method("get_map_pixel_size"):
		set_camera_limits(world.get_map_pixel_size())
