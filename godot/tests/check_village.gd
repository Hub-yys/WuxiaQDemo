extends SceneTree
## =====================================================================
##  新手村连通性自检（开发期辅助）
##  用法:
##    godot --path <proj> --headless --script res://tests/check_village.gd
##
##  做三件事：
##    1) 每个出生点 / NPC 站位不能卡在碰撞体里
##    2) 从 start 出发，用 16px 网格 + 圆形碰撞查询做 BFS，
##       确认每个门口交互点、破庙触发区、树林触发区都走得到
##    3) 打印地图边界 / 水塘 / 牌坊立柱的阻挡是否生效
## =====================================================================

const SCENE := "res://scenes/village/Village.tscn"
const STEP := 16.0
const BODY_R := 16.0
const FOOT := 34.0        # 玩家碰撞体在节点下方多少像素
const REACH := 78.0       # 交互半径（world_base._process）


func _init() -> void:
	var waited := 0
	while get_root() == null or get_root().get_node_or_null("Game") == null:
		await process_frame
		waited += 1
		if waited > 300:
			print("[CHECK] ERROR: Game autoload never appeared")
			quit(1)
			return

	var game := get_root().get_node("Game")
	if game.gs != null:
		game.gs.set_flag("awakened", true)

	var node: Node = (load(SCENE) as PackedScene).instantiate()
	get_root().add_child(node)
	for i in 20:
		await physics_frame

	var player: Node2D = node.get("player")
	if player != null:
		player.collision_layer = 0      # 探测时不要把自己算进去

	var space: PhysicsDirectSpaceState2D = node.get_world_2d().direct_space_state
	var map_px: Vector2 = node.call("get_map_pixel_size")

	var shape := CircleShape2D.new()
	shape.radius = BODY_R
	var params := PhysicsShapeQueryParameters2D.new()
	params.shape = shape
	params.collision_mask = 1

	var cols := int(map_px.x / STEP)
	var rows := int(map_px.y / STEP)
	var free := PackedByteArray()
	free.resize(cols * rows)
	for gy in rows:
		for gx in cols:
			params.transform = Transform2D(0.0, Vector2(gx * STEP + STEP * 0.5,
					gy * STEP + STEP * 0.5 + FOOT))
			free[gy * cols + gx] = 0 if space.intersect_shape(params, 1).is_empty() else 1

	var fails := 0

	# ---- 1) 出生点 ----
	var spawns: Dictionary = node.get("spawns")
	for k in spawns.keys():
		var p: Vector2 = spawns[k]
		params.transform = Transform2D(0.0, p + Vector2(0, FOOT))
		var hit: bool = not space.intersect_shape(params, 1).is_empty()
		if hit:
			fails += 1
		print("[CHECK] 出生点 %-11s %s %s" % [k, str(p), "❌ 卡在碰撞体里" if hit else "ok"])

	# ---- 2) NPC 站位 ----
	var npcs: Dictionary = node.get("npcs")
	for nid in npcs.keys():
		var n: Node2D = npcs[nid]
		var c := CircleShape2D.new()
		c.radius = 18.0
		var q := PhysicsShapeQueryParameters2D.new()
		q.shape = c
		q.collision_mask = 1
		q.transform = Transform2D(0.0, n.position + Vector2(0, 26))
		for ch in n.get_children():
			if ch is StaticBody2D:
				q.exclude = [ch.get_rid()]
		var hit2: bool = not space.intersect_shape(q, 1).is_empty()
		if hit2:
			fails += 1
		print("[CHECK] NPC %-10s %s %s" % [nid, str(n.position), "❌ 卡在碰撞体里" if hit2 else "ok"])

	# ---- 3) 连通性 BFS ----
	var start: Vector2 = spawns.get("start", Vector2.ZERO)
	var start_cell := _cell_of(start, cols, rows)
	var dist := PackedInt32Array()
	dist.resize(cols * rows)
	dist.fill(-1)
	var queue: Array[int] = []
	if free[start_cell] == 0:
		dist[start_cell] = 0
		queue.append(start_cell)
	var head := 0
	while head < queue.size():
		var cur := queue[head]
		head += 1
		var cx := cur % cols
		var cy := cur / cols
		for d in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
			var nx: int = cx + d.x
			var ny: int = cy + d.y
			if nx < 0 or ny < 0 or nx >= cols or ny >= rows:
				continue
			var ni := ny * cols + nx
			if dist[ni] != -1 or free[ni] == 1:
				continue
			dist[ni] = dist[cur] + 1
			queue.append(ni)

	var reached := 0
	var total := cols * rows
	for i in total:
		if free[i] == 0 and dist[i] != -1:
			reached += 1
	var free_n := 0
	for i in total:
		if free[i] == 0:
			free_n += 1
	print("[CHECK] 可行走格 %d / 其中从 start 可达 %d（%.1f%%）" % [
			free_n, reached, 100.0 * float(reached) / maxf(1.0, float(free_n))])

	# ---- 4) 交互点 / 触发区可达 ----
	for it in get_root().get_tree().get_nodes_in_group("interactable"):
		var door := String(it.get_meta("door_scene", ""))
		var dlg := String(it.get_meta("dialogue_id", ""))
		var label := door if door != "" else dlg
		var ok := _reachable_near(it.position, dist, cols, rows)
		if not ok:
			fails += 1
		print("[CHECK] 交互点 %-14s %s %s" % [label, str(it.position),
				"❌ 走不到" if not ok else "ok"])

	var triggers := {
		"破庙触发区": Rect2(Vector2(3.0 * 64.0, 8.0 * 64.0), Vector2(4 * 64.0, 64.0)),
		"树林触发区": Rect2(Vector2(14.0 * 64.0, 0.0), Vector2(13 * 64.0, 1.6 * 64.0)),
	}
	for tk in triggers.keys():
		var r: Rect2 = triggers[tk]
		var ok2 := _reachable_in(r, dist, cols, rows)
		if not ok2:
			fails += 1
		print("[CHECK] %s %s" % [tk, "❌ 走不到" if not ok2 else "ok"])

	# ---- 5) 边界 / 水塘 / 牌坊 ----
	var probes := {
		"地图上边界": Vector2(1280, 10),
		"地图下边界": Vector2(1280, 1900),
		"地图左边界": Vector2(10, 900),
		"地图右边界": Vector2(2550, 900),
		"水塘中心": Vector2(8.5 * 64.0, 25.0 * 64.0),
		"牌坊左柱": Vector2(20.5 * 64.0 - 89.0, 27.0 * 64.0 - 20.0),
		"牌坊右柱": Vector2(20.5 * 64.0 + 91.0, 27.0 * 64.0 - 20.0),
		"牌坊门洞": Vector2(20.5 * 64.0, 27.0 * 64.0 - 20.0),
	}
	for pk in probes.keys():
		params.transform = Transform2D(0.0, probes[pk] + Vector2(0, FOOT))
		var blocked: bool = not space.intersect_shape(params, 1).is_empty()
		var expect_blocked: bool = pk != "牌坊门洞"
		var good: bool = blocked == expect_blocked
		if not good:
			fails += 1
		print("[CHECK] %-8s %s %s" % [pk, "被挡" if blocked else "可通行",
				"ok" if good else "❌ 与预期不符"])

	print("[CHECK] ===== %s（失败 %d 项）=====" % ["全部通过" if fails == 0 else "有问题", fails])
	quit(0 if fails == 0 else 1)


