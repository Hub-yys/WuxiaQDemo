# Q 版小人贴图工具：处理 4×4 spritesheet 的帧裁剪。
#
# ── 帧契约（v2：自动推导，不写死尺寸）─────────────────────────────
# 角色（玩家 / NPC）：**4 列 × 4 行** 的正方形格子 spritesheet
#   判定条件：宽高比接近 4:5（0.72 ~ 0.88）且宽高都能被 4 整除
#   单帧 = 整图尺寸 / 4，例如：
#       512×640（新契约）→ 单帧 128×160
#       384×480（旧资产）→ 单帧  96×120
#   两种都能吃，将来 640×800 也自动适配。
#   行序固定：0 = down  1 = left  2 = right  3 = up
#
# 敌人：**单帧整图**，不切
#       160×200（新契约）/ 96×120（旧资产）
#       BOSS 200×250（新契约）/ 128×150（旧资产）
#
# 用法：
#   const Chibi = preload("res://scripts/core/chibi_sprite.gd")
#   var spr := Chibi.make_sprite2d(path, "down", 0, 1.5)
#   var frames := Chibi.make_sprite_frames(path, 8.0)   # 四向行走动画
extends RefCounted

# 兼容旧代码的常量（含义改为"旧契约的默认值"，仅供外部引用时兜底）
const FRAME_W := 96
const FRAME_H := 120
const COLS := 4
const ROWS := 4
const SHEET_W := FRAME_W * COLS      # 384（旧）
const SHEET_H := FRAME_H * ROWS      # 480（旧）

const ROW_DOWN := 0
const ROW_LEFT := 1
const ROW_RIGHT := 2
const ROW_UP := 3

# 判定 sheet 的宽高比容差：4:5 = 0.80，允许 ±0.09
const _ASPECT_MIN := 0.71
const _ASPECT_MAX := 0.89

# ── 尺寸下限（关键）──────────────────────────────────────────────
# 敌人单图 160×200 的宽高比**同样是 4:5**，也能被 4 整除，
# 只靠"宽高比 + 整除"会把它误判成 spritesheet 切成 16 块！
# 所以必须再加尺寸下限：sheet 至少 256×320（单帧 ≥ 64×80）。
#   旧 sheet 384×480 ✔   新 sheet 512×640 ✔
#   旧敌人 96×120 ✘     新敌人 160×200 ✘     BOSS 200×250 ✘
const _MIN_SHEET_W := 256
const _MIN_SHEET_H := 320


## 方向名 -> 行号
static func row_of(direction: String) -> int:
	match direction:
		"left": return ROW_LEFT
		"right": return ROW_RIGHT
		"up": return ROW_UP
	return ROW_DOWN


## 安全加载纹理（不存在返回 null，绝不报错）
static func load_tex(path: String) -> Texture2D:
	if path == "" or path == null:
		return null
	if not ResourceLoader.exists(path):
		return null
	var r: Variant = load(path)
	if r is Texture2D:
		return r
	return null


## 判断一张图是不是 4×4 的角色 spritesheet（自动推导，兼容新旧尺寸）
static func is_sheet(t: Texture2D) -> bool:
	if t == null:
		return false
	var s := t.get_size()
	var w := int(s.x)
	var h := int(s.y)
	if w < 8 or h < 8:
		return false
	# 尺寸下限：过滤掉 160×200 / 200×250 这类单帧敌人图
	# （它们的宽高比也是 4:5，只看比例会误判）
	if w < _MIN_SHEET_W or h < _MIN_SHEET_H:
		return false
	# 宽高都要能被 4 整除（保证每帧整数像素）
	if w % COLS != 0 or h % ROWS != 0:
		return false
	# 宽高比接近 4:5
	var aspect := float(w) / float(h)
	return aspect >= _ASPECT_MIN and aspect <= _ASPECT_MAX


## 推导单帧尺寸（不是 sheet 时返回整图尺寸）
static func frame_size(t: Texture2D) -> Vector2i:
	if t == null:
		return Vector2i(FRAME_W, FRAME_H)
	var s := t.get_size()
	if not is_sheet(t):
		return Vector2i(int(s.x), int(s.y))
	return Vector2i(int(s.x) / COLS, int(s.y) / ROWS)


## 从 spritesheet 取一帧，返回 AtlasTexture（区域裁剪，不是整图！）
## frame: 0..3，direction: down/left/right/up
static func frame_texture(t: Texture2D, direction: String = "down", frame: int = 0) -> Texture2D:
	if t == null:
		return null
	# 单帧图（敌人 96×120 / 128×150 / 160×200 / 200×250）：整图直接用
	if not is_sheet(t):
		return t
	var fs := frame_size(t)
	var row := row_of(direction)
	var col: int = clampi(frame, 0, COLS - 1)
	var at := AtlasTexture.new()
	at.atlas = t
	at.region = Rect2(float(col * fs.x), float(row * fs.y),
			float(fs.x), float(fs.y))
	at.filter_clip = true
	return at


## 按路径直接取一帧
static func make_texture(path: String, direction: String = "down", frame: int = 0) -> Texture2D:
	var t := load_tex(path)
	if is_single_path(path):
		return t
	return frame_texture(t, direction, frame)


## 单帧高清立绘约定：文件名以 _hd_single.png 结尾 → 整图就是一帧。
## 必须显式约定：320×400 的高清单帧同样满足 is_sheet() 的「4:5 + 能被 4 整除 +
## 不低于 256×320」，不打招呼就会被切成 16 块。
static func is_single_path(path: String) -> bool:
	return path.ends_with("_hd_single.png")


