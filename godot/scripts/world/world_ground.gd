extends Node2D
## 地面层：程序化拼贴草地/土路/水面 + 手摆装饰件。
## 不用 TileMapLayer（项目里没有 TileSet 素材），全部 Sprite2D + _draw 兜底。
## 任何 PNG 缺失都会退回 _draw 画的纯色色块，保证地图永远"有东西"。
const Util = preload("res://scripts/core/util.gd")

const TILE := 64.0

## 全局 y-sort 公式：所有会互相遮挡的实体（装饰件 / 玩家 / NPC / 交互物）
## 都必须用这一个函数算 z_index，否则会出现"玩家被水井盖住"这类问题。
## 返回范围限定在 -50..400，正值越大越靠前（越靠屏幕下方）。
static func ysort_z(pixel_y: float) -> int:
	return int(clampf(pixel_y / 8.0, -50.0, 400.0))

var map_w := 40              # 横向格数
var map_h := 30              # 纵向格数
var tile_kind := "grass"     # grass / dirt（主体的基调）
var seed_val := 0

# 由场景脚本填充：{Vector2i -> String} 指定特殊地面（water / dirt / stone / grass_dark）
var overrides: Dictionary = {}
# 装饰件：Array of {id, pos(px), scale, solid(bool), size(Vector2)}
var props: Array = []
# 隐形碰撞块（没有贴图）：地图边界、水塘、牌坊立柱这类「看不见但不能走」的地方
var blockers: Array[Rect2] = []

var _prop_nodes: Array = []


func configure(w: int, h: int, kind: String, p_seed: int = 0) -> void:
	map_w = w
	map_h = h
	tile_kind = kind
	seed_val = p_seed


func get_pixel_size() -> Vector2:
	return Vector2(map_w * TILE, map_h * TILE)


func _ready() -> void:
	z_index = -100
	_build_tiles()
	_build_props()


