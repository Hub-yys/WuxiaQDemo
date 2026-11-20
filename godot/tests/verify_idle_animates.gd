extends SceneTree
## =====================================================================
##  验证待机动画在**无输入**状态下真的会动。
##
##  前面踩过的坑：`_process` 在无输入时对 sprite 做 pause() + frame=0，
##  导致 idle 永远停在第 0 帧 —— 看起来就是静态图。
##  这个脚本不注入任何按键，只观察：
##    1. sprite.frame 是否在 0/1 之间切换
##    2. 连续截图的像素是否变化
##
##  用法:
##    godot --path godot --resolution 1600x900 \
##          --script tests/verify_idle_animates.gd -- <outdir>
## =====================================================================

func _init() -> void:
	var outdir := "D:/AI WorkSpace/DeepseekSpace/WuxiaQDemo/_idle_seq"
	var args := OS.get_cmdline_user_args()
	if args.size() >= 1:
		outdir = args[0]
	DirAccess.make_dir_recursive_absolute(outdir)

	await _wait(0.25)
	var ps: PackedScene = load("res://scenes/SpriteTest.tscn")
	var scene: Node = ps.instantiate()
	root.add_child(scene)
	await _wait(0.8)          # 让 idle 起来

	var spr: AnimatedSprite2D = scene.get_node_or_null("Player/Sprite")
	if spr == null:
		push_error("no sprite")
		quit(1)
		return

	print("idle test: anim=%s frames=%d speed=%.1f playing=%s" % [
		spr.animation,
		spr.sprite_frames.get_frame_count(spr.animation),
		spr.sprite_frames.get_animation_speed(spr.animation),
		str(spr.is_playing())])

	#   ★ 不注入任何输入，只观察
	var seen := {}
	var shots := []
	for i in range(6):
		var img := root.get_texture().get_image()
		var p := "%s/idle_%d.png" % [outdir, i]
		img.save_png(p)
		shots.append(p)
		seen[spr.frame] = true
		print("  sample %d  frame=%d  playing=%s" % [i, spr.frame, str(spr.is_playing())])
		var t := 0.0
		while t < 0.15:            # 3.5fps -> 每帧约 0.29s，0.15 能跨帧
			await process_frame
			t += 0.016

	var distinct: int = seen.size()
	var verdict := "PASS" if distinct >= 2 else "FAIL"
	print("SUMMARY distinct_frames=%d -> %s" % [distinct, verdict])
	print("IDLE_ANIM_VERDICT=%s" % verdict)
	quit(0 if verdict == "PASS" else 1)


func _wait(sec: float) -> void:
	var t := 0.0
	while t < sec:
		await process_frame
		t += 0.016