## 按路径推导单帧尺寸（单帧高清立绘返回整图尺寸）
static func frame_size_of(path: String) -> Vector2i:
	var t := load_tex(path)
	if t == null:
		return Vector2i(FRAME_W, FRAME_H)
	if is_single_path(path):
		var s := t.get_size()
		return Vector2i(int(s.x), int(s.y))
	return frame_size(t)


## 一次性切出 4×4 全部帧，返回 [row0, row1, row2, row3]，每行是 4 个 AtlasTexture。
## 这是给 player.gd 的 _build_frames() 用的替代品 —— 它原来写死 Chibi.FRAME_W，
## 新契约 512×640 下会切错。改写只需一行：
##     func _build_frames() -> Array:
##         return Chibi.build_frames(SHEET)
static func build_frames(path: String) -> Array:
	return build_grid(load_tex(path), COLS)


## 通用：把任意 "cols 列 × 4 行" 的表切成 [row0[cols], row1[cols], row2[cols], row3[cols]]。
## cols 传 0 表示按图自动判定（见 detect_cols）。
static func build_grid(t: Texture2D, cols: int = 0) -> Array:
	var out: Array = []
	if t == null:
		return out
	if cols <= 0:
		cols = detect_cols(t)
	var s := t.get_size()
	var fw := int(s.x) / cols
	var fh := int(s.y) / ROWS
	for row in ROWS:
		var rowarr: Array = []
		for col in cols:
			var at := AtlasTexture.new()
			at.atlas = t
			at.region = Rect2(float(col * fw), float(row * fh), float(fw), float(fh))
			at.filter_clip = true
			rowarr.append(at)
		out.append(rowarr)
	return out


## 判定一张 4 行表有多少列。
##   · 宽高比 ≈ 4:5 且能被 4 整除 → 4 列（walk 表 512×640 / 旧 384×480）
##   · 单帧宽高比 ≈ 4:5 且能被 6 整除 → 6 列（run 表 768×640）
## 判定不出来时回退 4 列。
static func detect_cols(t: Texture2D) -> int:
	if t == null:
		return COLS
	var s := t.get_size()
	if is_sheet(t):
		return COLS
	for c in [6, 5, 8]:
		if int(s.x) % c != 0 or int(s.y) % ROWS != 0:
			continue
		var fw := float(s.x) / float(c)
		var fh := float(s.y) / float(ROWS)
		if fh <= 0.0:
			continue
		var asp := fw / fh
		if asp >= _ASPECT_MIN and asp <= _ASPECT_MAX and fw >= 64.0 and fh >= 80.0:
			return c
	return COLS


## 判断是不是"6 列跑动表"（walk 表旁边那张 *_run.png）
static func is_run_sheet(t: Texture2D) -> bool:
	return t != null and not is_sheet(t) and detect_cols(t) == 6


## 切跑动表：返回 [row0[6], row1[6], row2[6], row3[6]]；不是跑动表则返回空数组
static func build_run_frames(path: String) -> Array:
	var t := load_tex(path)
	if t == null or not is_run_sheet(t):
		return []
	return build_grid(t, 6)


## 造一个 Sprite2D（已正确切帧）
## 注意：offset 默认不动，调用方若按"底边中心=脚底"约定需自行设 offset.y = -h/2
static func make_sprite2d(path: String, direction: String = "down", frame: int = 0,
		scale_f: float = 1.0) -> Sprite2D:
	var s := Sprite2D.new()
	s.texture = make_texture(path, direction, frame)
	s.scale = Vector2(scale_f, scale_f)
	return s


## 造一个 TextureRect（UI 里用，已正确切帧）
static func make_texture_rect(path: String, direction: String = "down", frame: int = 0) -> TextureRect:
	var tr := TextureRect.new()
	tr.texture = make_texture(path, direction, frame)
	tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return tr


## 造 SpriteFrames（四向行走动画，每向 4 帧）
static func make_sprite_frames(path: String, fps: float = 8.0) -> SpriteFrames:
	var sf := SpriteFrames.new()
	if sf.has_animation("default"):
		sf.remove_animation("default")
	var t := load_tex(path)
	if t == null:
		return sf
	var dirs := ["down", "left", "right", "up"]
	for d in dirs:
		sf.add_animation(d)
		sf.set_animation_speed(d, fps)
		sf.set_animation_loop(d, true)
		for f in COLS:
			var ft := frame_texture(t, d, f)
			if ft != null:
				sf.add_frame(d, ft)
		if sf.get_frame_count(d) == 0:
			# 兜底：避免空动画崩
			var any := frame_texture(t, "down", 0)
			if any != null:
				sf.add_frame(d, any)
	return sf


## 造一个已切好帧的 AnimatedSprite2D（四向动画就绪，默认播 down）
## 脚底对齐：sprite.offset.y = -frame_h/2（可选，打开 foot_anchor）
static func make_animated(path: String, fps: float = 8.0,
		foot_anchor: bool = true) -> AnimatedSprite2D:
	var a := AnimatedSprite2D.new()
	a.sprite_frames = make_sprite_frames(path, fps)
	a.animation = "down"
	a.play("down")
	if foot_anchor:
		var t := load_tex(path)
		var fs := frame_size(t)
		a.offset = Vector2(0.0, -float(fs.y) * 0.5)
	return a


## 切换四向动画（供 player.gd / npc 逻辑调用）
## vx/vy 是移动输入；返回选中的方向名
static func play_dir(a: AnimatedSprite2D, dir: String, moving: bool) -> void:
	if a == null or a.sprite_frames == null:
		return
	if not a.sprite_frames.has_animation(dir):
		return
	if a.animation != dir:
		a.animation = dir
	if moving:
		if not a.is_playing():
			a.play(dir)
	elif a.is_playing():
		a.stop()
		a.frame = 0