# ---------------------------------------------------------------------
#  地面
# ---------------------------------------------------------------------
func _build_tiles() -> void:
	# 注意：不要先铺一个 ColorRect 当底色。
	# ColorRect 是 Control 节点，配 show_behind_parent 会以"父节点 z"渲染，
	# 反而盖住后面 z_index 更低的 Sprite2D（之前草地变纯色的根因）。
	# 兜底路径里的 Image 已经 fill() 满底色，不需要额外的底。

	# 地面贴图查找顺序：
	#   1) res://assets/deco/floor_<kind>.png   （新版：青石板/草地专用，密度更高）
	#   2) res://assets/tiles/<kind>.png        （旧版 tile）
	var t := Util.tex("res://assets/deco/floor_%s.png" % tile_kind)
	if t == null:
		t = Util.tex("res://assets/tiles/%s.png" % tile_kind)
	if t == null:
		# 没有任何地面素材：程序化生成一张噪点草地纹理
		_draw_fallback_ground()
		return

	# art 的 tile 是 128×64 的菱形，游戏里按 64×32 显示。
	# 但为了地图逻辑简单，我们把它当 64×64 的正方格用（取菱形图缩放铺满），
	# 视觉上依然是漂亮的草地/土路/石板纹理。
	#
	# 关键认知：art 的 tile 带一圈**深色描边**。
	# 无论怎么平铺（方铺 / 菱形交错 / 裁中心），都会因为描边而出现网格纹。
	# 这个项目的地图是"方格逻辑坐标"，用菱形 tile 铺方格本来就不匹配。
	#
	# 所以最终方案：
	#   放弃 tile 的几何形状，只用它来提取**颜色与噪点统计**，
	#   生成一张无缝的、同色调的程序化地面纹理（草地/土路/石板/水各一个色系）。
	#   这样既用上了 art 的配色，又完全没有网格痕迹。
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_val if seed_val != 0 else 12345

	# 把所有 tile 合成到一张大图里，一次绘制 —— 1200 个 Sprite2D 虽然也能跑，
	# 但合成后只需 1 个 Sprite2D，对 GL Compatibility 更友好。
	var cw := int(TILE)
	var ch := int(TILE)
	var iw := map_w * cw
	var ih := map_h * ch
	var canvas := Image.create(iw, ih, false, Image.FORMAT_RGBA8)

	# 每种地面从对应 tile 图提取"平均色 + 明暗范围"
	var kinds_used := {tile_kind: true}
	for cell_key in overrides.keys():
		kinds_used[String(overrides[cell_key])] = true

	var palette := {}     # kind -> {base:Color, dark:Color, light:Color}
	for kind in kinds_used.keys():
		var tx2 := Util.tex("res://assets/deco/floor_%s.png" % String(kind))
		if tx2 == null:
			tx2 = Util.tex("res://assets/tiles/%s.png" % String(kind))
		if tx2 == null:
			tx2 = t
		palette[kind] = _extract_palette(tx2.get_image(), String(kind))

	# 铺底：整张图用主地面的 base 色
	var main_pal: Dictionary = {}
	if palette.has(tile_kind):
		main_pal = palette[tile_kind]
	else:
		for pk in palette.keys():
			main_pal = palette[pk]
			break
	if main_pal.is_empty():
		main_pal = {"base": Color("4a5f38"), "dark": Color("33452a"), "light": Color("5a7040")}
	var main_base: Color = main_pal["base"]
	canvas.fill(main_base)

	# 按 overrides 铺地面。
	#
	# ⚠️ 两个曾经踩过的坑：
	#   1) 每格 fill_rect 纯色 → 地面变成一格一格的色块。必须贴真实纹理。
	#   2) 把 128×128 的 tile 缩到 64×64 再逐格贴 → 细节被压掉 + 每格完全一样，
	#      远看像灰色地毯，近看有明显方格重复（village 截图就是这个毛病）。
	#
	# 现在的做法：**按 tile 原尺寸（128）平铺整张地面图，每块随机水平/垂直翻转
	# + 轻微明暗抖动**。因为 tile 本身是无缝的，镜像翻转仍保持接缝连续，
	# 但打散了重复感；同时保住原始细节，不再是压缩过的糊图。
	# 各 kind 各生成一张全图大小的铺贴图（全局对齐），再按格子 blit 对应的切片，
	# 这样 override 区域的接缝也和主地面严丝合缝。
	var tiled := {}   # kind -> Image (整张地图大小，已平铺)
	for kind in kinds_used.keys():
		var txi := Util.tex("res://assets/deco/floor_%s.png" % String(kind))
		if txi == null:
			txi = Util.tex("res://assets/tiles/%s.png" % String(kind))
		if txi == null:
			continue
		var im: Image = txi.get_image()
		if im == null:
			continue
		tiled[kind] = _tile_full(im, iw, ih, rng)

	# 主地面整张铺
	var main_key := tile_kind
	if tiled.has(main_key):
		canvas.blit_rect(tiled[main_key], Rect2i(0, 0, iw, ih), Vector2i.ZERO)

	# ── 把 override 区域铺到主地面上（带羽化毛边）───────────────────
	#
	# ⚠️ 逐格硬贴会得到四四方方的贴片 —— village / shrine 截图里石板区
	# 都是一块硬边矩形浮在草地上，像贴纸。
	#
	# 做法：把每格再拆成 SUB×SUB 个子块（64/8 = 8px），在子块级别做
	# **噪声侵蚀**：
	#   · 被 8 个同类邻居包围的内部子块 → 一定保留（区域不会被打穿）
	#   · 边缘子块 → 邻居越少越容易被啃掉，形成自然毛边
	# tile 本身是无缝的，子块仍从「已全局对齐的整图」上切，
	# 所以 override 之间、override 与主地面之间的接缝都不会错位。
	#
	# SUB 从 4 提到 8：子块 16px → 8px。16px 的台阶在 1280×720 下依然是
	# 肉眼可见的「楼梯边」，8px 才接近手绘不规则边缘的粒度。
	const SUB := 8
	var sub_w := cw / SUB
	var sub_h := ch / SUB
	var grid := {}   # Vector2i(子块坐标) -> kind
	for y in map_h:
		for x in map_w:
			var k := String(overrides.get(Vector2i(x, y), tile_kind))
			if k == main_key:
				continue
			for sy in SUB:
				for sx in SUB:
					grid[Vector2i(x * SUB + sx, y * SUB + sy)] = k

	# 噪声侵蚀（只啃边缘，内部不动）
	var hsh := RandomNumberGenerator.new()
	hsh.seed = rng.randi()
	var drop: Array = []
	var interior := {}   # 子块 -> kind：8 邻居全是同类，覆盖率恒为 1
	for cell in grid.keys():
		var kk: String = grid[cell]
		var same := 0
		for dy in [-1, 0, 1]:
			for dx in [-1, 0, 1]:
				if dx == 0 and dy == 0:
					continue
				if String(grid.get(cell + Vector2i(dx, dy), main_key)) == kk:
					same += 1
		if same >= 8:
			interior[cell] = kk
			continue          # 完全被同类包围 → 保留（保住区域主体）
		# 邻居越少越容易被啃掉；keep_p 在 0.28..1.0 之间
		if hsh.randf() > 0.28 + 0.09 * float(same):
			drop.append(cell)
	for cell in drop:
		grid.erase(cell)

	# ── 合成 override 区域（不规则手绘状边缘）─────────────────────────
	#
	# ⚠️ 这里踩过的坑，全部记录在案，别再回头：
	#   1) 逐格 fill_rect 纯色 → 一格一格色块。
	#   2) 把 128x128 tile 缩到 64x64 再逐格贴 → 细节被压掉 + 每格一模一样。
	#   3) 把每格拆成 SUBxSUB 子块、在子块级做噪声侵蚀 → 留下来的子块边界
	#      仍是**正交方格**，8px 台阶肉眼可见（village 土路像贴了条胶带）。
	#   4) 用 `tiled.size() <= 4` 限制种类数 → village 有 7 种地面（grass 主 +
	#      dirt/stone/grass_dark/water_0..2），条件不成立，静默退回子块 blit，
	#      前面所有平滑努力全部白费。
	#
	# 现在这个做法：
	#   a. 子块 grid + 噪声侵蚀（上面已经算完）决定「哪些子块属于哪种地面」
	#   b. 每种地面一张二值掩膜，裁到包围盒后**双线性放大**到像素级
	#      → 得到连续的「覆盖率场」，0.5 等值线不再贴着 8px 子块网格
	#   c. 覆盖率场叠加**低频噪声**把等值线推歪 → 边界成为不规则曲线
	#   d. 逐像素取覆盖率最大的那种地面的纹理
	# 关键：整个合成只遍历 override 区域的包围盒，不遍历整张地图。
	var masks := {}
	for ks2 in tiled.keys():
		var kname := String(ks2)
		if kname == main_key:
			continue
		masks[kname] = Image.create(map_w * SUB, map_h * SUB, false, Image.FORMAT_L8)
		masks[kname].fill(Color(0, 0, 0))
	var minx := 1 << 24
	var miny := 1 << 24
	var maxx := -1
	var maxy := -1
	for cell in grid.keys():
		var kname2: String = grid[cell]
		if not masks.has(kname2):
			continue
		masks[kname2].set_pixel(cell.x, cell.y, Color(1, 1, 1))
		minx = mini(minx, cell.x)
		miny = mini(miny, cell.y)
		maxx = maxi(maxx, cell.x)
		maxy = maxi(maxy, cell.y)
	if maxx >= 0:
		# 包围盒（子块坐标），外扩 2 子块，保证轮廓完整不被裁
		minx = maxi(0, minx - 2)
		miny = maxi(0, miny - 2)
		maxx = mini(map_w * SUB - 1, maxx + 2)
		maxy = mini(map_h * SUB - 1, maxy + 2)
		var blocks_w := maxx - minx + 1
		var blocks_h := maxy - miny + 1
		var bw := blocks_w * sub_w
		var bh := blocks_h * sub_h
		var px0 := minx * sub_w
		var py0 := miny * sub_h

		# 掩膜裁到包围盒 → 双线性放大到像素级 → 连续覆盖率场
		var covs: Array = []
		var tds: Array = []
		var kind_index := {}     # kind -> covs / tds 的下标
		for kname3 in masks.keys():
			if not tiled.has(kname3):
				continue
			var mm: Image = masks[kname3]
			var sub_img := mm.get_region(Rect2i(minx, miny, blocks_w, blocks_h))
			sub_img.resize(bw, bh, Image.INTERPOLATE_BILINEAR)
			kind_index[String(kname3)] = covs.size()
			covs.append(sub_img.get_data())
			tds.append(tiled[kname3].get_data())
		if covs.size() > 0:
			# 内块的覆盖率恒为 1，直接整段 blit；只有边缘子块才逐像素判
			# 「谁的覆盖率最大」。原来整张包围盒逐像素跑，village 要 2.2 秒。
			var row := miny
			while row <= maxy:
				var run_start := -1
				var run_kind := ""
				for cx in range(minx, maxx + 2):
					var c := Vector2i(cx, row)
					var is_inner := cx <= maxx and interior.has(c)
					var k := String(interior[c]) if is_inner else ""
					# 只有「run 已开着且种类没变」才接着延伸；种类相同但 run 已收口
					# （上一段刚 flush 掉）必须重新开 run，否则整段会被 continue 吞掉
					if run_start >= 0 and k == run_kind:
						continue
					if run_start >= 0:
						canvas.blit_rect(tiled[run_kind], Rect2i(
								run_start * sub_w, row * sub_h,
								(cx - run_start) * sub_w, sub_h),
								Vector2i(run_start * sub_w, row * sub_h))
						run_start = -1
					if is_inner:
						run_start = cx
						run_kind = k
				row += 1

			# 边缘子块 = 任何一个非内块子块的 3×3 邻域（覆盖率会从邻块渗过来）
			var edge_cells := {}
			for cell in grid.keys():
				if interior.has(cell):
					continue
				for dy in [-1, 0, 1]:
					for dx in [-1, 0, 1]:
						var c2: Vector2i = cell + Vector2i(dx, dy)
						if c2.x < minx or c2.x > maxx or c2.y < miny or c2.y > maxy:
							continue
						if not interior.has(c2):
							edge_cells[c2] = true

			var wob := _wobble_field(bw, bh, rng).get_data()
			var cdata := canvas.get_data()
			# 噪声幅度：覆盖率 0..1，ramp 宽度约 1 子块(8px)，
			# 0.55 约等于把边界横向推歪 ±4px，足够破掉直线感又不会啃掉细长地块
			var amp := 0.55
			for cell in edge_cells.keys():
				# 只有在这个子块 3×3 邻域里出现过的地面才可能在这里赢
				var act: Array = []
				for dy in [-1, 0, 1]:
					for dx in [-1, 0, 1]:
						var kn := String(grid.get(cell + Vector2i(dx, dy), ""))
						if kind_index.has(kn) and not act.has(kind_index[kn]):
							act.append(kind_index[kn])
				if act.is_empty():
					continue
				var bx: int = (cell.x - minx) * sub_w
				var by: int = (cell.y - miny) * sub_h
				for yy in range(by, by + sub_h):
					var row_base := (py0 + yy) * iw + px0
					var wrow := yy * bw
					for xx in range(bx, bx + sub_w):
						var di := wrow + xx
						var nz := (float(wob[di]) / 255.0 - 0.5) * amp
						var best := -1.0
						var bi := -1
						for ki in act:
							var cv := float(covs[ki][di]) / 255.0 + nz
							if cv > best:
								best = cv
								bi = ki
						if bi < 0 or best < 0.5:
							continue
						var si := (row_base + xx) * 4
						var td: PackedByteArray = tds[bi]
						cdata[si] = td[si]
						cdata[si + 1] = td[si + 1]
						cdata[si + 2] = td[si + 2]
						cdata[si + 3] = td[si + 3]
			canvas.set_data(iw, ih, false, Image.FORMAT_RGBA8, cdata)

	# 再撒大量细碎噪点/草簇，让整张图"活"起来（这是好看的关键）
	_scatter_ground_texture(canvas, palette, rng, iw, ih)

	var tex := ImageTexture.create_from_image(canvas)
	var spr := Sprite2D.new()
	spr.texture = tex
	spr.centered = false
	spr.position = Vector2.ZERO
	spr.z_index = -100
	# 整图低频明暗起伏：4×4 的随机值交给 shader 双线性采样后相乘。
	# 梯度平滑、没有块边界，看起来像自然光照不均；CPU 逐像素做同一件事
	# 要 0.5 秒/种地面。
	var low := Image.create(4, 4, false, Image.FORMAT_RGBA8)
	for gy in 4:
		for gx in 4:
			var k := 1.0 + rng.randf_range(-0.07, 0.07)
			low.set_pixel(gx, gy, Color(k, k, k, 1.0))
	var shader := Shader.new()
	shader.code = """
shader_type canvas_item;
uniform sampler2D shade : filter_linear, repeat_disable;
void fragment() {
	vec4 c = texture(TEXTURE, UV);
	COLOR = vec4(c.rgb * texture(shade, UV).r, c.a);
}
"""
	var mat := ShaderMaterial.new()
	mat.shader = shader
	mat.set_shader_parameter("shade", ImageTexture.create_from_image(low))
	spr.material = mat
	add_child(spr)