func _cell_of(p: Vector2, cols: int, rows: int) -> int:
	var gx := clampi(int(p.x / STEP), 0, cols - 1)
	var gy := clampi(int(p.y / STEP), 0, rows - 1)
	return gy * cols + gx


func _reachable_near(p: Vector2, dist: PackedInt32Array, cols: int, rows: int) -> bool:
	var r := int(ceil(REACH / STEP)) + 1
	var cx := int(p.x / STEP)
	var cy := int(p.y / STEP)
	for dy in range(-r, r + 1):
		for dx in range(-r, r + 1):
			var nx := cx + dx
			var ny := cy + dy
			if nx < 0 or ny < 0 or nx >= cols or ny >= rows:
				continue
			var i := ny * cols + nx
			if dist[i] == -1:
				continue
			var wp := Vector2(nx * STEP + STEP * 0.5, ny * STEP + STEP * 0.5)
			if wp.distance_to(p) <= REACH - 4.0:
				return true
	return false


func _reachable_in(r: Rect2, dist: PackedInt32Array, cols: int, rows: int) -> bool:
	var x0 := int(r.position.x / STEP)
	var x1 := int((r.position.x + r.size.x) / STEP)
	var y0 := int(r.position.y / STEP)
	var y1 := int((r.position.y + r.size.y) / STEP)
	for ny in range(maxi(0, y0), mini(rows, y1 + 1)):
		for nx in range(maxi(0, x0), mini(cols, x1 + 1)):
			if dist[ny * cols + nx] != -1:
				return true
	return false
