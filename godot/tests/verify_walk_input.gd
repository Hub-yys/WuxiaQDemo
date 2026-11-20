extends SceneTree
## =====================================================================
##  验证「不按键就不走，按了才走」。
##
##  上一版场景一开场就自播行走动画，看起来像在自动走路。这个脚本分三段检查：
##    A 不按任何键 0.6s  -> 必须停在 idle，位置不动
##    B 按住右方向键    -> 必须切到 walk，位置右移
##    C 松开按键        -> 必须回到 idle，位置停住
##
##  用法:
##    godot --path godot --resolution 1600x900 --script tests/verify_walk_input.gd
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
	if _spr == null or _player == null:
		print("FAIL: nodes missing")
		quit(1)
		return

	var ok := true
	ok = (await _phase_idle()) and ok
	ok = (await _phase_walk()) and ok
	ok = (await _phase_stop()) and ok

	print("WALK_INPUT_VERDICT=%s" % ("PASS" if ok else "FAIL"))
	quit(0 if ok else 1)


func _phase_idle() -> bool:
	var p0 := _player.position
	var anim0 := _spr.animation
	await _wait(0.6)
	var moved := (_player.position - p0).length()
	var ok := anim0 == "idle" and moved < 1.0
	print("[A] 不按键  anim=%s  moved=%.1fpx  -> %s" % [
		anim0, moved, "OK" if ok else "BAD (自动在走)"])
	return ok


func _phase_walk() -> bool:
	var p0 := _player.position
	_press(KEY_RIGHT, true)
	await _wait(0.6)
	var moved := (_player.position - p0).length()
	var anim := _spr.animation
	var playing := _spr.is_playing()
	_press(KEY_RIGHT, false)
	var ok := anim == "walk" and moved > 20.0 and playing
	print("[B] 按右键  anim=%s  moved=%.1fpx  playing=%s  -> %s" % [
		anim, moved, str(playing), "OK" if ok else "BAD"])
	return ok


func _phase_stop() -> bool:
	await _wait(0.3)
	var p0 := _player.position
	await _wait(0.5)
	var moved := (_player.position - p0).length()
	var anim := _spr.animation
	var ok := anim == "idle" and moved < 1.0
	print("[C] 松开键  anim=%s  moved=%.1fpx  -> %s" % [
		anim, moved, "OK" if ok else "BAD"])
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