## 生成一张 (w,h) 的平滑灰度噪声场（L8），值域 0..255，用于把地面边缘的
## 阈值判据「推歪」，让边等值线脱离源子块网格。
##
## 两张不同尺度的随机图叠加：粗尺度（约 1/96）负责大起伏，细尺度（约 1/24）
## 负责小抖动。都用 BILINEAR 放大，所以结果处处连续、没有块边界。
func _wobble_field(w: int, h: int, rng: RandomNumberGenerator) -> Image:
	var cw := maxi(2, w / 8)
	var ch := maxi(2, h / 8)
	var layers := [[96, 0.62], [24, 0.38]]
	var acc := PackedFloat32Array()
	acc.resize(cw * ch)
	acc.fill(0.0)
	for li in layers.size():
		var cell: int = layers[li][0]
		var amp: float = layers[li][1]
		var gw := maxi(4, w / cell)
		var gh := maxi(4, h / cell)
		var small := Image.create(gw, gh, false, Image.FORMAT_L8)
		for y in gh:
			for x in gw:
				small.set_pixel(x, y, Color(rng.randf(), 0, 0))
		small.resize(cw, ch, Image.INTERPOLATE_BILINEAR)
		var sd := small.get_data()
		for i in cw * ch:
			acc[i] += (float(sd[i]) / 255.0 - 0.5) * amp
	var out := Image.create(cw, ch, false, Image.FORMAT_L8)
	for i in cw * ch:
		var v := clampf(0.5 + acc[i], 0.0, 1.0)
		out.set_pixel(i % cw, i / cw, Color(v, v, v))
	out.resize(w, h, Image.INTERPOLATE_BILINEAR)
	return out


