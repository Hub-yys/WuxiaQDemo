extends "res://scripts/world/world_base.gd"
## 梧桐村：Demo 的核心地图。
##
## 布局（格子坐标，40×30 格 / 2560×1920 像素）：
##   · 南北主路 x=19..21：北通村后树林，南到村口牌坊
##   · 东西横街 y=20..21：西接药庐，东接铁匠铺
##   · 村中央石板广场 x=15..25, y=13..19，水井在广场正中
##   · 广场北沿：村长家（西）/ 客栈（东），大门都朝南开在广场上
##   · 西北角破庙、东北角夯土农舍 + 谷仓、西南角水塘、东南角阁楼 + 柴房
## NPC 位置来自 data/npcs.json（改地图时记得同步）。
## 注意：TILE / _transitioning 等成员已在 world_base.gd 定义，子类不能重复声明。

# 布局常量（格子坐标）
const MAP_W := 40
const MAP_H := 30
const ROAD_X := 20          # 主路所在列（路宽 3 格：ROAD_X-1 .. ROAD_X+1）
const PLAZA := Rect2i(15, 13, 11, 7)   # 村中央广场（石板）
const STREET_Y := 20        # 东西横街起始行（宽 2 格）
const POND_C := Vector2(8.5, 25.0)     # 水塘椭圆中心（格）
const POND_R := Vector2(4.0, 2.5)      # 水塘椭圆半径（格）

## 建筑锚点（像素，= 贴图底边中点 = 门口的地面）
const POS_SHRINE := Vector2(5.0, 8.0)
const POS_HEAD := Vector2(13.0, 13.0)
const POS_INN := Vector2(26.0, 13.0)
const POS_EARTH := Vector2(33.5, 9.0)
const POS_LOG := Vector2(2.5, 15.0)
const POS_YAOPO := Vector2(10.5, 20.0)
const POS_FORGE := Vector2(30.0, 20.0)
const POS_LOFT := Vector2(36.3, 20.0)
const POS_GATE := Vector2(20.5, 27.0)
const POS_SHED := Vector2(35.5, 25.0)
const POS_BOARD := Vector2(16.6, 18.0)
const POS_WELL := Vector2(20.5, 17.5)

## 门的横向偏移（贴图坐标里门并不总在正中）
const INN_DOOR_DX := 0.0

var _plaza_cleared := false
var _footprints: Array[Rect2] = []     # 建筑占地，草丛/花丛要避开
var _pond_cells: Array[Vector2i] = []


func _default_ground() -> String:
	return "grass"


func _scene_display_name() -> String:
	var g := get_node_or_null("/root/Game")
	if g != null and g.gs != null and g.gs.get_flag("night_started"):
		return "梧桐村 · 夜"
	return "梧桐村"


func scene_key() -> String:
	return "village"


func _configure_map() -> void:
	map_w = MAP_W
	map_h = MAP_H
	world_seed = 20240501
	# 出生点尽量落在广场偏西：一进村就能同时看见水井、柳伯、阿禾、小二。
	# 注意主角的碰撞体在节点下方 34px，y 要避开水井（井在 17.5 行、贴图向上 2 格）。
	spawns = {
		"start": Vector2(18.5 * TILE, 16 * TILE),          # 广场西侧
		"center": Vector2(18.5 * TILE, 16 * TILE),
		"shrine": Vector2(POS_SHRINE.x * TILE, 9.5 * TILE),  # 破庙门前（避开进庙触发器）
		"forest": Vector2(ROAD_X * TILE + 32, 3.5 * TILE),    # 村后树林口（北）
		"inn_door": Vector2(POS_INN.x * TILE + INN_DOOR_DX, 13.45 * TILE),
		"herb_door": Vector2(POS_YAOPO.x * TILE, 20.45 * TILE),
		"liubo_door": Vector2(POS_HEAD.x * TILE, 13.45 * TILE),
		"smith_door": Vector2(POS_FORGE.x * TILE, 20.45 * TILE),
	}


