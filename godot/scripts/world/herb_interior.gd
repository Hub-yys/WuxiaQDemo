extends "res://scripts/world/world_base.gd"
## 药庐·室内。门口按 E 进入/离开。

const InteriorGround = preload("res://scripts/world/interior_ground.gd")

const MAP_W := 24
const MAP_H := 14


func _default_ground() -> String:
	return "wood"


func scene_key() -> String:
	return "herb_interior"


func _scene_display_name() -> String:
	return "药庐"


func _configure_map() -> void:
	map_w = MAP_W
	map_h = MAP_H
	world_seed = 17
	default_spawn = "entrance"
	spawns = {
		"entrance": Vector2(12 * TILE, 12.6 * TILE),
	}


func _build_ground() -> void:
	ground = InteriorGround.new()
	ground.name = "Ground"
	ground.configure(map_w, map_h, "wood", world_seed)
	ground.set_room("res://assets/deco/floor_herb.png", 12.0 * TILE)
	_build_world(ground)
	add_child(ground)


func _build_world(g: Node2D) -> void:
	# 药柜靠墙
	g.add_prop("shelf_herb", Vector2(5 * TILE, 4 * TILE), 1.0, Vector2(110, 36))
	g.add_prop("shelf_herb", Vector2(8 * TILE, 4 * TILE), 1.0, Vector2(110, 36))

	# 药罐 / 晾药
	g.add_prop("jar_herb", Vector2(4.3 * TILE, 5.5 * TILE), 1.0)
	g.add_prop("jar_herb", Vector2(4.5 * TILE, 6.4 * TILE), 0.95)
	g.add_prop("jar_herb", Vector2(10.6 * TILE, 4.9 * TILE), 1.0)
	g.add_prop("tuft_1", Vector2(17.4 * TILE, 5.2 * TILE), 1.0)
	g.add_prop("tuft_3", Vector2(18.6 * TILE, 5.8 * TILE), 0.95)
	g.add_prop("tuft_2", Vector2(6.6 * TILE, 9.4 * TILE), 0.9)

	# 问诊矮桌 + 凳
	g.add_prop("table_low", Vector2(14 * TILE, 7 * TILE), 1.0, Vector2(96, 40))
	g.add_prop("stool", Vector2(15.6 * TILE, 7.7 * TILE), 1.0)

	# 杂物
	g.add_prop("barrel", Vector2(20.8 * TILE, 4.2 * TILE), 1.0, Vector2(24, 14))
	g.add_prop("crate", Vector2(3.3 * TILE, 12.3 * TILE), 1.0, Vector2(26, 16))
	g.add_prop("barrel", Vector2(20.9 * TILE, 12.4 * TILE), 0.95, Vector2(24, 14))

	# 灯笼
	g.add_prop("lantern", Vector2(10.2 * TILE, 12.9 * TILE), 0.8, Vector2(22, 14))
	g.add_prop("lantern", Vector2(13.8 * TILE, 12.9 * TILE), 0.8, Vector2(22, 14))
	g.add_prop("lantern", Vector2(3.2 * TILE, 3.4 * TILE), 0.8, Vector2(22, 14))


func _build_extras() -> void:
	add_interactable(Vector2(12 * TILE, 13.3 * TILE), "", "[E] 出门",
			Color(0.8, 0.7, 0.4), "door", "village", "herb_door")