## 把一张无缝 tile 平铺成 (w,h) 的整图，每块随机翻转。
##
## ⚠️ 两个迭代中踩过的坑：
##   1) 只贴同一张 tile → 肉眼一眼看出复制（104 次重复）。
##   2) **逐块**加减明暗（±6%）→ 每块变成不同亮度的正方形，出现整齐的
##      128px 网格接缝，比重复更难看（shrine 截图里石板区就是这样）。
##
## 现在的做法：
##   - 平铺时只做 4 种翻转组合，**不改亮度** → 无缝 tile 镜像后接缝依然连续。
##   - 整图低频明暗起伏交给 shader（见 _build_tiles 末尾）：原来这里是
##     逐像素 CPU 乘法，village 7 种地面 × 490 万像素要跑 3.8 秒。
func _tile_full(src: Image, w: int, h: int, rng: RandomNumberGenerator) -> Image:
	var out := Image.create(w, h, false, Image.FORMAT_RGBA8)
	out.fill(Color.BLACK)
	var tw := src.get_width()
	var th := src.get_height()
	if tw <= 0 or th <= 0:
		return out

	# 预生成 4 种翻转变体（正常 / 水平 / 垂直 / 双翻）
	var variants: Array[Image] = []
	variants.append(src)
	for mode in [1, 2, 3]:
		var v := src.duplicate()
		if mode & 1:
			v.flip_x()
		if mode & 2:
			v.flip_y()
		variants.append(v)

	var ny := int(ceil(float(h) / float(th)))
	var nx := int(ceil(float(w) / float(tw)))
	for ty in ny:
		for tx in nx:
			var blk: Image = variants[rng.randi_range(0, variants.size() - 1)]
			var dst := Vector2i(tx * tw, ty * th)
			var copy_w := mini(tw, w - dst.x)
			var copy_h := mini(th, h - dst.y)
			if copy_w <= 0 or copy_h <= 0:
				continue
			out.blit_rect(blk, Rect2i(0, 0, copy_w, copy_h), dst)
	return out