# ---------------------------------------------------------------------
#  地图布局
# ---------------------------------------------------------------------
func _build_world(g: Node2D) -> void:
	g.configure(MAP_W, MAP_H, "grass", world_seed)

	# --- 主路 + 横街 + 支路（土）---
	_paint_roads(g)

	# --- 村中央广场：石板（压在主路之上）---
	_fill(g, PLAZA.position.x, PLAZA.position.y,
			PLAZA.position.x + PLAZA.size.x - 1, PLAZA.position.y + PLAZA.size.y - 1, "stone")

	# --- 村口水塘：椭圆岸线 ---
	for yy in range(21, 29):
		for xx in range(3, 14):
			var dx := (float(xx) + 0.5 - POND_C.x) / POND_R.x
			var dy := (float(yy) + 0.5 - POND_C.y) / POND_R.y
			if dx * dx + dy * dy <= 1.0:
				g.overrides[Vector2i(xx, yy)] = "water_%d" % ((xx * 3 + yy) % 3)
				_pond_cells.append(Vector2i(xx, yy))

	# --- 北面村后树林入口：暗草 ---
	_fill(g, 12, 0, 28, 2, "grass_dark")

	# --- 地图边缘围墙（不可走的深色草地）---
	for x in MAP_W:
		g.overrides[Vector2i(x, 0)] = "grass_dark"
		g.overrides[Vector2i(x, MAP_H - 1)] = "grass_dark"
	for y in MAP_H:
		g.overrides[Vector2i(0, y)] = "grass_dark"
		g.overrides[Vector2i(MAP_W - 1, y)] = "grass_dark"

	_place_buildings(g)
	_place_nature(g)
	_place_blockers(g)


## 把一个矩形格子区域刷成某种地面（自动裁掉越界格）
func _fill(g: Node2D, x0: int, y0: int, x1: int, y1: int, kind: String) -> void:
	for yy in range(y0, y1 + 1):
		for xx in range(x0, x1 + 1):
			if xx < 0 or yy < 0 or xx >= MAP_W or yy >= MAP_H:
				continue
			g.overrides[Vector2i(xx, yy)] = kind


## 道路：南北主路 + 东西横街 + 每栋房子门前的土路。
## 坐标按"门位于房子锚点正下方"来铺，房子/门口改动时同步改这里。
func _paint_roads(g: Node2D) -> void:
	# 南北主路：村后树林 -> 村口牌坊
	_fill(g, ROAD_X - 1, 2, ROAD_X + 1, MAP_H - 2, "dirt")
	# 东西横街：药庐 -> 铁匠铺
	_fill(g, 4, STREET_Y, 35, STREET_Y + 1, "dirt")
	# 西侧小路：破庙 -> 横街
	_fill(g, 5, 8, 6, STREET_Y - 1, "dirt")
	# 门前土坪都往上多铺一格：贴图底边是毛边，土路要压到房子脚下才不留草缝
	# 破庙门前
	_fill(g, 3, 7, 7, 8, "dirt")
	# 村长家门口 -> 广场
	_fill(g, 12, 12, 14, 13, "dirt")
	# 客栈门口 -> 广场
	_fill(g, 25, 12, 26, 12, "dirt")
	# 药庐 / 铁匠铺 / 阁楼门口 -> 横街
	_fill(g, 9, 19, 11, 19, "dirt")
	_fill(g, 29, 19, 31, 19, "dirt")
	_fill(g, 35, 19, 37, 19, "dirt")
	# 农舍 / 原木小屋 / 柴房门口的土坪
	_fill(g, 32, 8, 34, 10, "dirt")
	_fill(g, 2, 14, 4, 15, "dirt")
	_fill(g, 34, 22, 36, 22, "dirt")


