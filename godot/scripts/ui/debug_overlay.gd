extends CanvasLayer
## 调试叠加层（F1 开关）
## 直接在画面上显示：能不能动 / 输入向量 / 速度 / 是否被冻 / 帧率
## 目的：让"人物不能动"这类问题一眼可见，不用靠猜。

var _label: Label
var _player: Node
var _on := false


func _ready() -> void:
	layer = 200
	visible = false
	_label = Label.new()
	_label.position = Vector2(12, 96)
	_label.add_theme_font_size_override("font_size", 15)
	_label.add_theme_color_override("font_color", Color(0.6, 1.0, 0.6))
	_label.add_theme_color_override("font_outline_color", Color(0, 0, 0))
	_label.add_theme_constant_override("outline_size", 4)
	add_child(_label)


func _input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == KEY_F1:
			visible = not visible
			_on = visible


func _process(_dt: float) -> void:
	if not _on:
		return
	if _player == null or not is_instance_valid(_player):
		# 从当前场景里找 Player
		var cs := get_tree().current_scene
		if cs != null:
			_player = cs.get_node_or_null("Player")

	var lines: Array = []
	lines.append("=== DEBUG (F1 关闭) ===")
	lines.append("FPS: %d" % Engine.get_frames_per_second())
	if _player != null:
		var mv: Vector2 = _player.get("debug_move_vec") if _player.get("debug_move_vec") != null else Vector2.ZERO
		var vel: Vector2 = _player.get("debug_velocity") if _player.get("debug_velocity") != null else Vector2.ZERO
		var cmov = _player.get("can_move")
		lines.append("can_move : %s" % str(cmov))
		lines.append("input vec: (%.2f, %.2f)" % [mv.x, mv.y])
		lines.append("velocity : (%.1f, %.1f)" % [vel.x, vel.y])
		lines.append("position : (%.1f, %.1f)" % [_player.position.x, _player.position.y])
		lines.append("can_process: %s" % str(_player.can_process()))
		var frozen_by = String(_player.get("debug_frozen_by"))
		if frozen_by != "":
			lines.append("FROZEN BY:")
			for l in frozen_by.split("\n"):
				if l.strip_edges() != "":
					lines.append("  " + l.strip_edges())
					if lines.size() > 22:
						break
		else:
			lines.append("frozen_by: (none)")
	else:
		lines.append("player: NOT FOUND")

	# 顺带显示当前场景 key
	var g := get_node_or_null("/root/Game")
	if g != null:
		lines.append("scene: %s" % str(g.current_scene_key))

	_label.text = "\n".join(lines)