## 从 tile 图统计出 base / dark / light 三档颜色
## 注意跳过深色描边像素（在菱形边缘），只取主体填充色
func _extract_palette(img: Image, kind: String) -> Dictionary:
	if img == null:
		return {"base": Color("4a5f38"), "dark": Color("33452a"), "light": Color("5a7040")}
	var rs := 0.0
	var gs := 0.0
	var bs := 0.0
	var n := 0.0
	var min_l := 9.0
	var max_l := -9.0
	# 1024² 的写实地面逐像素取样要 26 万次；取 1/128 的采样点足够算平均色
	var step := maxi(2, maxi(img.get_width(), img.get_height()) / 128)
	var y := 0
	while y < img.get_height():
		var x := 0
		while x < img.get_width():
			var c := img.get_pixel(x, y)
			# 只要不透明、且不是极深（描边）的像素
			if c.a > 0.9 and c.get_luminance() > 0.06:
				rs += c.r
				gs += c.g
				bs += c.b
				n += 1.0
				min_l = minf(min_l, c.get_luminance())
				max_l = maxf(max_l, c.get_luminance())
			x += step
		y += step
	if n <= 0.0:
		return {"base": Color("4a5f38"), "dark": Color("33452a"), "light": Color("5a7040")}
	var base := Color(rs / n, gs / n, bs / n)
	# 被低亮度像素拉低了，稍微提亮一点更接近视觉印象
	base = base.lerp(Color(1, 1, 1), 0.06)
	var dark := base.lerp(Color(0, 0, 0), 0.18)
	var light := base.lerp(Color(1, 1, 1), 0.14)
	return {"base": base, "dark": dark, "light": light}


## 大面积撒细碎纹理（草簇 / 石粒 / 水波）
func _scatter_ground_texture(img: Image, palette: Dictionary, rng: RandomNumberGenerator,
		iw: int, ih: int) -> void:
	var n := int(float(iw * ih) / 90.0)
	for i in n:
		var px := rng.randi_range(0, iw - 3)
		var py := rng.randi_range(0, ih - 4)
		# 找这个位置属于哪种地面
		var cell := Vector2i(px / int(TILE), py / int(TILE))
		var kind := String(overrides.get(cell, tile_kind))
		var pal: Dictionary = palette.get(kind, {})
		if pal.is_empty():
			continue
		var dark: Color = pal.get("dark", Color(0.2, 0.25, 0.15))
		var light: Color = pal.get("light", Color(0.4, 0.5, 0.3))
		var is_water := kind.begins_with("water")
		if is_water:
			# 水面：横向短波纹
			var wcol := light if rng.randf() < 0.5 else dark
			img.fill_rect(Rect2i(px, py, rng.randi_range(3, 7), 1),
					Color(wcol.r, wcol.g, wcol.b, 0.55))
		elif rng.randf() < 0.62:
			# 草簇：竖着 1×2 的小笔触
			img.fill_rect(Rect2i(px, py, 1, 2), Color(dark.r, dark.g, dark.b, 0.55))
		else:
			img.fill_rect(Rect2i(px, py, 1, 1), Color(light.r, light.g, light.b, 0.5))


## 取一张图里所有"不透明像素"的平均色。
## 用途：菱形 tile 的角是透明的，拿它当底纹时要先用这个颜色铺底，
## 否则透明角会把底色顶成黑缝。
func _opaque_average_color(img: Image) -> Color:
	if img == null:
		return Color(0.28, 0.36, 0.24)
	var r := 0.0
	var g := 0.0
	var b := 0.0
	var n := 0.0
	var step_x: int = maxi(1, img.get_width() / 32)
	var step_y: int = maxi(1, img.get_height() / 16)
	for y in range(0, img.get_height(), step_y):
		for x in range(0, img.get_width(), step_x):
			var c := img.get_pixel(x, y)
			if c.a > 0.85:
				r += c.r
				g += c.g
				b += c.b
				n += 1.0
	if n < 1.0:
		return Color(0.28, 0.36, 0.24)
	return Color(r / n, g / n, b / n, 1.0)


## 整图明暗调整
func _tint_image(src: Image, factor: float) -> Image:
	var out := Image.create(src.get_width(), src.get_height(), false, src.get_format())
	for y in src.get_height():
		for x in src.get_width():
			var c := src.get_pixel(x, y)
			out.set_pixel(x, y, Color(
				clampf(c.r * factor, 0.0, 1.0),
				clampf(c.g * factor, 0.0, 1.0),
				clampf(c.b * factor, 0.0, 1.0), c.a))
	return out


## 在合成图上撒细节点
func _scatter_pixels(img: Image, rng: RandomNumberGenerator, w: int, h: int) -> void:
	for i in int(float(w * h) / 1600.0):
		var px := rng.randi_range(0, w - 2)
		var py := rng.randi_range(0, h - 3)
		var c := img.get_pixel(px, py)
		var dark := Color(c.r * 0.82, c.g * 0.82, c.b * 0.82, 1.0)
		img.set_pixel(px, py, dark)
		img.set_pixel(px + 1, py + 1, dark)


