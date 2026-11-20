extends SceneTree
## =====================================================================
##  模拟真实输入，抓取「同一动画在不同时刻」的画面，验证手脚真的在动。
##
##  这是最有说服力的验证：不看 frame 数字，而是看**屏幕像素**随时间是���变化。
##
##  用法:
##    godot --path godot --resolution 1600x900 \
##          --script tests/shot_anim_sequence.gd -- <outdir> <dir> <running>
## =====================================================================

var _scene: Node


func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var outdir := "D:/AI WorkSpace/DeepseekSpace/WuxiaQDemo/_seq"
	var want := "down"
	var running := false
	if args.size() >= 1:
		outdir = args[0]
	if args.size() >= 2:
		want = args[1]
	if args.size() >= 3:
		running = args[2] == "1"
	DirAccess.make_dir_recursive_absolute(outdir)

	await _wait(0.25)
	var ps: PackedScene = load("res://scenes/SpriteTest.tscn")
	_scene = ps.instantiate()
	root.add_child(_scene)
	await _wait(0.5)

	var spr: AnimatedSprite2D = _scene.get_node_or_null("Player/Sprite")
	if spr == null:
		push_error("no sprite")
		quit(1)
		return

	#   暂停场景自己的 _process，直接用 play 驱动，避免两条逻辑打架
	_scene.set_process(false)
	var anim := ("run_" if running else "walk_") + want
	spr.play(anim)
	spr.speed_scale = 1.0

	#   按固定间隔抓 4 张，间隔 0.1s —— 10fps 行走时正好覆盖整个循环
	for i in range(4):
		var img := root.get_texture().get_image()
		var p := "%s/seq_%s_%d.png" % [outdir, want, i]
		img.save_png(p)
		print("[SEQ]", i, "frame=", spr.frame, "->", p)
		var t := 0.0
		while t < 0.1:
			await process_frame
			t += 0.016
	quit(0)


func _wait(sec: float) -> void:
	var t := 0.0
	while t < sec:
		await process_frame
		t += 0.016