func _place_buildings(g: Node2D) -> void:
	# 锚点 = 贴图底边中点 = 门口的地面；房子向上、向两侧展开。
	# 碰撞体默认覆盖整张贴图（见 _house），玩家穿不过墙体和屋顶。
	_house(g, "shrine", POS_SHRINE)                                # 破庙
	_house(g, "house_head", POS_HEAD)                              # 村长家·梧桐大院
	_house(g, "house_inn", POS_INN)                                # 客栈（两层重檐）
	_house(g, "house_yaopo", POS_YAOPO)                            # 药庐（茅草顶）
	_house(g, "house_forge", POS_FORGE)                            # 铁匠铺（石砌 + 敞棚）
	_house(g, "cottage_earth", POS_EARTH)                          # 夯土农舍 + 谷仓
	_house(g, "cottage_log", POS_LOG)                              # 原木小屋
	_house(g, "cottage_loft", POS_LOFT)                            # 阁楼木屋
	# 柴房贴图顶到 236px，会压住横街南侧一行，碰撞只给到 190px 让路
	_house(g, "shed", POS_SHED, Vector2(280, 190))                  # 柴房
	# 告示牌是立在广场上的薄板，只挡底座，玩家可以从牌子后面走过
	_house(g, "notice_board", POS_BOARD, Vector2(120, 36))         # 告示牌
	g.add_prop("well", POS_WELL * TILE, 1.0, Vector2(72, 40))   # 水井
	# 村口牌坊：中间要能走过去，所以贴图本身不加碰撞，两根立柱用隐形块挡
	g.add_prop("gate_arch", POS_GATE * TILE, 1.0)
	_footprints.append(Rect2(POS_GATE * TILE - Vector2(160, 306), Vector2(320, 306)))

	# --- 灯笼：广场四角 + 主路北口 + 破庙门前 ---
	_lantern(g, Vector2(18.4 * TILE, 12.2 * TILE), 0.85)
	_lantern(g, Vector2(15.4 * TILE, 13.5 * TILE), 0.85)
	_lantern(g, Vector2(22.3 * TILE, 13.5 * TILE), 0.85)
	_lantern(g, Vector2(14.6 * TILE, 19.7 * TILE), 0.85)
	_lantern(g, Vector2(24.2 * TILE, 19.7 * TILE), 0.85)
	_lantern(g, Vector2(3.4 * TILE, 8.4 * TILE), 0.80)
	_lantern(g, Vector2(6.6 * TILE, 8.4 * TILE), 0.80)

	# --- 客栈门口货堆 ---
	g.add_prop("barrel", Vector2(23.0 * TILE, 13.7 * TILE), 0.7, Vector2(20, 12))
	g.add_prop("crate", Vector2(28.9 * TILE, 13.7 * TILE), 1.0, Vector2(26, 16))

	# --- 铁匠铺 / 柴房 / 农舍周围 ---
	g.add_prop("barrel", Vector2(26.0 * TILE, 20.2 * TILE), 0.7, Vector2(20, 12))
	g.add_prop("rock_small_1", Vector2(32.5 * TILE, 23.6 * TILE), 0.9, Vector2(30, 16))
	g.add_prop("haystack", Vector2(29.5 * TILE, 26.0 * TILE), 0.9, Vector2(34, 18))
	g.add_prop("crate", Vector2(4.4 * TILE, 15.6 * TILE), 1.0, Vector2(26, 16))

	# --- 药庐药园：篱笆 + 花草 ---
	g.add_prop("fence", Vector2(13.9 * TILE, 19.4 * TILE), 0.8, Vector2(46, 18))
	g.add_prop("fence", Vector2(14.9 * TILE, 19.4 * TILE), 0.8, Vector2(46, 18))
	g.add_prop("flower_yellow", Vector2(13.6 * TILE, 18.8 * TILE), 0.9)
	g.add_prop("flower_white", Vector2(14.6 * TILE, 18.9 * TILE), 0.9)


## 放一栋房子，并登记它的占地（草丛/花丛要避开）。
## 碰撞体默认取整张贴图的可见范围 —— 玩家不能从侧面走进墙体或屋顶里，
## 只能站在房子前面或绕到房子后面去。solid 传了就用传的（薄板、挡路的房子）。
func _house(g: Node2D, id: String, tile_pos: Vector2, solid: Vector2 = Vector2.ZERO) -> void:
	var pos := tile_pos * TILE
	var t := _tex_size(id)
	if solid == Vector2.ZERO:
		solid = t
	g.add_prop(id, pos, 1.0, solid)
	_footprints.append(Rect2(pos.x - t.x * 0.5, pos.y - t.y, t.x, t.y))


func _tex_size(id: String) -> Vector2:
	var t := Util.tex_first([
		"res://assets/deco/%s.png" % id,
		"res://assets/tiles/%s.png" % id,
	])
	return t.get_size() if t != null else Vector2(200, 160)


