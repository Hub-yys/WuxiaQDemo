extends SceneTree
## =====================================================================
##  用**真实输入事件**驱动场景自己的 _process，验证动画确实在动。
##
##  上一轮的验证有个致命缺陷：脚本先 `set_process(false)` 再手动 `play()`，
##  绕开了场景的 _process —— 那证明的是「play() 能用」，
##  而不是「按方向键时画面会动」。这个脚本专门补这一条。
##
##  做法：
##    1. 用 Input.parse_input_event 注入真实的按键「按下」事件
##    2. 让场景的 _process 正常跑
##    3. 每隔 0.1s 抓一张图，比较画面差异
##    4. 最后释放按键
##
##  用法:
##    godot --path godot --resolution 1600x900 \
##          --script tests/verify_input_anim.gd -- <outdir> <key> <running>
##    key: right / left / up / down
## =====================================================================

func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var outdir := "D:/AI WorkSpace/DeepseekSpace/WuxiaQDemo/_input_test"
	var key_name := "right"
	var running := false
	if args.size() >= 1:
		outdir = args[0]
	if args.size() >= 2:
		key_name = args[1]
	if args.size() >= 3:
		running = args[2] == "1"
	DirAccess.make_dir_recursive_absolute(outdir)

	var keycode := KEY_RIGHT
	match key_name:
		"left": keycode = KEY_LEFT
		"up": keycode = KEY_UP
		"down": keycode = KEY_DOWN
		"right": keycode = KEY_RIGHT

	await _wait(0.25)
	var ps: PackedScene = load("res://scenes/SpriteTest.tscn")
	var scene: Node = ps.instantiate()
	root.add_child(scene)
	await _wait(0.5)

	var spr: AnimatedSprite2D = scene.get_node_or_null("Player/Sprite")
	var player: Node2D = scene.get_node_or_null("Player")
	if spr == null or player == null:
		push_error("no sprite/player")
		quit(1)
		return

	var start_pos := player.position
	print("start pos=", start_pos, " anim=", spr.animation)

	#   ---- 注入真实按键（按住不放）----
	_press(keycode, true)
	if running:
		_press(KEY_SHIFT, true)
	await _wait(0.35)

	#   ---- 让 _process 自己跑，间隔抓图 ----
	var frames_seen := {}
	var shots := []
	for i in range(4):
		var img := root.get_texture().get_image()
		var p := "%s/input_%s_%d.png" % [outdir, key_name, i]
		img.save_png(p)
		shots.append(p)
		frames_seen[spr.frame] = true
		print("[SHOT] i=%d frame=%d anim=%s playing=%s pos=%s" % [
			i, spr.frame, spr.animation, str(spr.is_playing()), str(player.position)])
		var t := 0.0
		while t < 0.10:
			await process_frame
			t += 0.016

	#   ---- 释放按键 ----
	_press(keycode, false)
	if running:
		_press(KEY_SHIFT, false)
	await _wait(0.2)

	var moved := (player.position - start_pos).length()
	var distinct := frames_seen.size()
	var verdict := "PASS" if (distinct >= 3 and moved > 5.0) else "FAIL"
	print("SUMMARY key=%s moved=%.1fpx distinct_frames=%d -> %s" % [
		key_name, moved, distinct, verdict])
	print("INPUT_ANIM_VERDICT=%s" % verdict)
	quit(0 if verdict == "PASS" else 1)


func _press(code: int, down: bool) -> void:
	var e := InputEventKey.new()
	e.keycode = code
	e.physical_keycode = code
	e.pressed = down
	Input.parse_input_event(e)


func _wait(sec: float) -> void:
	var t := 0.0
	while t < sec:
		await process_frame
		t += 0.016
