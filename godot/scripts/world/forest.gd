extends "res://scripts/world/world_base.gd"
## 村后树林：采集止血草 ×3、找回芦花鸡 ×3、山贼斥候遭遇战、野狗。
## 采集点/鸡/遭遇区 进入即消失或触发，离开再回来会按任务状态重建。
## 注意：TILE / _transitioning 等成员已在 world_base.gd 定义，子类不能重复声明。

const MAP_W := 34
const MAP_H := 26

# 采集点（像素坐标）：止血草 ×3
const HERB_SPOTS := [
	Vector2(7 * TILE, 8 * TILE),
	Vector2(14 * TILE, 17 * TILE),
	Vector2(26 * TILE, 11 * TILE),
]
# 芦花鸡位置
const CHICKEN_SPOTS := [
	Vector2(10 * TILE, 20 * TILE),
	Vector2(20 * TILE, 5 * TILE),
	Vector2(29 * TILE, 19 * TILE),
]

var _herbs_taken: Array = []
var _chickens_found: Array = []
var _encounter_done := false


func _default_ground() -> String:
	return "grass"


func scene_key() -> String:
	return "forest"


func _scene_display_name() -> String:
	return "村后树林"


func _configure_map() -> void:
	map_w = MAP_W
	map_h = MAP_H
	world_seed = 77123
	spawns = {
		"start": Vector2(17 * TILE, 23 * TILE),
		"from_village": Vector2(17 * TILE, 2 * TILE),
		"from_shrine": Vector2(6 * TILE, 2 * TILE),
	}


func _build_world(g: Node2D) -> void:
	g.configure(MAP_W, MAP_H, "grass_dark", world_seed)

	# 主林道：南北蜿蜒
	# 旧写法每行只铺 x / x+1 两格，sin 每格跳一下就成了锯齿台阶。
	# 现在：① 先算整条 x 曲线并做 5 点滑动平均（削掉锯齿）
	#       ② 宽 3 格（左右各多铺一格）
	#       ③ 再按列补齐，让斜向过渡处不留缺口
	var lane := []
	for y in MAP_H:
		lane.append(17.0 + sin(float(y) * 0.30) * 3.4 + sin(float(y) * 0.11 + 1.7) * 1.6)
	for _pass in 2:
		var sm := lane.duplicate()
		for y in range(2, MAP_H - 2):
			sm[y] = (lane[y - 2] + lane[y - 1] * 2.0 + lane[y] * 3.0 + lane[y + 1] * 2.0 + lane[y + 2]) / 9.0
		lane = sm
	var prev_x := -1
	for y in MAP_H:
		var x := int(round(lane[y]))
		for dx in range(-1, 2):
			var xx := x + dx
			if xx >= 0 and xx < MAP_W:
				g.overrides[Vector2i(xx, y)] = "dirt"
		# 相邻两行横向跨度大时，中间补格避免断口
		if prev_x >= 0:
			var lo := mini(prev_x, x) - 1
			var hi := maxi(prev_x, x) + 1
			for xx in range(maxi(lo, 0), mini(hi, MAP_W - 1) + 1):
				g.overrides[Vector2i(xx, y)] = "dirt"
		prev_x = x

	# 东侧灌木丛（更暗，鸡爱躲）
	for y in range(16, 24):
		for x in range(24, 32):
			if (x + y) % 3 == 0:
				g.overrides[Vector2i(x, y)] = "grass_dark"

	# 一条小溪（西北）
	for y in range(3, 16):
		for x in range(2, 5):
			g.overrides[Vector2i(x, y)] = "water_%d" % ((x + y) % 3)

	# 边界
	for x in MAP_W:
		g.overrides[Vector2i(x, 0)] = "grass_dark"
		g.overrides[Vector2i(x, MAP_H - 1)] = "grass_dark"
	for y in MAP_H:
		g.overrides[Vector2i(0, y)] = "grass_dark"
		g.overrides[Vector2i(MAP_W - 1, y)] = "grass_dark"

	# 密林：沿边界与内部成片摆树
	var rng := RandomNumberGenerator.new()
	rng.seed = 424242
	for i in 90:
		var tx := rng.randi_range(1, MAP_W - 2)
		var ty := rng.randi_range(1, MAP_H - 2)
		# 别挡住主路
		var road_x := 17 + int(sin(float(ty) * 0.42) * 3.0)
		if absi(tx - road_x) <= 2:
			continue
		# 别挡在采集点/鸡旁边
		var px := Vector2(tx * TILE + 32, ty * TILE + 32)
		var blocked := false
		for s in HERB_SPOTS + CHICKEN_SPOTS:
			if px.distance_to(s) < 90.0:
				blocked = true
				break
		if blocked:
			continue
		if px.distance_to(spawns.get("from_village", Vector2.ZERO)) < 140.0:
			continue
		var sc := rng.randf_range(0.8, 1.25)
		g.add_prop("tree", Vector2(tx * TILE, ty * TILE), sc, Vector2(38, 26) * sc)

	# 几块石头（注意：不能用 "stone" —— 那是 assets/tiles/stone.png，
	# 一张 128×128 的地板石板纹样，摆在地上会变成一块灰色方格）
	for p in [Vector2(21 * TILE, 14 * TILE), Vector2(12 * TILE, 12 * TILE), Vector2(25 * TILE, 22 * TILE)]:
		g.add_prop("rock_big_1", p, 0.55, Vector2(58, 26))

	# 界石（村界）
	g.add_prop("rock_small_1", Vector2(17 * TILE, 21 * TILE), 0.85, Vector2(46, 22))