## 石灯笼（props 查找顺序是 deco/ → tiles/，lantern 只有 tiles/ 版）
func _lantern(g: Node2D, pos: Vector2, sc: float) -> void:
	g.add_prop("lantern", pos, sc, Vector2(22, 14))


func _place_nature(g: Node2D) -> void:
	"""树 / 石头 / 草丛 / 花 —— 密铺，营造参考图那种繁茂感"""

	# --- 村后树林边缘（北侧一排树；避开破庙 x2..8 与树林口 x16..25）---
	var tree_x := [10, 12, 14, 26, 28, 31, 34, 37]
	for i in tree_x.size():
		var tx: int = tree_x[i]
		var nm := "tree_green_1" if i % 3 == 0 else ("tree_green_2" if i % 3 == 1 else "tree_blossom")
		g.add_prop(nm, Vector2(tx * TILE + 20, 3.4 * TILE), 1.0, Vector2(46, 30))

	# --- 村内散树（都放在空地上，别压住房子和水塘）---
	var inner := [
		Vector2(23.5 * TILE, 5.5 * TILE), Vector2(15.0 * TILE, 28.0 * TILE),
		Vector2(1.0 * TILE, 22.0 * TILE),
	]
	for i in inner.size():
		var nm2 := "tree_blossom" if i % 4 == 3 else ("tree_green_2" if i % 2 else "tree_green_1")
		g.add_prop(nm2, inner[i], 0.92, Vector2(42, 28))

	# --- 村界树带：东西南三面稀疏围合（南侧避开水塘和牌坊）---
	var edge := [
		Vector2(38.8 * TILE, 4.5 * TILE), Vector2(38.8 * TILE, 8.0 * TILE),
		Vector2(39.0 * TILE, 13.0 * TILE),
		Vector2(0.8 * TILE, 1.5 * TILE),
		Vector2(14.5 * TILE, 28.6 * TILE), Vector2(26.0 * TILE, 28.6 * TILE),
		Vector2(30.5 * TILE, 28.6 * TILE),
	]
	for i in edge.size():
		var nm3 := "tree_green_1" if i % 2 == 0 else "tree_green_2"
		g.add_prop(nm3, edge[i], 1.0, Vector2(46, 30))

	# --- 石头 ---
	g.add_prop("rock_big_1", Vector2(3.6 * TILE, 24.5 * TILE), 1.0, Vector2(60, 30))
	g.add_prop("rock_big_1", Vector2(38.0 * TILE, 21.5 * TILE), 0.9, Vector2(56, 28))
	g.add_prop("rock_small_1", Vector2(17.0 * TILE, 23.6 * TILE), 1.0, Vector2(34, 18))
	g.add_prop("rock_small_1", Vector2(18.0 * TILE, 11.5 * TILE), 0.9, Vector2(30, 16))
	g.add_prop("pebbles", Vector2(15.0 * TILE, 23.4 * TILE), 1.0)
	g.add_prop("pebbles", Vector2(27.0 * TILE, 23.0 * TILE), 0.9)

	# --- 池塘岸线：卵石 / 碎石 / 花草把方块边缘藏起来 ---
	g.add_prop("pebbles", Vector2(4.2 * TILE, 26.8 * TILE), 1.0)
	g.add_prop("pebbles", Vector2(12.6 * TILE, 23.4 * TILE), 1.0)
	g.add_prop("rock_small_1", Vector2(3.4 * TILE, 23.4 * TILE), 0.9, Vector2(30, 16))
	g.add_prop("tuft_2", Vector2(4.6 * TILE, 27.6 * TILE), 1.0)
	g.add_prop("tuft_1", Vector2(6.8 * TILE, 22.9 * TILE), 1.0)
	g.add_prop("tuft_3", Vector2(10.2 * TILE, 23.0 * TILE), 1.0)
	g.add_prop("tuft_2", Vector2(12.8 * TILE, 26.4 * TILE), 1.0)
	g.add_prop("flower_mix", Vector2(13.6 * TILE, 26.0 * TILE), 0.9)
	g.add_prop("flower_white", Vector2(3.6 * TILE, 25.4 * TILE), 0.9)

	# --- 篱笆（东南角菜园）---
	for i in 5:
		g.add_prop("fence", Vector2((23 + i) * TILE, 24 * TILE), 1.0, Vector2(58, 22))

	# --- 草丛：全图密铺（参考图繁茂感的关键）---
	var rng := RandomNumberGenerator.new()
	rng.seed = 20240501
	var placed := 0
	var tries := 0
	while placed < 130 and tries < 1400:
		tries += 1
		var cx := rng.randi_range(1, MAP_W - 2)
		var cy := rng.randi_range(3, MAP_H - 2)
		var cell := Vector2i(cx, cy)
		if g.overrides.has(cell):
			continue
		var px := Vector2(cx * TILE + rng.randf() * TILE, cy * TILE + rng.randf() * TILE)
		if px.distance_to(Vector2(18.5 * TILE, 16 * TILE)) < TILE * 2.2:
			continue
		if _inside_footprint(px):
			continue
		var nm3: String = ["tuft_1", "tuft_2", "tuft_3"][rng.randi_range(0, 2)]
		g.add_prop(nm3, px, rng.randf_range(0.75, 1.15), Vector2(0, 0))
		placed += 1

	# --- 花丛 ---
	var placed2 := 0
	var tries2 := 0
	while placed2 < 46 and tries2 < 800:
		tries2 += 1
		var fx := rng.randi_range(1, MAP_W - 2)
		var fy := rng.randi_range(4, MAP_H - 2)
		if g.overrides.has(Vector2i(fx, fy)):
			continue
		var px2 := Vector2(fx * TILE + rng.randf() * TILE, fy * TILE + rng.randf() * TILE)
		if _inside_footprint(px2):
			continue
		var fn: String = ["flower_yellow", "flower_white", "flower_mix"][rng.randi_range(0, 2)]
		g.add_prop(fn, px2, rng.randf_range(0.70, 1.05), Vector2(0, 0))
		placed2 += 1

	print("[Village] 装饰：草丛 %d / 花丛 %d" % [placed, placed2])


