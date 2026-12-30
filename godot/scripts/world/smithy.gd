extends "res://scripts/world/world_base.gd"
## 铁匠铺·室内。门口按 E 进入/离开。

const InteriorGround = preload("res://scripts/world/interior_ground.gd")

const MAP_W := 24
const MAP_H := 14


func _default_ground() -> String:
	return "wood"


func scene_key() -> String:
	return "smithy"


func _scene_display_name() -> String:
	return "铁匠铺"


func _configure_map() -> void:
	map_w = MAP_W
	map_h = MAP_H
	world_seed = 29
	default_spawn = "entrance"
	spawns = {
		"entrance": Vector2(12 * TILE, 12.6 * TILE),
	}


func _build_ground() -> void:
	ground = InteriorGround.new()
	ground.name = "Ground"
	ground.configure(map_w, map_h, "wood", world_seed)
	ground.set_room("res://assets/deco/floor_smith.png", 12.0 * TILE)
	_build_world(ground)
	add_child(ground)


func _build_world(g: Node2D) -> void:
	# 炉子（右后）+ 铁砧（中右）+ 兵器架（左）
	g.add_prop("forge", Vector2(20 * TILE, 4.4 * TILE), 1.0, Vector2(150, 50))
	g.add_prop("anvil", Vector2(16 * TILE, 7.2 * TILE), 1.0, Vector2(60, 26))
	g.add_prop("rack", Vector2(4 * TILE, 4.4 * TILE), 1.0, Vector2(100, 28))

	# 矿石 / 料
	g.add_prop("rock_small_1", Vector2(19.2 * TILE, 9.2 * TILE), 1.0, Vector2(30, 16))
	g.add_prop("rock_small_1", Vector2(21.4 * TILE, 8.6 * TILE), 0.9, Vector2(28, 14))
	g.add_prop("pebbles", Vector2(17.8 * TILE, 9.8 * TILE), 1.0)
	g.add_prop("haystack", Vector2(3.2 * TILE, 10.8 * TILE), 0.9, Vector2(34, 18))
	g.add_prop("barrel", Vector2(3.2 * TILE, 6.0 * TILE), 1.0, Vector2(24, 14))
	g.add_prop("crate", Vector2(21.0 * TILE, 12.3 * TILE), 1.0, Vector2(26, 16))
	g.add_prop("table_low", Vector2(9 * TILE, 10.5 * TILE), 1.0, Vector2(96, 40))

	# 灯笼
	g.add_prop("lantern", Vector2(10.2 * TILE, 12.9 * TILE), 0.8, Vector2(22, 14))
	g.add_prop("lantern", Vector2(13.8 * TILE, 12.9 * TILE), 0.8, Vector2(22, 14))
	g.add_prop("lantern", Vector2(3.2 * TILE, 3.4 * TILE), 0.8, Vector2(22, 14))


func _build_extras() -> void:
	add_interactable(Vector2(4 * TILE, 5.2 * TILE), "smith_rack", "[E] 查看兵器架",
			Color(0.8, 0.7, 0.4), "box")
	add_interactable(Vector2(12 * TILE, 13.3 * TILE), "", "[E] 出门",
			Color(0.8, 0.7, 0.4), "door", "village", "smith_door")