func _draw_fallback_ground() -> void:
	# 没有 tile 素材时的兜底：不是随机色块（会显得像马赛克），
	# 而是 3 个共享的"大色块层" + 程序化撒草簇，视觉上像草地。
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_val if seed_val != 0 else 999

	var W := map_w * TILE
	var H := map_h * TILE
	var iw := int(W)
	var ih := int(H)
	if iw <= 0 or ih <= 0:
		return

	# 用一张程序生成的噪点草地纹理 —— 一次绘制，极省节点
	var img := Image.create(iw, ih, false, Image.FORMAT_RGBA8)
	var base_c := Color("4a5f38")
	var alt_c := Color("445833")
	var alt2_c := Color("516639")

	# 先用底色整体填满（这一步很重要：不填会有黑色/透明底）
	img.fill(base_c)

	# 低分辨率噪点再放大，得到柔和的大块明暗（像手绘草地）
	# cell 取 32 且只有 2 种相近色，避免出现"马赛克格子"感
	var cell := 32
	var y := 0
	while y < ih:
		var x := 0
		while x < iw:
			var n := rng.randf()
			var c: Color = base_c
			if n < 0.30:
				c = alt_c
			elif n < 0.55:
				c = alt2_c
			var x1: int = mini(x + cell, iw)
			var y1: int = mini(y + cell, ih)
			if x1 > x and y1 > y:
				img.fill_rect(Rect2i(x, y, x1 - x, y1 - y), c)
			x += cell
		y += cell

	# 撒草簇（深色细碎小点），打破均匀感 —— 这是"草地"的关键
	var cluster_n := int(float(iw * ih) / 380.0)
	for i in cluster_n:
		var gx := rng.randi_range(0, iw - 3)
		var gy := rng.randi_range(0, ih - 4)
		var gc := Color(0.13, 0.20, 0.11, rng.randf_range(0.35, 0.70))
		img.fill_rect(Rect2i(gx, gy, 1, 2), gc)
	# 亮草尖
	for i in int(cluster_n * 0.6):
		var lx := rng.randi_range(0, iw - 2)
		var ly := rng.randi_range(0, ih - 3)
		img.fill_rect(Rect2i(lx, ly, 1, 2),
				Color(0.42, 0.55, 0.30, rng.randf_range(0.25, 0.55)))

	# 把 overrides 的地面画进同一张图（土路 / 石板 / 水）
	for cell_key in overrides.keys():
		var v2: Vector2i = cell_key
		var kind := String(overrides[cell_key])
		var c2 := Color("3a4732")
		match kind:
			"dirt":
				c2 = Color("7d6849")
			"stone":
				c2 = Color("6e6e73")
			"water_0", "water_1", "water_2":
				c2 = Color("34587a")
			"grass_dark":
				c2 = Color("33452a")
		var x0 := v2.x * int(TILE)
		var y0 := v2.y * int(TILE)
		# 裁到图像范围内
		var rw: int = int(TILE)
		var rh: int = int(TILE)
		if x0 < 0:
			rw += x0
			x0 = 0
		if y0 < 0:
			rh += y0
			y0 = 0
		rw = mini(rw, iw - x0)
		rh = mini(rh, ih - y0)
		if rw <= 0 or rh <= 0:
			continue
		# 加一点噪点让路面/石板不像纯色
		var j := rng.randf_range(-0.045, 0.045)
		img.fill_rect(Rect2i(x0, y0, rw, rh), Color(
				clampf(c2.r + j, 0.0, 1.0),
				clampf(c2.g + j, 0.0, 1.0),
				clampf(c2.b + j, 0.0, 1.0), 1.0))

	var tex := ImageTexture.create_from_image(img)
	var spr := Sprite2D.new()
	spr.texture = tex
	spr.centered = false
	spr.position = Vector2.ZERO
	spr.z_index = -110
	add_child(spr)


func _paint_paths_fallback() -> void:
	# 现在地面已经画进一张纹理里（见 _draw_fallback_ground），这里不再需要
	pass


func _scatter_details(rng: RandomNumberGenerator) -> void:
	var dt := Util.tex("res://assets/tiles/grass_dark.png")
	if dt == null:
		return
	for i in int(map_w * map_h * 0.10):
		var x := rng.randi_range(0, map_w - 1)
		var y := rng.randi_range(0, map_h - 1)
		if overrides.has(Vector2i(x, y)):
			continue
		var s := Sprite2D.new()
		s.texture = dt
		s.modulate = Color(1, 1, 1, 0.30)
		s.position = Vector2(x * TILE + rng.randf() * TILE, y * TILE + rng.randf() * TILE)
		s.scale = Vector2.ONE * rng.randf_range(0.35, 0.6)
		s.z_index = -99
		add_child(s)


# ---------------------------------------------------------------------
#  装饰件
# ---------------------------------------------------------------------
## 添加一个装饰件。id 对应 assets/tiles/<id>.png
func add_prop(id: String, px_pos: Vector2, p_scale: float = 1.0, solid_size: Vector2 = Vector2.ZERO) -> void:
	props.append({"id": id, "pos": px_pos, "scale": p_scale, "solid": solid_size})


## 加一块隐形碰撞（像素矩形，左上角 + 尺寸）。
## 用来挡住没有贴图的地方：地图边界、水塘、牌坊的两根立柱。
func add_blocker(rect: Rect2) -> void:
	blockers.append(rect)