func _inside_footprint(px: Vector2) -> bool:
	for r in _footprints:
		if r.has_point(px):
			return true
	return false


## 看不见但不能走的地方：地图四边、水塘、牌坊的两根立柱
func _place_blockers(g: Node2D) -> void:
	var w := MAP_W * TILE
	var h := MAP_H * TILE
	g.add_blocker(Rect2(0, 0, w, 56))
	g.add_blocker(Rect2(0, h - 56, w, 56))
	g.add_blocker(Rect2(0, 0, 56, h))
	g.add_blocker(Rect2(w - 56, 0, 56, h))

	# 水塘：逐行取水格的最左/最右，合成一条条横挡（两侧各缩 10px 留出岸边）
	var rows := {}
	for c in _pond_cells:
		if not rows.has(c.y):
			rows[c.y] = [c.x, c.x]
		else:
			rows[c.y][0] = mini(rows[c.y][0], c.x)
			rows[c.y][1] = maxi(rows[c.y][1], c.x)
	for yy in rows.keys():
		var a: int = rows[yy][0]
		var b: int = rows[yy][1]
		g.add_blocker(Rect2(a * TILE + 10.0, yy * TILE,
				(b - a + 1) * TILE - 20.0, TILE))

	# 牌坊立柱（贴图里柱脚在 x=50..92 / 230..272，底边离贴图底 16px）
	var gp := POS_GATE * TILE
	g.add_blocker(Rect2(gp.x - 110.0, gp.y - 40.0, 42.0, 40.0))
	g.add_blocker(Rect2(gp.x + 70.0, gp.y - 40.0, 42.0, 40.0))