func _build_extras() -> void:
	super._build_extras()

	_build_herbs()
	_build_chickens()
	_build_encounter()

	# 回村触发区（南边）
	add_area_trigger(
		Rect2(Vector2(12 * TILE, 24 * TILE), Vector2(12 * TILE, 1.5 * TILE)),
		_back_to_village)


# ---------------------------------------------------------------------
func _build_herbs() -> void:
	for i in HERB_SPOTS.size():
		var pos: Vector2 = HERB_SPOTS[i]
		var node := add_interactable(pos, "", "[E] 采止血草",
				Color(0.45, 0.72, 0.42), "glow")
		node.set_meta("herb_index", i)
		node.set_meta("kind", "herb")


func _build_chickens() -> void:
	for i in CHICKEN_SPOTS.size():
		var pos: Vector2 = CHICKEN_SPOTS[i]
		var node := add_interactable(pos, "", "[E] 抓住芦花鸡",
				Color(0.88, 0.76, 0.44), "box")
		node.set_meta("chicken_index", i)
		node.set_meta("kind", "chicken")


# ---------------------------------------------------------------------
#  覆写交互：处理采集点 / 鸡
# ---------------------------------------------------------------------
func _interact(n: Node) -> void:
	var kind := String(n.get_meta("kind", ""))
	match kind:
		"herb":
			_pick_herb(n)
			return
		"chicken":
			_pick_chicken(n)
			return
	super._interact(n)


func _pick_herb(n: Node) -> void:
	var g := get_node_or_null("/root/Game")
	if g == null:
		return
	var idx := int(n.get_meta("herb_index", -1))
	if _herbs_taken.has(idx):
		return
	_herbs_taken.append(idx)
	g.gs.add_item("zhixuecao", 1)
	g.report_event("collect", "zhixuecao", 1)
	var it: Dictionary = g.db.get_item("zhixuecao") if g.db != null else {}
	g.toast("采得 %s ×1" % String(it.get("name", "止血草")))

	# 采集动画：向上飘 + 缩小消失
	var tw := create_tween()
	tw.set_parallel(true)
	tw.tween_property(n, "position:y", n.position.y - 30.0, 0.4)
	tw.tween_property(n, "modulate:a", 0.0, 0.4)
	tw.chain().tween_callback(n.queue_free)

	# 检查药婆任务
	_check_herb_quest()


func _check_herb_quest() -> void:
	var g := get_node_or_null("/root/Game")
	if g == null or g.quests == null:
		return
	if g.quests.get_quest_state("side_herb") == "ready":
		g.toast("止血草已采齐，回去找药婆")


func _pick_chicken(n: Node) -> void:
	var g := get_node_or_null("/root/Game")
	if g == null:
		return
	var idx := int(n.get_meta("chicken_index", -1))
	if _chickens_found.has(idx):
		return
	_chickens_found.append(idx)
	g.gs.add_item("luhuaji", 1)
	g.report_event("collect", "luhuaji", 1)
	g.toast("抓到芦花鸡 ×1（%d/3）" % _chickens_found.size())

	var tw := create_tween()
	tw.set_parallel(true)
	tw.tween_property(n, "position:y", n.position.y - 30.0, 0.4)
	tw.tween_property(n, "modulate:a", 0.0, 0.4)
	tw.chain().tween_callback(n.queue_free)

	if _chickens_found.size() >= 3 and g.quests != null:
		if g.quests.get_quest_state("side_chicken") == "ready":
			g.toast("三只芦花鸡都找齐了，回去找孙嫂")


# ---------------------------------------------------------------------
#  山贼斥候遭遇
# ---------------------------------------------------------------------
func _build_encounter() -> void:
	var g := get_node_or_null("/root/Game")
	if g == null:
		return
	# 野狗区（东侧灌木）
	add_area_trigger(
		Rect2(Vector2(24 * TILE, 18 * TILE), Vector2(7 * TILE, 6 * TILE)),
		_trigger_dogs, true)

	# 山贼斥候区（北侧）
	add_area_trigger(
		Rect2(Vector2(12 * TILE, 4 * TILE), Vector2(10 * TILE, 5 * TILE)),
		_trigger_zhencha, true)


func _trigger_dogs() -> void:
	if _transitioning:
		return
	var g := get_node_or_null("/root/Game")
	if g == null:
		return
	if g.gs.get_flag("forest_dogs_done"):
		return
	# 实时战斗：敌人直接出现在林子里，原地开打。
	_start_encounter("chicken_dogs")


func _trigger_zhencha() -> void:
	if _transitioning:
		return
	var g := get_node_or_null("/root/Game")
	if g == null:
		return
	if g.gs.get_flag("forest_zhencha_done"):
		return
	# 实时战斗：同上，原地开打。
	_start_encounter("shanzei_zhencha")


func _back_to_village() -> void:
	if _transitioning:
		return
	var g := get_node_or_null("/root/Game")
	if g == null:
		return
	_transitioning = true
	g.goto_scene_key("village", "forest")


## 通用：启动一场实时遭遇战，胜利后由 Game 置位 flag 并上报任务
func _start_encounter(key: String) -> void:
	var g := get_node_or_null("/root/Game")
	if g == null:
		return
	var cfg: Dictionary = g.get_encounter_config(key)
	if cfg.is_empty():
		return
	var ids: Array = cfg.get("enemies", [])
	start_realtime_battle(ids, func(victory: bool, _result: Dictionary):
		_transitioning = false
		if victory:
			g.on_encounter_won(key)
		else:
			# 战败：不死，回村调息（和旧回合制的宽松处理一致）
			g.toast("你被打倒了……回村调息后再来。")
	)
