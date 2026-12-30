extends "res://scripts/world/world_base.gd"
## 梧桐客栈·室内。门口按 E 进入/离开，见 village.gd 的门口交互。
## 房间图由 tools/art/gen_interior.py 生成（1536×896 = 24×14 格）。

const InteriorGround = preload("res://scripts/world/interior_ground.gd")

const MAP_W := 24
const MAP_H := 14


func _default_ground() -> String:
	return "wood"


func scene_key() -> String:
	return "inn_interior"


func _scene_display_name() -> String:
	return "梧桐客栈"


func _configure_map() -> void:
	map_w = MAP_W
	map_h = MAP_H
	world_seed = 9
	default_spawn = "entrance"
	spawns = {
		"entrance": Vector2(12 * TILE, 12.6 * TILE),
	}


func _build_ground() -> void:
	ground = InteriorGround.new()
	ground.name = "Ground"
	ground.configure(map_w, map_h, "wood", world_seed)
	ground.set_room("res://assets/deco/floor_inn.png", 12.0 * TILE)
	_build_world(ground)
	add_child(ground)


func _build_world(g: Node2D) -> void:
	# 柜台（小二站在后面）
	g.add_prop("counter", Vector2(19 * TILE, 5 * TILE), 1.0, Vector2(180, 50))

	# 两张矮桌 + 板凳
	for ty in [7, 11]:
		g.add_prop("table_low", Vector2(7 * TILE, ty * TILE), 1.0, Vector2(96, 40))
		g.add_prop("stool", Vector2(5.6 * TILE, (ty + 0.8) * TILE), 1.0)
		g.add_prop("stool", Vector2(8.4 * TILE, (ty + 0.8) * TILE), 1.0)
		g.add_prop("stool", Vector2(5.6 * TILE, (ty - 0.9) * TILE), 1.0)

	# 墙边杂物
	g.add_prop("barrel", Vector2(3.2 * TILE, 3.9 * TILE), 1.0, Vector2(24, 14))
	g.add_prop("barrel", Vector2(3.2 * TILE, 5.0 * TILE), 1.0, Vector2(24, 14))
	g.add_prop("crate", Vector2(3.4 * TILE, 12.3 * TILE), 1.0, Vector2(26, 16))
	g.add_prop("crate", Vector2(4.6 * TILE, 12.5 * TILE), 0.9, Vector2(24, 14))

	# 灯笼（门口两侧 + 柜台旁）
	g.add_prop("lantern", Vector2(10.2 * TILE, 12.9 * TILE), 0.8, Vector2(22, 14))
	g.add_prop("lantern", Vector2(13.8 * TILE, 12.9 * TILE), 0.8, Vector2(22, 14))
	g.add_prop("lantern", Vector2(21.2 * TILE, 3.4 * TILE), 0.8, Vector2(22, 14))


func _build_extras() -> void:
	add_interactable(Vector2(12 * TILE, 13.3 * TILE), "", "[E] 出门",
			Color(0.8, 0.7, 0.4), "door", "village", "inn_door")