# ---------------------------------------------------------------------
#  额外物件 / 触发区
# ---------------------------------------------------------------------
func _build_extras() -> void:
	super._build_extras()

	# 进门（门口按 E 切换室内场景）。门都开在房子贴图底边上方约 30px 处。
	add_interactable(Vector2(POS_INN.x * TILE + INN_DOOR_DX, 12.75 * TILE), "",
			"[E] 进入客栈", Color(0.8, 0.7, 0.4), "door", "inn_interior", "entrance")
	add_interactable(Vector2(POS_YAOPO.x * TILE, 19.75 * TILE), "",
			"[E] 进入药庐", Color(0.8, 0.7, 0.4), "door", "herb_interior", "entrance")
	add_interactable(Vector2(POS_HEAD.x * TILE, 12.75 * TILE), "",
			"[E] 进入村长家", Color(0.8, 0.7, 0.4), "door", "liubo_home", "entrance")
	add_interactable(Vector2(POS_FORGE.x * TILE, 19.75 * TILE), "",
			"[E] 进入铁匠铺", Color(0.8, 0.7, 0.4), "door", "smithy", "entrance")

	# 村后树林路牌
	add_interactable(
		Vector2(ROAD_X * TILE + 32, 5.2 * TILE),
		"forest_sign", "[E] 破庙", Color(0.55, 0.42, 0.42), "box")
	_add_shrine_gate()

	# 村后树林入口（北）
	add_area_trigger(
		Rect2(Vector2(14 * TILE, 0), Vector2(13 * TILE, 1.6 * TILE)),
		_enter_forest)

	# 初始化 NPC 对话状态
	for n in npcs.values():
		if is_instance_valid(n):
			_refresh_npc_dialogue(n)

	# 夜袭检查
	_check_night()


func _add_shrine_gate() -> void:
	# 破庙的入口就在庙门前一格
	add_area_trigger(
		Rect2(Vector2(POS_SHRINE.x * TILE - 2 * TILE, POS_SHRINE.y * TILE),
				Vector2(4 * TILE, TILE)),
		_enter_shrine)


func _enter_forest() -> void:
	if _transitioning:
		return
	var g := get_node_or_null("/root/Game")
	if g == null:
		return
	_transitioning = true
	g.goto_scene_key("forest", "from_village")


func _enter_shrine() -> void:
	if _transitioning:
		return
	var g := get_node_or_null("/root/Game")
	if g == null:
		return
	_transitioning = true
	g.goto_scene_key("shrine", "start")


# ---------------------------------------------------------------------
#  剧情推进（进入场景时按优先级检查）
#
#  状态机：
#   1. 没醒过          -> intro_shrine（首次在村里醒来其实是 Shrine 播，这里兜底）
#   2. main_1 已交付   且 没开始夜袭 -> night_attack（内部 next 到 boss_before）
#   3. boss_defeated  但 没播 chapter_end 对话 -> chapter_end
#   4. chapter1_complete -> 章节结算卡
# ---------------------------------------------------------------------
var _story_started := false


func _check_night() -> void:
	if _story_started:
		return
	_story_started = true

	var g := get_node_or_null("/root/Game")
	if g == null or g.gs == null or g.quests == null:
		return

	# 1) 未醒
	if not g.gs.get_flag("awakened"):
		await get_tree().create_timer(0.5).timeout
		start_dialogue("intro_shrine")
		return

	# 4) 章节已完 -> 结算卡
	if g.gs.get_flag("chapter1_complete"):
		await get_tree().create_timer(0.4).timeout
		_show_chapter_end_direct()
		return

	# 3) BOSS 已败 -> 战后对话（boss_after 的 next 是 chapter_end）
	if g.gs.get_flag("boss_defeated"):
		await get_tree().create_timer(0.5).timeout
		if g.quests.get_quest_state("main_2") != "completed":
			start_dialogue("boss_after", Callable(self, "_on_boss_after_done"))
		else:
			_on_boss_after_done()
		return

	# 2) 主线1 已完成 -> 夜袭
	var boss_pending: bool = bool(g.gs.get_flag("night_started"))
	if not boss_pending and not g.gs.get_flag("boss_defeated"):
		var m1 := String(g.quests.get_quest_state("main_1"))
		if m1 == "completed":
			await get_tree().create_timer(1.0).timeout
			start_dialogue("night_attack", Callable(self, "_on_night_attack_done"))


## boss_after 对话结束后：确保任务结算，然后播章节结语
func _on_boss_after_done() -> void:
	var g := get_node_or_null("/root/Game")
	if g == null or g.gs == null:
		return
	if not g.gs.get_flag("chapter1_complete"):
		start_dialogue("chapter_end", Callable(self, "_on_chapter_end_dialogue_done"))
	else:
		_on_chapter_end_dialogue_done()


