extends "res://scripts/world/world_base.gd"
## 村长家·室内。门口按 E 进入/离开。

const InteriorGround = preload("res://scripts/world/interior_ground.gd")

const MAP_W := 24
const MAP_H := 14


func _default_ground() -> String:
	return "wood"


func scene_key() -> String:
	return "liubo_home"


func _scene_display_name() -> String:
	return "村长家"


func _configure_map() -> void:
	map_w = MAP_W
	map_h = MAP_H
	world_seed = 23
	default_spawn = "entrance"
	spawns = {
		"entrance": Vector2(12 * TILE, 12.6 * TILE),
	}


func _build_ground() -> void:
	ground = InteriorGround.new()
	ground.name = "Ground"
	ground.configure(map_w, map_h, "wood", world_seed)
	ground.set_room("res://assets/deco/floor_liubo.png", 12.0 * TILE)
	_build_world(ground)
	add_child(ground)


func _build_world(g: Node2D) -> void:
	# 书柜靠墙
	g.add_prop("shelf_book", Vector2(5 * TILE, 4 * TILE), 1.0, Vector2(100, 34))
	g.add_prop("shelf_book", Vector2(8 * TILE, 4 * TILE), 1.0, Vector2(100, 34))

	# 长案 + 矮桌 + 凳
	g.add_prop("counter", Vector2(17.5 * TILE, 5 * TILE), 1.0, Vector2(180, 50))
	g.add_prop("table_low", Vector2(13 * TILE, 7.5 * TILE), 1.0, Vector2(96, 40))
	g.add_prop("stool", Vector2(11.6 * TILE, 8.2 * TILE), 1.0)
	g.add_prop("stool", Vector2(14.4 * TILE, 8.2 * TILE), 1.0)

	# 杂物
	g.add_prop("barrel", Vector2(3.2 * TILE, 4.1 * TILE), 1.0, Vector2(24, 14))
	g.add_prop("crate", Vector2(20.7 * TILE, 12.3 * TILE), 1.0, Vector2(26, 16))
	g.add_prop("jar_herb", Vector2(16.4 * TILE, 5.6 * TILE), 0.9)

	# 灯笼
	g.add_prop("lantern", Vector2(10.2 * TILE, 12.9 * TILE), 0.8, Vector2(22, 14))
	g.add_prop("lantern", Vector2(13.8 * TILE, 12.9 * TILE), 0.8, Vector2(22, 14))
	g.add_prop("lantern", Vector2(3.2 * TILE, 3.4 * TILE), 0.8, Vector2(22, 14))


func _build_extras() -> void:
	add_interactable(Vector2(17.5 * TILE, 5.8 * TILE), "liubo_scroll", "[E] 查看旧纸",
			Color(0.8, 0.7, 0.4), "box")
	add_interactable(Vector2(12 * TILE, 13.3 * TILE), "", "[E] 出门",
			Color(0.8, 0.7, 0.4), "door", "village", "liubo_door")
