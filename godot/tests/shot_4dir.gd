extends SceneTree
## =====================================================================
##  四方向实机截图：按住方向键后抓一张，用来肉眼确认朝向对不对。
##
##  用法:
##    godot --path godot --resolution 1600x900 \
##          --script tests/shot_4dir.gd -- <outdir>
## =====================================================================

func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var outdir := "D:/AI WorkSpace/DeepseekSpace/WuxiaQDemo/_dir4"
	if args.size() >= 1:
		outdir = args[0]
	DirAccess.make_dir_recursive_absolute(outdir)

	await _wait(0.25)
	var ps: PackedScene = load("res://scenes/PlayerHDTest.tscn")
	var scene: Node = ps.instantiate()
	root.add_child(scene)
	await _wait(0.6)

	var keys := {"right": KEY_RIGHT, "left": KEY_LEFT, "down": KEY_DOWN, "up": KEY_UP}
	for name in keys.keys():
		var code: int = keys[name]
		_press(code, true)
		await _wait(0.45)
		var img := root.get_texture().get_image()
		var p := "%s/%s.png" % [outdir, name]
		img.save_png(p)
		print("[SHOT] %-5s -> %s" % [name, p])
		_press(code, false)
		await _wait(0.3)
	quit(0)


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
