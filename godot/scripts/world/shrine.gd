extends "res://scripts/world/world_base.gd"
## 破庙：序章醒来处。断水剑与金疮药可拾取（走 dialogue 的 give_item 动作）。
## 小而紧凑的场景，只有一间破殿 + 院子里几棵树。
## 注意：TILE / _transitioning 等成员已在 world_base.gd 定义，子类不能重复声明。
##
## 尺寸说明（重要）：地图必须比「相机可见世界」大，否则必然露黑边。
## 相机 zoom=0.8 时可见 1600×900 的世界；20×15 格 = 1280×960 比它窄，
## 宽度上无法被铺满 → 屏幕左右各留 128px 黑。
## 改成 26×15 = 1664×960 后，min_zoom = max(1280/1664, 720/960) = 0.769 < 0.8，
## 默认 zoom 得以保留，黑边消失。场景内容整体右移 3 格保持居中。

const MAP_W := 26
const MAP_H := 15

var _supply_taken := false


func _default_ground() -> String:
	return "stone"


func scene_key() -> String:
	return "shrine"


func _scene_display_name() -> String:
	return "村外破庙"


func _configure_map() -> void:
	map_w = MAP_W
	map_h = MAP_H
	world_seed = 31337
	spawns = {
		"start": Vector2(13 * TILE, 11 * TILE),
		"exit": Vector2(13 * TILE, 13 * TILE),
	}


func _build_world(g: Node2D) -> void:
	g.configure(MAP_W, MAP_H, "grass_dark", world_seed)

	# ── 庙前石板院子（不规则边缘）─────────────────────────────────
	# ⚠️ 早期是 for y in range(8,13) / for x in range(6,20) 的硬矩形，
	# 截图里就是一块四四方方的石板贴片浮在草地上，接缝硬得像贴纸。
	# 现在改成：以矩形为主体，但每个边缘格用哈希随机"啃掉"一部分，
	# 让边界呈锯齿状；再在外围撒一圈零散石板做过渡。
	var rng := RandomNumberGenerator.new()
	rng.seed = world_seed

	# 院子主体 6..19 × 8..12，四边随机缺角（角上更容易缺）
	for y in range(8, 13):
		for x in range(6, 20):
			var edge := 0
			if x == 6 or x == 19:
				edge += 2
			if y == 8 or y == 12:
				edge += 2
			if (x == 6 or x == 19) and (y == 8 or y == 12):
				edge += 3
			# edge=0 时必然保留；边缘按概率缺
			if edge > 0 and rng.randf() < 0.16 + 0.10 * float(edge):
				continue
			g.overrides[Vector2i(x, y)] = "stone"
	# 外围零散石板（过渡带，打碎矩形的直角感）
	for i in 24:
		var px := rng.randi_range(3, 22)
		var py := rng.randi_range(6, 15)
		g.overrides[Vector2i(px, py)] = "stone"

	# ── 庙内地面（同上，但更规整一点，因为建筑本身是直的）────────
	for y in range(3, 8):
		for x in range(7, 19):
			if (x == 7 or x == 18) and rng.randf() < 0.28:
				continue
			if y == 3 and rng.randf() < 0.22:
				continue
			g.overrides[Vector2i(x, y)] = "stone"

	# ── 通往南边的土路（两边啃毛，别是 3 格宽的死直线）────────────
	for y in range(13, MAP_H):
		var wob := 0
		if rng.randf() < 0.34:
			wob = 1 if rng.randf() < 0.5 else -1
		var x0 := 12 + wob
		var x1 := 14 + wob
		for x in range(x0, x1 + 1):
			g.overrides[Vector2i(x, y)] = "dirt"
		# 偶尔多铺一格，制造宽窄变化
		if rng.randf() < 0.30:
			g.overrides[Vector2i(x0 - 1, y)] = "dirt"

	# 破庙主体。
	# 锚点在**图片底部中央**（见 world_ground._build_props），384×352 按 1.35 缩放后
	# 高 475、宽 518。相机 zoom 0.8 时屏顶对应的世界 y = 60（相机被 limit 钉在 y=510，
	# 可视半高 450），所以锚点 y 必须 ≥ 60+475 = 535 才不会把屋顶切掉。
	# 取 9 格 = 576，屋顶正好落在屏幕 y≈59 处；x 取 13 格 = 832 居中。
	g.add_prop("shrine", Vector2(13 * TILE, 9 * TILE), 1.35, Vector2(260, 46))

	# 院子里的树（残破、稀疏）
	for p in [
		Vector2(3 * TILE, 7 * TILE), Vector2(22 * TILE, 8 * TILE),
		Vector2(4 * TILE, 12 * TILE), Vector2(21 * TILE, 12 * TILE),
		Vector2(2 * TILE, 10 * TILE),
	]:
		g.add_prop("tree", p, 0.95, Vector2(38, 26))

	# 断裂的围墙（用篱笆当矮墙）
	for i in 4:
		g.add_prop("fence", Vector2((5 + i) * TILE, 13 * TILE), 1.0, Vector2(58, 22))
	for i in 3:
		g.add_prop("fence", Vector2((19 + i) * TILE, (12 - i) * TILE), 1.0, Vector2(58, 22))

	# 倒了的香炉 / 石块（"stone" 是地板石板 tile，不能当道具用）
	g.add_prop("rock_big_1", Vector2(11 * TILE, 9 * TILE), 0.5, Vector2(52, 24))
	g.add_prop("rock_small_1", Vector2(16 * TILE, 10 * TILE), 0.6, Vector2(38, 20))


func _build_extras() -> void:
	super._build_extras()

	# 神台下的油布包（断水剑 + 金疮药）——只在还没拿过时出现
	var g := get_node_or_null("/root/Game")
	_supply_taken = g != null and g.gs != null and g.gs.get_flag("shrine_supplied")
	if not _supply_taken:
		var node := add_interactable(
			Vector2(13 * TILE, 7 * TILE + 40),
			"shrine_supply", "[E] 查看油布包", Color(0.78, 0.66, 0.36), "box")
		node.set_meta("kind", "supply")

	# 回村（南边）
	add_area_trigger(
		Rect2(Vector2(11 * TILE, 13.6 * TILE), Vector2(5 * TILE, 1.4 * TILE)),
		_go_village)


func _interact(n: Node) -> void:
	if String(n.get_meta("kind", "")) == "supply":
		# 走对话，物品由 give_item 动作发放
		start_dialogue("shrine_supply", Callable(self, "_on_supply_taken"))
		return
	super._interact(n)


func _on_supply_taken() -> void:
	_supply_taken = true
	for c in get_children():
		if c.has_meta("dialogue_id") and String(c.get_meta("dialogue_id")) == "shrine_supply":
			c.queue_free()


func _go_village() -> void:
	if _transitioning:
		return
	var g := get_node_or_null("/root/Game")
	if g == null:
		return
	# 序章还没在村里出现过 → 第一次进村
	_transitioning = true
	g.goto_scene_key("village", "shrine")


func _ready() -> void:
	super._ready()
	# 序章：如果还没醒过，播完 intro_shrine 再放行
	var g := get_node_or_null("/root/Game")
	if g == null or g.gs == null:
		return
	if not g.gs.get_flag("awakened"):
		await get_tree().create_timer(0.6).timeout
		start_dialogue("intro_shrine")
