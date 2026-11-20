extends SceneTree
## =====================================================================
##  草地测试场截图
##
##  用法:
##    godot --path godot --resolution 1600x900 \
##          --script tests/shot_sprite_test.gd -- <out.png> [dir] [running]
##
##  dir: down / left / right / up    running: 0 / 1
##
##  它会把角色摆到指定朝向、播放对应动画、等几帧再截屏，
##  这样能一次验证「左=侧身、右=侧身、上=背身、下=正面」是否真的成立。
## =====================================================================

func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var out := "user://shot.png"
	var want_dir := "down"
	var running := false
	if args.size() >= 1:
		out = args[0]
	if args.size() >= 2:
		want_dir = args[1]
	if args.size() >= 3:
		running = args[2] == "1"

	await _wait(0.2)
	#   --script mode does not auto-mount the main scene, so mount it here
	var scene: Node = null
	for n in root.get_children():
		if n.name == "SpriteTest":
			scene = n
			break
	if scene == null:
		var ps: PackedScene = load("res://scenes/SpriteTest.tscn")
		if ps != null:
			scene = ps.instantiate()
			root.add_child(scene)
			await _wait(0.3)
	if scene == null:
		push_error("SpriteTest scene could not be mounted")
		quit(1)
		return

	#   锁定朝向，让 _process 不要再按输入覆盖它
	if "force_dir" in scene:
		scene.force_dir = want_dir
	var spr: AnimatedSprite2D = scene.get_node_or_null("Player/Sprite")
	if spr != null:
		var anim := ("run_" if running else "walk_") + want_dir
		spr.play(anim)
	await _wait(0.5)

	var img := root.get_texture().get_image()
	var err := img.save_png(out)
	print("[SHOT] sprite_test dir=%s running=%s -> %s err=%d size=%s"
		% [want_dir, running, out, err, str(img.get_size())])
	quit(0)


func _wait(sec: float) -> void:
	var t := 0.0
	while t < sec:
		await process_frame
		t += 0.016
