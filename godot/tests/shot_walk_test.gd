extends SceneTree
## =====================================================================
##  WalkTest 截图：连续抓 N 张，用来判断「游戏里看起来像不像在走路」。
##
##  用法:
##    godot --path godot --resolution 1600x900 \
##          --script tests/shot_walk_test.gd -- <outdir> [frames] [interval_ms]
## =====================================================================

func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var outdir := "D:/AI WorkSpace/DeepseekSpace/WuxiaQDemo/_walkgame"
	var n := 6
	var gap := 110
	if args.size() >= 1:
		outdir = args[0]
	if args.size() >= 2:
		n = int(args[1])
	if args.size() >= 3:
		gap = int(args[2])
	DirAccess.make_dir_recursive_absolute(outdir)

	await _wait(0.3)
	var ps: PackedScene = load("res://scenes/WalkTest.tscn")
	if ps == null:
		push_error("WalkTest.tscn missing")
		quit(1)
		return
	var scene: Node = ps.instantiate()
	root.add_child(scene)
	await _wait(0.8)

	var spr: AnimatedSprite2D = scene.get_node_or_null("Sprite")
	if spr == null:
		push_error("no sprite")
		quit(1)
		return
	print("anim=%s frames=%d fps=%.1f scale=%.2f" % [
		spr.animation,
		spr.sprite_frames.get_frame_count(spr.animation),
		spr.sprite_frames.get_animation_speed(spr.animation),
		spr.scale.y])

	var seen := {}
	for i in range(n):
		var img := root.get_texture().get_image()
		var p := "%s/w%02d.png" % [outdir, i]
		img.save_png(p)
		seen[spr.frame] = true
		print("[SHOT] %d frame=%d -> %s" % [i, spr.frame, p])
		var t := 0.0
		while t < gap / 1000.0:
			await process_frame
			t += 0.016
	print("SUMMARY distinct_frames=%d over %d shots" % [seen.size(), n])
	quit(0)


func _wait(sec: float) -> void:
	var t := 0.0
	while t < sec:
		await process_frame
		t += 0.016