func _on_chapter_end_dialogue_done() -> void:
	var g := get_node_or_null("/root/Game")
	if g != null and g.has_method("finish_chapter"):
		g.finish_chapter()
	else:
		_show_chapter_end_direct()


func _show_chapter_end_direct() -> void:
	var script := load("res://scripts/ui/chapter_end.gd")
	if script == null:
		return
	var layer := CanvasLayer.new()
	layer.name = "ChapterEndLayer"
	layer.layer = 100
	add_child(layer)
	var inst := Control.new()
	inst.set_script(script)
	inst.set_anchors_preset(Control.PRESET_FULL_RECT)
	if inst.has_method("set_anchors_and_offsets_preset"):
		inst.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	layer.add_child(inst)


# ---------------------------------------------------------------------
#  夜袭处理：对话里 action battle:boss_night 会发 battle_requested
# ---------------------------------------------------------------------
func _ready() -> void:
	super._ready()
	# 战斗系统已移除：夜袭改为对话直接推进，不再监听 battle_requested。
	# 夜晚氛围：在 _build_world 时已按 flag 决定，这里只在切到夜晚时补一次压暗
	_apply_night_tint()


## 夜幕：整体压暗 + 暖色火光，营造"夜袭"氛围
func _apply_night_tint() -> void:
	var g := get_node_or_null("/root/Game")
	if g == null or g.gs == null:
		return
	if not g.gs.get_flag("night_started"):
		return
	if g.gs.get_flag("chapter1_complete"):
		return

	var layer := CanvasLayer.new()
	layer.name = "NightLayer"
	layer.layer = 5
	add_child(layer)

	# 深蓝夜色覆盖（用 blend 的 modulate 更自然）
	var tint := ColorRect.new()
	tint.color = Color(0.06, 0.10, 0.26, 0.52)
	tint.set_anchors_preset(Control.PRESET_FULL_RECT)
	if tint.has_method("set_anchors_and_offsets_preset"):
		tint.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	tint.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layer.add_child(tint)

	# 几处火把光晕（暖色圆）
	for i in 5:
		var glow := _make_glow(Vector2(200 + i * 230, 260 + (i % 3) * 130), 150.0,
				Color(1.0, 0.62, 0.24, 0.30))
		layer.add_child(glow)
		# 呼吸闪烁
		var tw := create_tween().set_loops()
		tw.tween_property(glow, "modulate:a", 0.65, 0.7 + i * 0.12)
		tw.tween_property(glow, "modulate:a", 1.0, 0.7 + i * 0.12)


func _make_glow(center: Vector2, radius: float, c: Color) -> Node2D:
	var n := Node2D.new()
	n.position = center
	var poly := Polygon2D.new()
	var pts := PackedVector2Array()
	for i in 24:
		var a := TAU * float(i) / 24.0
		pts.append(Vector2(cos(a), sin(a)) * radius)
	poly.polygon = pts
	poly.color = c
	n.add_child(poly)
	return n


## 夜袭预告演完 -> 独眼豹登场对话 -> 打完
func _on_night_attack_done() -> void:
	start_dialogue("boss_before", Callable(self, "_start_boss_raid"))


## 夜袭：boss_before 对话结束后，在大世界原地开打独眼豹。
func _start_boss_raid() -> void:
	var g := get_node_or_null("/root/Game")
	if g == null:
		return
	if combat_active:
		return
	if g.gs.get_flag("boss_defeated"):
		finish_boss_raid(true)
		return
	var cfg: Dictionary = g.get_encounter_config("boss_night")
	if cfg.is_empty():
		finish_boss_raid(true)
		return
	_transitioning = true
	start_realtime_battle(Array(cfg.get("enemies", [])), finish_boss_raid)


## BOSS 战结束：胜则置位并播 boss_after；败则回村调息
func finish_boss_raid(victory: bool, _result: Dictionary = {}) -> void:
	_transitioning = false
	var g := get_node_or_null("/root/Game")
	if g == null:
		return
	if not victory:
		g.toast("你被打倒了……回村调息后再来。")
		g.gs.set_hp(maxi(1, int(g.gs.get_max_hp() * 0.4)))
		g.gs.set_mp(g.gs.get_max_mp())
		return
	g.on_encounter_won("boss_night")
	start_dialogue("boss_after", Callable(self, "_on_boss_after_done"))
