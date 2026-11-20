extends SceneTree
## =====================================================================
##  截图工具（开发期辅助）
##  用法:
##    godot --path <proj> --resolution 1280x720 \
##          --script res://tests/shot.gd -- <scene_key> <out.png> [delay]
##
##  scene_key: title / intro / village / forest / shrine / battle / chapter_end
##
##  注意：SceneTree._init() 早于 autoload 实例化，必须先等 /root/Game 就绪，
##        否则场景 _ready() 里取不到 Game，NPC/任务全都不生成。
## =====================================================================

const SCENES := {
	"title": "res://scenes/Title.tscn",
	"intro": "res://scenes/Intro.tscn",
	"village": "res://scenes/village/Village.tscn",
	"forest": "res://scenes/village/Forest.tscn",
	"shrine": "res://scenes/village/Shrine.tscn",
	"battle": "res://scenes/battle/Battle.tscn",
	"chapter_end": "res://scenes/ui/ChapterEnd.tscn",
	"questlog": "res://scenes/ui/QuestLog.tscn",
}


func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var key := "title"
	var out_path := "user://shot.png"
	var delay := 2.0
	if args.size() >= 1:
		key = String(args[0])
	if args.size() >= 2:
		out_path = String(args[1])
	if args.size() >= 3:
		delay = float(args[2])

	# 等 autoload 就绪
	var waited := 0
	while get_root() == null or get_root().get_node_or_null("Game") == null:
		await process_frame
		waited += 1
		if waited > 300:
			print("[SHOT] ERROR: Game autoload never appeared")
			quit(1)
			return

	var path := String(SCENES.get(key, ""))
	if path == "" or not ResourceLoader.exists(path):
		print("[SHOT] ERROR: unknown scene key: ", key)
		quit(1)
		return

	var ps: PackedScene = load(path)
	var node := ps.instantiate()

	# ── 任务日志是叠加在世界上的 UI，单独挂载只会得到一片黑 ──────────
	# quest_log.gd 的 _ready() 里是 `visible = false`（Tab 开关），
	# 所以必须：先挂一个真实场景当背景 → 再挂任务日志 → 显式打开。
	if key == "questlog":
		var world_ps: PackedScene = load("res://scenes/village/Village.tscn")
		if world_ps != null:
			var world := world_ps.instantiate()
			get_root().add_child(world)
			print("[SHOT] mounted backdrop res://scenes/village/Village.tscn")
			# 让背景场景先跑完 _ready()（NPC/任务/地面都建好）
			for i in range(8):
				await process_frame

	get_root().add_child(node)
	print("[SHOT] mounted ", path)

	# UI 面板类场景默认隐藏，截图时必须显式打开
	if key == "questlog" and node.has_method("open"):
		node.call("open")
		print("[SHOT] called questlog.open()")

	# 战斗场景等招式面板真正弹出
	if key == "battle":
		var bs = node.get("battle")
		if bs != null:
			var t := 0.0
			while t < 25.0 and not bs.is_waiting_player_input():
				await process_frame
				t += 1.0 / 60.0
			for i in range(20):
				await process_frame
			print("[SHOT] skill panel visible after %.1fs" % t)

	# 通用等待：按真实时间累计
	var elapsed := 0.0
	while elapsed < delay:
		await process_frame
		elapsed += 1.0 / 60.0

	var img := get_root().get_texture().get_image()
	if img == null:
		print("[SHOT] ERROR: no image")
		quit(1)
		return
	var err := img.save_png(out_path)
	print("[SHOT] %s -> %s err=%d size=(%d, %d)" % [
		key, out_path, err, img.get_width(), img.get_height()])
	quit(0 if err == OK else 1)