func _build_props() -> void:
	var solid_body := StaticBody2D.new()
	solid_body.name = "PropColliders"
	solid_body.collision_layer = 1
	solid_body.collision_mask = 0
	add_child(solid_body)

	for p in props:
		var id := String(p["id"])
		var pos: Vector2 = p["pos"]
		var sc: float = p.get("scale", 1.0)
		# 装饰件贴图查找顺序：deco/（新版）-> tiles/（旧版）
		var t := Util.tex("res://assets/deco/%s.png" % id)
		if t == null:
			t = Util.tex("res://assets/tiles/%s.png" % id)

		var node: Node2D
		if t != null:
			var s := Sprite2D.new()
			s.texture = t
			s.centered = false
			s.scale = Vector2(sc, sc)
			# 锚点放到底部中央，这样排序更像"站在地上"。
			#
			# ⚠️ offset 是**未缩放的本地像素**，会被节点 scale 再乘一次。
			# 早期写成 -tsz.y（tsz = size*sc），等于把 scale 乘了两遍：
			# sc=1.35 的破庙算出 -641 而不是 -475，屋顶直接飞出屏幕顶部。
			# 正确做法：offset 只用原始贴图尺寸。
			var raw := t.get_size()
			s.offset = Vector2(-raw.x * 0.5, -raw.y)
			node = s
		else:
			# 缺图：程序化画一个能认出是什么的剪影（比纯色块好得多）
			node = _fallback_prop_visual(id, sc)

		node.position = pos
		# y-sort：用统一公式，玩家/NPC 也走同一个函数（见 ysort_z()），
		# 这样"站在井/树/房子后面"才会被正确遮挡。
		#
		# 关键：Ground 节点自身 z_index = -100（地面要压在最底）。
		# 默认 z_as_relative = true 时，子节点的实际 z 会变成 -100 + z，
		# 导致所有装饰件被整体下沉 100 —— 玩家（在 Village 下，z=0）就永远在最上层，
		# 「走到井后面被挡住」永远不会发生。
		# 所以这里必须关掉 z_as_relative，让装饰件用绝对 z 参与全局排序。
		node.z_as_relative = false
		node.z_index = ysort_z(pos.y)
		add_child(node)
		_prop_nodes.append(node)

		# 碰撞
		var sz: Vector2 = p.get("solid", Vector2.ZERO)
		if sz != Vector2.ZERO:
			var cs := CollisionShape2D.new()
			var rect := RectangleShape2D.new()
			rect.size = sz
			cs.shape = rect
			cs.position = pos + Vector2(0, -sz.y * 0.5)
			solid_body.add_child(cs)

	for b in blockers:
		var cb := CollisionShape2D.new()
		var rshape := RectangleShape2D.new()
		rshape.size = b.size
		cb.shape = rshape
		cb.position = b.position + b.size * 0.5
		solid_body.add_child(cb)


