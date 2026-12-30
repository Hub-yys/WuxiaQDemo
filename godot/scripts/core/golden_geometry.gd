extends Node
## =====================================================================
##  黄金窗口几何（DesignGoldenUI 强制规范）
##
##  规则来源：~/.dsh/skills/design-golden-ui
##    width  = round_half_up(screen_w * 0.82)
##    height = round_half_up((screen_h - taskbar) * 0.87)
##    x = round_half_up((screen_w - width) / 2)
##    y = round_half_up((available_h - height) / 2)
##
##  固定宽高比游戏再在黄金框内按 AR 收缩（策略 A，无黑边）。
##
##  ★ 禁止在此写死 1600×900 之类的数字：唯一来源是本文件的公式。
##  ★ project.godot 里的 viewport_width/height 只作为"设计分辨率"，
##    真正的窗口外框由本模块在运行时算出并 apply。
##
##  任务栏厚度取法：DisplayServer.screen_get_size() - screen_get_usable_rect()。
##  探测失败时 TB=0 并打日志（禁止静默假装 40）。
## =====================================================================

const WIDTH_RATIO := 0.82
const HEIGHT_RATIO := 0.87
const MIN_W := 320
const MIN_H := 240

# 设计分辨率（画面内容的逻辑坐标系；窗口可以比它大/小，靠 stretch 适配）
const DESIGN_W := 1280
const DESIGN_H := 720


## 四舍五入（.5 进位）。int() 是截断、round() 在 GDScript 是银行家舍入，都不能直接用。
static func round_half_up(v: float) -> int:
	return int(floor(v + 0.5))


## 返回 {width, height, x, y, screen, taskbar, available_h, clamped, source}
static func golden_geometry() -> Dictionary:
	var screen_size := DisplayServer.screen_get_size()
	var sw := screen_size.x
	var sh := screen_size.y

	var tb := 0
	var source := "fallback"
	var usable := DisplayServer.screen_get_usable_rect()
	if usable.size.y > 0 and usable.size.y <= sh:
		# 只在"可用高度确实小于整屏"时才认为探测到了任务栏
		tb = sh - usable.size.y
		if tb < 0:
			tb = 0
		source = "usable_rect"
	else:
		push_warning("[GoldenUI] screen_get_usable_rect 不可用，任务栏按 0 处理")

	var avail_h := sh - tb
	var w := round_half_up(float(sw) * WIDTH_RATIO)
	var h := round_half_up(float(avail_h) * HEIGHT_RATIO)

	var clamped := false
	if w < MIN_W:
		w = MIN_W
		clamped = true
	if h < MIN_H:
		h = MIN_H
		clamped = true
	if w > sw:
		w = sw
		clamped = true
	if h > avail_h:
		h = avail_h
		clamped = true

	var x := round_half_up(float(sw - w) * 0.5)
	var y := round_half_up(float(avail_h - h) * 0.5)

	return {
		"width": w, "height": h, "x": x, "y": y,
		"screen": screen_size, "taskbar": tb,
		"available_h": avail_h, "clamped": clamped, "source": source,
	}


## 在黄金框内按 16:9 收缩，返回实际窗口尺寸与位置
static func golden_game_geometry(aspect: float = 16.0 / 9.0) -> Dictionary:
	var g := golden_geometry()
	var W: int = g["width"]
	var H: int = g["height"]

	var cw := 0
	var ch := 0
	if float(W) / float(H) > aspect:
		ch = H
		cw = round_half_up(float(H) * aspect)
	else:
		cw = W
		ch = round_half_up(float(W) / aspect)

	var wx: int = g["x"] + (W - cw) / 2
	var wy: int = g["y"] + (H - ch) / 2
	g["window_w"] = cw
	g["window_h"] = ch
	g["window_x"] = wx
	g["window_y"] = wy
	return g


## 应用窗口尺寸与位置（窗口化模式）
static func apply_window_geometry(use_aspect: bool = true) -> Dictionary:
	var g: Dictionary = golden_game_geometry() if use_aspect else golden_geometry()
	var w: int = g["window_w"] if use_aspect else g["width"]
	var h: int = g["window_h"] if use_aspect else g["height"]
	var pos_x: int = g["window_x"] if use_aspect else g["x"]
	var pos_y: int = g["window_y"] if use_aspect else g["y"]

	DisplayServer.window_set_size(Vector2i(w, h))
	DisplayServer.window_set_position(Vector2i(pos_x, pos_y))

	# 设计分辨率固定，靠 stretch 适配真实窗口；aspect=expand 让 HUD 在宽屏上不漂
	var main_loop := Engine.get_main_loop()
	var win: Window = null
	if main_loop != null and main_loop is SceneTree:
		win = (main_loop as SceneTree).root
	if win != null:
		win.content_scale_size = Vector2i(DESIGN_W, DESIGN_H)
		win.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
		win.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_EXPAND

	g["applied_w"] = w
	g["applied_h"] = h
	g["applied_x"] = pos_x
	g["applied_y"] = pos_y
	print("[GoldenUI] screen %dx%d  taskbar %dpx (%s)  ->  window %dx%d @ +%d+%d%s" % [
		g["screen"].x, g["screen"].y, g["taskbar"], g["source"],
		w, h, pos_x, pos_y, "  [CLAMPED]" if bool(g["clamped"]) else ""])
	return g


## 窗口模式切换（设置页用）
static func set_display_mode(fullscreen: bool) -> void:
	if fullscreen:
		# 全屏用原生分辨率，不套 0.82/0.87
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN)
		print("[GoldenUI] fullscreen -> native resolution (no golden ratio)")
	else:
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED)
		apply_window_geometry(true)
