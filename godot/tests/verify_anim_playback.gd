extends SceneTree
## =====================================================================
##  验证 AnimatedSprite2D 的帧是否真的在推进。
##
##  这一步是必需的：前面出现过「美术四帧不同，但实机手脚完全不动」，
##  说明问题在播放侧而不是美术侧。这个脚本打印播放头随时间的变化，
##  以及每帧关键区域的像素和 —— 数字变了才叫动画。
##
##  用法:
##    godot --path godot --headless --script tests/verify_anim_playback.gd
## =====================================================================

func _init() -> void:
	await _wait(0.2)
	var ps: PackedScene = load("res://scenes/SpriteTest.tscn")
	var scene: Node = ps.instantiate()
	root.add_child(scene)
	await _wait(0.5)

	var spr: AnimatedSprite2D = scene.get_node_or_null("Player/Sprite")
	#   ★ 场景的 _process 会在「无输入」时把动画 pause()，
	#     和这里的 play() 打架。测试期间先把它停掉。
	scene.set_process(false)
	if spr == null:
		print("FAIL: no sprite")
		quit(1)
		return

	print("animations:", spr.sprite_frames.get_animation_names())
	for anim in spr.sprite_frames.get_animation_names():
		print("  %-12s frames=%d speed=%.1f" % [
			anim,
			spr.sprite_frames.get_frame_count(anim),
			spr.sprite_frames.get_animation_speed(anim)])

	#   逐个动画：播放 0.5 秒，记录播放头采样
	var ok := true
	for anim in ["idle_down", "idle_up", "walk_down", "run_down"]:
		spr.play(anim)
		var seen := {}
		var t := 0.0
		var trace := []
		while t < 1.2:
			await process_frame
			t += 0.016
			seen[spr.frame] = true
			if trace.size() < 12:
				trace.append(int(spr.frame))
		print("     trace:", trace, " playing=", spr.is_playing(),
			" speed_scale=", spr.speed_scale)
		var n: int = seen.size()
		var total := spr.sprite_frames.get_frame_count(anim)
		var verdict := "OK" if n >= min(3, total) else "STUCK"
		if verdict == "STUCK":
			ok = false
		print("  %-12s visited %d/%d frames -> %s" % [anim, n, total, verdict])

	#   像素级校验：同一动画的两帧贴图必须不同
	print("--- pixel check ---")
	for anim in ["idle_down", "walk_down"]:
		var t0: Texture2D = spr.sprite_frames.get_frame_texture(anim, 0)
		var t1: Texture2D = spr.sprite_frames.get_frame_texture(anim, 1)
		var i0 := t0.get_image()
		var i1 := t1.get_image()
		var same := i0.get_size() == i1.get_size() and i0.get_data() == i1.get_data()
		print("  %-12s frame0 vs frame1 identical=%s" % [anim, str(same)])

	print("PLAYBACK_VERDICT=%s" % ("PASS" if ok else "FAIL"))
	quit(0 if ok else 1)


func _wait(sec: float) -> void:
	var t := 0.0
	while t < sec:
		await process_frame
		t += 0.016
