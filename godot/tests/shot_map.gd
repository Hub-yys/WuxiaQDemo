extends SceneTree
## =====================================================================
##  地图总览 / 定点截图工具（开发期辅助）
##  用法:
##    godot --path <proj> --resolution 1280x720 \
##          --script res://tests/shot_map.gd -- <scene_key> <out.png> <mode> [args]
##
##  mode:
##    map                 固定相机俯瞰整张地图（关掉后期处理/提示条）
##    cam <x> <y> [zoom]  固定相机看世界坐标 (x,y)，默认 zoom=0.8（游戏内视野）
##
##  场景入场时会按存档 flag 播剧情对话，这里先把 awakened 置位，
##  保证截图永远是"安静的村子"。
## =====================================================================

const SCENES := {
	"village": "res://scenes/village/Village.tscn",
	"forest": "res://scenes/village/Forest.tscn",
	"shrine": "res://scenes/village/Shrine.tscn",
}


func _init() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() < 3:
		print("[MAPSHOT] 用法: <scene_key> <out.png> <map|cam> [x y zoom]")
		quit(1)
		return
	var key := String(args[0])
	var out_path := String(args[1])
	var mode := String(args[2])

	var waited := 0
	while get_root() == null or get_root().get_node_or_null("Game") == null:
		await process_frame
		waited += 1
		if waited > 300:
			print("[MAPSHOT] ERROR: Game autoload never appeared")
			quit(1)
			return

	var game := get_root().get_node("Game")
	if game.gs != null:
		game.gs.set_flag("awakened", true)

	var path := String(SCENES.get(key, ""))
	if path == "" or not ResourceLoader.exists(path):
		print("[MAPSHOT] ERROR: unknown scene key: ", key)
		quit(1)
		return

	var node: Node = (load(path) as PackedScene).instantiate()
	get_root().add_child(node)

	for i in 12:
		await process_frame

	# 关掉后期处理与底部提示条，截图只留世界本身
	var postfx := get_root().get_node_or_null("Game/PostFX")
	if postfx != null and postfx.has_method("set_enabled"):
		postfx.call("set_enabled", false)
	var wui := node.get_node_or_null("WorldUI")
	if wui != null:
		wui.visible = false

	# 玩家自带跟随相机，截图要固定机位
	var player: Node2D = node.get("player")
	if player != null and is_instance_valid(player):
		var pc: Camera2D = player.get("camera")
		if pc != null:
			pc.enabled = false
		player.visible = false

	var map_px := Vector2(2560, 1920)
	if node.has_method("get_map_pixel_size"):
		map_px = node.call("get_map_pixel_size")

	var cam := Camera2D.new()
	cam.anchor_mode = Camera2D.ANCHOR_MODE_DRAG_CENTER
	if mode == "map":
		cam.position = map_px * 0.5
		var vp := get_root().get_visible_rect().size
		cam.zoom = Vector2(minf(vp.x / map_px.x, vp.y / map_px.y), minf(vp.x / map_px.x, vp.y / map_px.y))
	else:
		var cx := float(args[3]) if args.size() > 3 else map_px.x * 0.5
		var cy := float(args[4]) if args.size() > 4 else map_px.y * 0.5
		var cz := float(args[5]) if args.size() > 5 else 0.8
		cam.position = Vector2(cx, cy)
		cam.zoom = Vector2(cz, cz)
	node.add_child(cam)
	cam.make_current()

	for i in 20:
		await process_frame

	var img := get_root().get_texture().get_image()
	if img == null:
		print("[MAPSHOT] ERROR: no image")
		quit(1)
		return
	var err := img.save_png(out_path)
	print("[MAPSHOT] %s %s -> %s err=%d size=(%d, %d) zoom=%.3f" % [
		key, mode, out_path, err, img.get_width(), img.get_height(), cam.zoom.x])
	quit(0 if err == OK else 1)
