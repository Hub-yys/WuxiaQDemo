extends SceneTree
## =====================================================================
##  验证四方向动画切换是否正确。
##
##  期望：
##    →  walk_right  flip_h=false
##    ←  walk_right  flip_h=true    （同一套侧视素材镜像）
##    ↓  walk_down   （正面朝镜头走近）
##    ↑  walk_up     （背身走远）
##    松开 -> idle
##
##  用法:
##    godot --path godot --resolution 1600x900 --script tests/verify_4dir.gd
## =====================================================================

var _scene: Node
var _spr: AnimatedSprite2D
var _player: Node2D


func _init() -> void:
	await _wait(0.25)
	var ps: PackedScene = load("res://scenes/PlayerHDTest.tscn")
	_scene = ps.instantiate()
	root.add_child(_scene)
	await _wait(0.5)
	_spr = _scene.get_node_or_null("Player/Sprite")
	_player = _scene.get_node_or_null("Player")
	if _spr == null:
		print("FAIL: no sprite")
		quit(1)
		return

	var names := _spr.sprite_frames.get_animation_names()
	print("动画组:", names)

	var ok := true
	ok = (await _check(KEY_RIGHT, "walk_right", false)) and ok
	ok = (await _check(KEY_LEFT, "walk_right", true)) and ok
	ok = (await _check(KEY_DOWN, "walk_down", false)) and ok
	ok = (await _check(KEY_UP, "walk_up", false)) and ok
	ok = (await _check_release()) and ok

	print("FOUR_DIR_VERDICT=%s" % ("PASS" if ok else "FAIL"))
	quit(0 if ok else 1)


func _check(code: int, want_anim: String, want_flip: bool) -> bool:
	var p0 := _player.position
	_press(code, true)
	await _wait(0.55)
	var anim := _spr.animation
	var flip := _spr.flip_h
	var moved := (_player.position - p0).length()
	var frames: int = _spr.sprite_frames.get_frame_count(anim)
	_press(code, false)
	await _wait(0.15)
	var ok := anim == want_anim and flip == want_flip and moved > 10.0 and frames > 1
	print("  key=%-5s anim=%-11s flip=%-5s frames=%d moved=%.0fpx -> %s" % [
		OS.get_keycode_string(code), anim, str(flip), frames, moved,
		"OK" if ok else "BAD"])
	return ok


func _check_release() -> bool:
	await _wait(0.4)
	var anim := _spr.animation
	var ok := anim == "idle"
	print("  release   anim=%-11s -> %s" % [anim, "OK" if ok else "BAD"])
	return ok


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