## 缺图时的程序化装饰件剪影
func _fallback_prop_visual(id: String, sc: float) -> Node2D:
	var root := Node2D.new()
	if id.begins_with("house"):
		# 房子：墙体 + 屋顶（三角）
		var w := 190.0 * sc
		var h := 120.0 * sc
		var wall := Polygon2D.new()
		wall.polygon = PackedVector2Array([
			Vector2(-w * 0.5, 0), Vector2(w * 0.5, 0),
			Vector2(w * 0.5, -h), Vector2(-w * 0.5, -h)])
		var wall_c := Color("8a7355")
		if id.contains("inn"):
			wall_c = Color("7d6a52")
		elif id.contains("smith"):
			wall_c = Color("6e6258")
		elif id.contains("herb"):
			wall_c = Color("7a7458")
		wall.color = wall_c
		root.add_child(wall)
		# 屋顶
		var roof := Polygon2D.new()
		var rh := 58.0 * sc
		roof.polygon = PackedVector2Array([
			Vector2(-w * 0.62, -h), Vector2(w * 0.62, -h),
			Vector2(w * 0.32, -h - rh), Vector2(-w * 0.32, -h - rh)])
		roof.color = Color("4a3a2c")
		root.add_child(roof)
		# 门窗
		var door := Polygon2D.new()
		door.polygon = PackedVector2Array([
			Vector2(-w * 0.10, 0), Vector2(w * 0.10, 0),
			Vector2(w * 0.10, -h * 0.44), Vector2(-w * 0.10, -h * 0.44)])
		door.color = Color("2e241c")
		root.add_child(door)
		var win := Polygon2D.new()
		win.polygon = PackedVector2Array([
			Vector2(w * 0.18, -h * 0.62), Vector2(w * 0.34, -h * 0.62),
			Vector2(w * 0.34, -h * 0.80), Vector2(w * 0.18, -h * 0.80)])
		win.color = Color("c9a24a")
		root.add_child(win)

	elif id.begins_with("tree"):
		# 树：树干 + 三团树冠
		var trunk := Polygon2D.new()
		trunk.polygon = PackedVector2Array([
			Vector2(-7, 0), Vector2(7, 0), Vector2(5, -46 * sc), Vector2(-5, -46 * sc)])
		trunk.color = Color("4a3826")
		root.add_child(trunk)
		var crown_colors := [Color("2f4a28"), Color("36552c"), Color("294020")]
		for i in 3:
			var blob := Polygon2D.new()
			var r := (40.0 - i * 6.0) * sc
			var cy := (-58.0 - i * 22.0) * sc
			var pts := PackedVector2Array()
			for k in 10:
				var a := TAU * float(k) / 10.0
				pts.append(Vector2(cos(a) * r, cy + sin(a) * r * 0.85))
			blob.polygon = pts
			blob.color = crown_colors[i]
			root.add_child(blob)

	elif id == "well":
		var base := Polygon2D.new()
		var pts2 := PackedVector2Array()
		for k in 14:
			var a2 := TAU * float(k) / 14.0
			pts2.append(Vector2(cos(a2) * 34.0, sin(a2) * 16.0 - 8.0))
		base.polygon = pts2
		base.color = Color("5e5e66")
		root.add_child(base)
		var inner := Polygon2D.new()
		var pts3 := PackedVector2Array()
		for k in 14:
			var a3 := TAU * float(k) / 14.0
			pts3.append(Vector2(cos(a3) * 22.0, sin(a3) * 10.0 - 10.0))
		inner.polygon = pts3
		inner.color = Color("1d2a36")
		root.add_child(inner)
		# 井架
		for sx in [-26.0, 26.0]:
			var post := Polygon2D.new()
			post.polygon = PackedVector2Array([
				Vector2(sx - 4, 0), Vector2(sx + 4, 0),
				Vector2(sx + 4, -76), Vector2(sx - 4, -76)])
			post.color = Color("5a4530")
			root.add_child(post)
		var roof2 := Polygon2D.new()
		roof2.polygon = PackedVector2Array([
			Vector2(-40, -76), Vector2(40, -76), Vector2(24, -98), Vector2(-24, -98)])
		roof2.color = Color("3f3020")
		root.add_child(roof2)

	elif id.begins_with("fence"):
		var rail := Polygon2D.new()
		rail.polygon = PackedVector2Array([
			Vector2(-30, 0), Vector2(30, 0), Vector2(30, -8), Vector2(-30, -8)])
		rail.color = Color("7a5c3a")
		root.add_child(rail)
		var rail2 := Polygon2D.new()
		rail2.polygon = PackedVector2Array([
			Vector2(-30, -22), Vector2(30, -22), Vector2(30, -30), Vector2(-30, -30)])
		rail2.color = Color("6b5032")
		root.add_child(rail2)
		for px in [-26.0, 0.0, 26.0]:
			var post2 := Polygon2D.new()
			post2.polygon = PackedVector2Array([
				Vector2(px - 4, 0), Vector2(px + 4, 0),
				Vector2(px + 4, -38), Vector2(px - 4, -38)])
			post2.color = Color("6b5032")
			root.add_child(post2)

	elif id == "shrine":
		# 破庙：残破的大屋顶 + 墙 + 缺了半边的门
		var w2 := 260.0 * sc
		var h2 := 130.0 * sc
		var wall2 := Polygon2D.new()
		wall2.polygon = PackedVector2Array([
			Vector2(-w2 * 0.5, 0), Vector2(w2 * 0.5, 0),
			Vector2(w2 * 0.5, -h2), Vector2(-w2 * 0.5, -h2)])
		wall2.color = Color("6a4a46")
		root.add_child(wall2)
		var roof3 := Polygon2D.new()
		roof3.polygon = PackedVector2Array([
			Vector2(-w2 * 0.64, -h2), Vector2(w2 * 0.64, -h2),
			Vector2(w2 * 0.40, -h2 - 54 * sc), Vector2(-w2 * 0.30, -h2 - 62 * sc)])
		roof3.color = Color("3a2a2a")
		root.add_child(roof3)
		# 破门
		var door2 := Polygon2D.new()
		door2.polygon = PackedVector2Array([
			Vector2(-w2 * 0.14, 0), Vector2(w2 * 0.14, 0),
			Vector2(w2 * 0.14, -h2 * 0.58), Vector2(-w2 * 0.14, -h2 * 0.58)])
		door2.color = Color("140f12")
		root.add_child(door2)
		# 烛光
		var glow := Polygon2D.new()
		var gp := PackedVector2Array()
		for k in 12:
			var a4 := TAU * float(k) / 12.0
			gp.append(Vector2(cos(a4) * 20.0, -h2 * 0.35 + sin(a4) * 20.0))
		glow.polygon = gp
		glow.color = Color(1.0, 0.7, 0.3, 0.22)
		root.add_child(glow)

	elif id == "stone":
		var rock := Polygon2D.new()
		var rp := PackedVector2Array()
		var rr := 34.0 * sc
		for k in 9:
			var a5 := TAU * float(k) / 9.0
			var rad := rr * (0.75 + 0.35 * sin(float(k) * 2.1))
			rp.append(Vector2(cos(a5) * rad, sin(a5) * rad * 0.55 - 4.0))
		rock.polygon = rp
		rock.color = Color("5c5c62")
		root.add_child(rock)
	else:
		var r := ColorRect.new()
		r.color = Color("4a4a4a")
		r.size = Vector2(96, 96) * sc
		r.position = Vector2(-48, -96) * sc
		r.mouse_filter = Control.MOUSE_FILTER_IGNORE
		root.add_child(r)
	return root


func _fallback_prop_color(id: String) -> Color:
	if id.begins_with("tree"):
		return Color("2c4426")
	if id.begins_with("house"):
		return Color("6b4a33")
	if id == "well":
		return Color("55555c")
	if id == "fence":
		return Color("7a5c3a")
	if id == "shrine":
		return Color("6a4a4a")
	return Color("4a4a4a")
