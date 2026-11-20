# 《沧海行》通用工具：资源容错加载 / 配色 / 输入 / 快速建控件
# 设计原则：任何 PNG 缺失都不得崩溃，一律降级为纯色占位。
#
# 用法：各脚本顶部 `const Util = preload("res://scripts/core/util.gd")`
# 刻意不使用 class_name —— 避免依赖 .godot 的全局类缓存（首次无编辑器运行可能没有缓存）。
#
# ── 原版 UI 接入说明（v2）────────────────────────────────────────────
# 从《下一站江湖》原版提取的 UI 素材（`res://assets/ui/jh_*.png`）分两类：
#   1) FULL 整幅背景画：水墨笔触/渐变，**不能九宫格拉伸**，必须等比缩放铺满。
#      对应 jh_dialog_panel / jh_battle_banner / jh_result_* / jh_panel_main ...
#   2) NINE 真九宫格：按钮四态、标题条、血条、小框，纹理均匀，可安全拉伸。
#      对应 jh_btn_* / jh_btns_* / jh_bar_* / jh_panel_quest_title ...
# 本文件对两类都做容错：找不到新素材就回退旧的 Pillow 图，再回退纯色。
extends RefCounted

# ---------------- 配色（水墨 + 暗金） ----------------
const GOLD := Color("e8c46a")         # 主金色
const GOLD_DARK := Color("9c7c2e")    # 暗金（描边/未激活）
const GOLD_LIGHT := Color("f6e3ac")   # 高光金
const INK := Color("14141a")          # 墨
const INK_SOFT := Color("23232c")
const PAPER := Color("efe6d2")        # 宣纸
const BLOOD := Color("8c2b2b")        # 血
const BLUE := Color("4b6fa8")
const GREEN := Color("4a7a4a")
const DIM := Color("8a8577")

# ---------------- 原版 UI 资源路径常量 ----------------
# 面板
const UI_DIALOG := "res://assets/ui/jh_dialog_panel.png"       # 1920→1280 宽水墨横幅
const UI_DIALOG_W := "res://assets/ui/jh_dialog_panel_w.png"   # 白色独白变体
const UI_MAIN := "res://assets/ui/jh_panel_main.png"           # 全屏云纹暗底
const UI_QUEST_LIST := "res://assets/ui/jh_panel_quest.png"    # 任务列表（左）
const UI_QUEST_DESC := "res://assets/ui/jh_panel_desc.png"      # 任务详情（右）
const UI_TITLE_BAR := "res://assets/ui/jh_panel_title_bar.png"  # 金边黑底标题条
const UI_TITLE_WOOD := "res://assets/ui/jh_panel_quest_title.png"
const UI_TIP_BOX := "res://assets/ui/jh_panel_tip.png"
const UI_HUD_QUEST := "res://assets/ui/jh_panel_hud_quest.png"
const UI_ROW := "res://assets/ui/jh_panel_row.png"
const UI_BATTLE_BANNER := "res://assets/ui/jh_battle_banner.png"
const UI_BATTLE_HINT := "res://assets/ui/jh_battle_hint.png"
const UI_BATTLE_INFO := "res://assets/ui/jh_battle_info.png"
const UI_BATTLE_HOTKEY := "res://assets/ui/jh_battle_hotkey.png"
const UI_BATTLE_ARROW := "res://assets/ui/jh_battle_arrow.png"
const UI_RESULT_WIN := "res://assets/ui/jh_result_win.png"
const UI_RESULT_LOSE := "res://assets/ui/jh_result_lose.png"
const UI_PORTRAIT_FRAME := "res://assets/ui/jh_portrait_frame.png"
const UI_BATTLE_PORTRAIT := "res://assets/ui/jh_battle_portrait.png"
const UI_SKILL_FRAME := "res://assets/ui/jh_skill_frame.png"
const UI_SKILL_SLOT := "res://assets/ui/jh_skill_slot.png"
const UI_SKILL_SEL := "res://assets/ui/jh_skill_sel.png"
const UI_CHOICE_BG := "res://assets/ui/jh_choice_bg.png"
const UI_CHOICE_N := "res://assets/ui/jh_choice_n.png"
const UI_CHOICE_H := "res://assets/ui/jh_choice_h.png"
const UI_CHOICE_P := "res://assets/ui/jh_choice_p.png"
const UI_CHOICE_ARROW := "res://assets/ui/jh_choice_arrow.png"
const UI_CHOICE_MARK := "res://assets/ui/jh_choice_mark.png"
const UI_ORNAMENT_V := "res://assets/ui/jh_ornament_v.png"
const UI_GLOBAL_BG := "res://assets/ui/jh_panel_global.png"
## 状态条（原版 HUD：气血橙色 224×18 / 真气蓝 224×18 / 精力金 235×16）
const UI_BAR_BG := "res://assets/ui/jh_bar_bg.png"
const UI_BAR_HP := "res://assets/ui/jh_bar_hp.png"
const UI_BAR_MP := "res://assets/ui/jh_bar_mp.png"
const UI_BAR_GAUGE := "res://assets/ui/jh_bar_gauge.png"
const UI_BAR_GAUGE_BG := "res://assets/ui/jh_bar_gauge_bg.png"
## 六个菱形功能图标 111×109
const UI_ICON_MAP := "res://assets/ui/jh_icon_map.png"
const UI_ICON_BAG := "res://assets/ui/jh_icon_bag.png"
const UI_ICON_SKILL := "res://assets/ui/jh_icon_skill.png"
const UI_ICON_QUEST := "res://assets/ui/jh_icon_quest.png"
const UI_ICON_MERIDIAN := "res://assets/ui/jh_icon_meridian.png"
const UI_ICON_SYSTEM := "res://assets/ui/jh_icon_system.png"
const UI_ICON_SELECTED := "res://assets/ui/jh_icon_selected.png"

# ---------------- 纹理缓存 ----------------
static var _tex_cache: Dictionary = {}

## 容错加载纹理：不存在 / 类型不对 / 加载失败 一律返回 null
static func tex(path: String) -> Texture2D:
	if path == null or path == "":
		return null
	if _tex_cache.has(path):
		return _tex_cache[path]
	var t: Texture2D = null
	if ResourceLoader.exists(path):
		var r: Variant = load(path)
		if r is Texture2D:
			t = r
	_tex_cache[path] = t
	return t

## 按优先级取第一个存在的纹理（多级回退）
static func tex_first(paths: Array) -> Texture2D:
	for p in paths:
		if p is String:
			var t := tex(p)
			if t != null:
				return t
	return null

## 纯色占位纹理
static func solid(size_x: int, size_y: int, c: Color) -> Texture2D:
	var w: int = max(1, size_x)
	var h: int = max(1, size_y)
	var img := Image.create(w, h, false, Image.FORMAT_RGBA8)
	img.fill(c)
	return ImageTexture.create_from_image(img)

## 从 spritesheet 切一格
static func atlas(sheet: Texture2D, region: Rect2) -> AtlasTexture:
	if sheet == null:
		return null
	var a := AtlasTexture.new()
	a.atlas = sheet
	a.region = region
	return a

## spritesheet 切帧：cols×rows，单帧 fw×fh
##
## 【重要】fw/fh 现在只是「兜底」：只要 sheet 的实际像素能被 cols×rows 整除，
## 就**按图的真实尺寸自动推导**单帧大小，忽略传入的 fw/fh。
## 原因：美术多次升级素材尺寸（384×480 → 512×640），调用点里写死的 96×120
## 会在新图上只裁出左上角一块（表现为「角色只剩头部」）。
## 自动推导后，无论素材怎么放大，调用点都不用改。
static func sheet_frames(path: String, cols: int, rows: int, fw: int, fh: int) -> Array:
	var out: Array = []
	var sheet := tex(path)
	if sheet == null:
		return out
	var s := sheet.get_size()
	var cw := fw
	var ch := fh
	# 图能被整除 → 用真实尺寸，彻底避免「尺寸升级后裁错」
	if cols > 0 and rows > 0 and int(s.x) % cols == 0 and int(s.y) % rows == 0:
		cw = int(s.x) / cols
		ch = int(s.y) / rows
	for r in rows:
		var row: Array = []
		for c in cols:
			row.append(atlas(sheet, Rect2(c * cw, r * ch, cw, ch)))
		out.append(row)
	return out

# ---------------- 快速建控件 ----------------

## 带描边的文字标签（任意背景都看得清）
static func label(text: String, size: int = 20, color: Color = PAPER) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.9))
	l.add_theme_constant_override("outline_size", max(2, int(size / 7)))
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l

## 直角/圆角纯色样式盒
static func box(bg: Color, border: Color = Color(0, 0, 0, 0), radius: int = 6, border_w: int = 2) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = bg
	s.set_corner_radius_all(radius)
	if border.a > 0.0:
		s.border_color = border
		s.set_border_width_all(border_w)
	else:
		s.set_border_width_all(0)
	s.content_margin_left = 12
	s.content_margin_right = 12
	s.content_margin_top = 8
	s.content_margin_bottom = 8
	return s

# ---------------- 九宫格样式 ----------------

## 九宫格样式（有图用图，没图退回纯色盒）
## margin: 九宫格边距像素（相对贴图原尺寸）
## darken: <1.0 时对贴图整体压暗（原版按钮常态是银灰，压在浅底上需要压暗配色）
## tint:   额外着色（默认白=不改色）
static func nine(path: String, fallback_bg: Color, fallback_border: Color,
		margin: int = 24, darken: float = 1.0, tint: Color = Color.WHITE) -> StyleBox:
	var t := tex(path)
	if t == null:
		return box(fallback_bg, fallback_border, 8, 2)
	var s := StyleBoxTexture.new()
	s.texture = t
	s.set_texture_margin_all(margin)
	# 内容边距：不要把文字挤到边框上。取边距的 55%，且至少 6px
	var pad := maxi(6, int(margin * 0.55))
	s.content_margin_left = pad
	s.content_margin_right = pad
	s.content_margin_top = maxi(4, int(pad * 0.6))
	s.content_margin_bottom = maxi(4, int(pad * 0.6))
	var c := Color(tint.r, tint.g, tint.b, tint.a)
	if darken < 0.999:
		c = Color(c.r * darken, c.g * darken, c.b * darken, c.a)
	if c != Color.WHITE:
		s.modulate_color = c
	return s

## 多路径九宫格：按顺序取第一个存在的图
static func nine_first(paths: Array, fallback_bg: Color, fallback_border: Color,
		margin: int = 24, darken: float = 1.0, tint: Color = Color.WHITE) -> StyleBox:
	for p in paths:
		if p is String and tex(p) != null:
			return nine(p, fallback_bg, fallback_border, margin, darken, tint)
	return box(fallback_bg, fallback_border, 8, 2)

## 生成一个带九宫格背景的 Panel
static func panel(path: String, bg: Color, border: Color, darken: float = 1.0) -> Panel:
	var p := Panel.new()
	p.add_theme_stylebox_override("panel", nine(path, bg, border, 24, darken))
	return p

## 多路径版 panel
static func panel_first(paths: Array, bg: Color, border: Color, darken: float = 1.0) -> Panel:
	var p := Panel.new()
	p.add_theme_stylebox_override("panel", nine_first(paths, bg, border, 24, darken))
	return p

## 整幅背景 Panel：整幅图**等比铺满**、不平铺、不九宫格（用于水墨横幅类）
## 用 StyleBoxTexture 的 stretch 模式 + 0 边距，贴图会随控件拉伸；
## 对水墨横幅这类"横长条"是可接受的（纵向只有 130px，拉高一点不明显）。
static func panel_full(path: String, fallback_bg: Color) -> Panel:
	var p := Panel.new()
	var t := tex(path)
	if t == null:
		p.add_theme_stylebox_override("panel", box(fallback_bg, Color(0, 0, 0, 0), 0, 0))
		return p
	var s := StyleBoxTexture.new()
	s.texture = t
	s.set_texture_margin_all(0)
	s.set_content_margin_all(0)
	s.axis_stretch_horizontal = StyleBoxTexture.AXIS_STRETCH_MODE_STRETCH
	s.axis_stretch_vertical = StyleBoxTexture.AXIS_STRETCH_MODE_STRETCH
	p.add_theme_stylebox_override("panel", s)
	return p

## 九宫格 NinePatchRect（原版纹样层）。用作**叠加层**而不是面板底板：
## 原版很多底图本身是半透明黑纹（如 jh_panel_hud_quest alpha≈115），
## 直接当 Panel 底板会让背后的草地透上来，必须先铺不透明深色底再叠这层纹样。
## 返回 null 表示图不存在（调用方自行跳过）。
static func nine_patch(path: String, margin: int = 10, tint: Color = Color.WHITE) -> NinePatchRect:
	var t := tex(path)
	if t == null:
		return null
	var np := NinePatchRect.new()
	np.texture = t
	np.patch_margin_left = margin
	np.patch_margin_right = margin
	np.patch_margin_top = margin
	np.patch_margin_bottom = margin
	np.modulate = tint
	np.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return np


## 实底 + 纹样叠加面板：不透明深色 StyleBoxFlat 打底，上面再叠九宫格原版纹样。
## 解决「原版底板半透 → 背景透色 → 文字读不清」的问题。
## 用法：var p := Util.layered_panel(Color(0.05,0.05,0.06,0.94), Util.UI_HUD_QUEST, 10)
static func layered_panel(bg: Color, path: String, margin: int = 10,
		tint: Color = Color.WHITE) -> Panel:
	var p := Panel.new()
	# 打底：不透明深色 + 极细金边，保证任何背景上都读得清
	p.add_theme_stylebox_override("panel", box(bg, Color(0.42, 0.35, 0.18, 0.85), 3, 2))
	var np := nine_patch(path, margin, tint)
	if np != null:
		np.name = "Texture"
		np.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		# 四边内缩 2px，别盖住金边
		np.offset_left = 2
		np.offset_top = 2
		np.offset_right = -2
		np.offset_bottom = -2
		p.add_child(np)
	return p

## 多路径版 layered_panel（按顺序取第一个存在的图）
static func layered_panel_first(bg: Color, paths: Array, margin: int = 10,
		tint: Color = Color.WHITE) -> Panel:
	for path in paths:
		if path is String and tex(path) != null:
			return layered_panel(bg, path, margin, tint)
	return layered_panel(bg, "", margin, tint)


# ---------------- 按钮 ----------------

## 金色描边按钮（优先原版按钮图，其次旧 Pillow 图，最后纯色盒）
## 参数保持旧签名 (text, size) 兼容所有既有调用。
static func button(text: String, size: int = 24) -> Button:
	var b := Button.new()
	b.text = text
	b.add_theme_font_size_override("font_size", size)
	# 原版按钮常态是银灰底、悬停/按下是金底 —— 都是浅色，文字必须深色
	b.add_theme_color_override("font_color", Color("23201a"))
	b.add_theme_color_override("font_hover_color", Color("1a1408"))
	b.add_theme_color_override("font_pressed_color", Color("12100a"))
	b.add_theme_color_override("font_focus_color", Color("1a1408"))
	b.add_theme_color_override("font_disabled_color", Color(0.42, 0.41, 0.38))

	# 原版按钮 166×61，九宫格边距 22 就够（圆角+描边）
	var normal := nine_first(
			["res://assets/ui/jh_btn_normal.png", "res://assets/ui/btn_normal.png"],
			Color(0.22, 0.21, 0.19, 0.96), GOLD_DARK, 22, 1.0)
	var hover := nine_first(
			["res://assets/ui/jh_btn_hover.png", "res://assets/ui/btn_hover.png"],
			Color(0.42, 0.34, 0.16, 0.98), GOLD, 22, 1.0)
	var pressed := nine_first(
			["res://assets/ui/jh_btn_pressed.png", "res://assets/ui/btn_pressed.png"],
			GOLD, GOLD_LIGHT, 22, 1.0)
	var disabled := nine_first(
			["res://assets/ui/jh_btn_disable.png"],
			Color(0.16, 0.16, 0.16, 0.9), Color(0.34, 0.33, 0.30), 22, 1.0)
	b.add_theme_stylebox_override("normal", normal)
	b.add_theme_stylebox_override("hover", hover)
	b.add_theme_stylebox_override("pressed", pressed)
	b.add_theme_stylebox_override("disabled", disabled)
	b.add_theme_stylebox_override("focus", box(Color(0.55, 0.42, 0.14, 0.30), GOLD, 6, 2))
	return b

## 小号按钮（技能列表里的条目用，视觉更紧凑）
static func button_small(text: String, size: int = 18) -> Button:
	var b := Button.new()
	b.text = text
	b.add_theme_font_size_override("font_size", size)
	b.add_theme_color_override("font_color", Color("e8dfc8"))
	b.add_theme_color_override("font_hover_color", Color("fff2c0"))
	b.add_theme_color_override("font_pressed_color", Color("fff2c0"))
	b.add_theme_color_override("font_disabled_color", Color(0.44, 0.43, 0.40))
	# 技能条目压在深色面板上，用暗底金边
	b.add_theme_stylebox_override("normal",
			box(Color(0.09, 0.09, 0.11, 0.80), Color(0.34, 0.29, 0.17), 5, 1))
	b.add_theme_stylebox_override("hover",
			box(Color(0.20, 0.16, 0.07, 0.94), GOLD, 5, 2))
	b.add_theme_stylebox_override("pressed",
			box(Color(0.34, 0.26, 0.09, 0.96), GOLD_LIGHT, 5, 2))
	b.add_theme_stylebox_override("disabled",
			box(Color(0.08, 0.08, 0.09, 0.62), Color(0.24, 0.23, 0.21), 5, 1))
	b.add_theme_stylebox_override("focus", box(Color(0, 0, 0, 0), GOLD, 5, 1))
	return b

## 大号菜单按钮（标题界面用原版 325×101 风格，靠 jh_btn 九宫格放大）
static func button_menu(text: String, size: int = 28) -> Button:
	var b := button(text, size)
	# 菜单按钮更高更宽，内容边距给大一点
	b.custom_minimum_size = Vector2(280, 60)
	b.alignment = HORIZONTAL_ALIGNMENT_CENTER
	return b

## 对话选项按钮（原版 duihua04/05/06 三态）
## 这三个素材是**反色**的：常态/按下是深墨块（中心 alpha≈0.68 纯黑），
## 悬停是宣纸白块。所以文字颜色必须跟着状态翻转：
##   常态 → 浅米白字   |   悬停 → 深墨字   |   按下 → 浅米白字
static func button_choice(text: String, size: int = 21) -> Button:
	var b := Button.new()
	b.text = text
	b.add_theme_font_size_override("font_size", size)
	b.add_theme_color_override("font_color", Color("e6dcc2"))
	b.add_theme_color_override("font_hover_color", Color("1c1710"))
	b.add_theme_color_override("font_pressed_color", Color("f2e9d2"))
	b.add_theme_color_override("font_focus_color", Color("1c1710"))
	b.add_theme_color_override("font_disabled_color", Color(0.45, 0.44, 0.41))

	# 原版选项块 420×54（悬停版 349×54），九宫格边距取 18 就够
	var normal := nine_first([UI_CHOICE_N, "res://assets/ui/btn_normal.png"],
			Color(0.10, 0.10, 0.11, 0.86), Color(0.42, 0.36, 0.20), 18, 1.0)
	var hover := nine_first([UI_CHOICE_H, "res://assets/ui/btn_hover.png"],
			Color(0.86, 0.82, 0.72, 0.96), GOLD, 18, 1.0)
	var pressed := nine_first([UI_CHOICE_P, "res://assets/ui/btn_pressed.png"],
			Color(0.16, 0.15, 0.13, 0.92), GOLD_LIGHT, 18, 1.0)
	b.add_theme_stylebox_override("normal", normal)
	b.add_theme_stylebox_override("hover", hover)
	b.add_theme_stylebox_override("pressed", pressed)
	b.add_theme_stylebox_override("disabled", normal)
	# 焦点框：细金线，不要盖住墨块笔触
	b.add_theme_stylebox_override("focus", box(Color(0, 0, 0, 0), Color(0.78, 0.64, 0.30, 0.75), 4, 1))
	return b

## 确保 UI 控件挂在 CanvasLayer 下。
## 为什么必须有：world_base.start_dialogue() / _toggle_quest_log() 是
## `add_child(box)` 挂到 Node2D 场景根上的，此时 Control 会
##   ①继承 Camera2D 的缩放/平移（实测 screen_transform = 0.8 缩放 + 偏移），
##   ②根 Control 的 size 变成 (0,0)，整个界面不可见，
##   ③绘制层级落在 canvas layer 0，会被 WorldUI(40) 的提示条压住。
## 在 _ready() 里自救：若祖先里没有 CanvasLayer，就造一个并把节点重挂过去。
## 已挂在 CanvasLayer 下时是空操作，可安全重复调用。
static func ensure_canvas(node: Control, layer: int = 70) -> void:
	if node == null or not is_instance_valid(node):
		return
	var parent := node.get_parent()
	if parent == null:
		return
	# 已经是 CanvasLayer 的后代 → 不用管
	var p: Node = parent
	while p != null:
		if p is CanvasLayer:
			return
		p = p.get_parent()
	# 找到场景根（最上层那个 Node2D/Node），把 CanvasLayer 挂在它下面
	var host: Node = parent
	var cl := CanvasLayer.new()
	cl.name = "UILayer%d" % layer
	cl.layer = layer
	host.add_child(cl)
	node.reparent(cl, false)
	# 重挂后重新铺满视口
	node.set_anchors_preset(Control.PRESET_FULL_RECT)
	if node.has_method("set_anchors_and_offsets_preset"):
		node.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)


## 整幅铺满的背景层（全屏云纹底，用于任务日志 / 章节卡 / 标题）
## 返回 TextureRect；无图时返回等尺寸的黑底 ColorRect，调用方统一当 Control 用。
static func backdrop(path: String, darken: float = 1.0) -> Control:
	var t := tex(path)
	if t == null:
		var r := ColorRect.new()
		r.color = Color(0.04, 0.04, 0.05, 1.0)
		r.mouse_filter = Control.MOUSE_FILTER_IGNORE
		r.set_anchors_preset(Control.PRESET_FULL_RECT)
		if r.has_method("set_anchors_and_offsets_preset"):
			r.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		return r
	var tr := TextureRect.new()
	tr.texture = t
	tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tr.stretch_mode = TextureRect.STRETCH_SCALE
	tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	tr.set_anchors_preset(Control.PRESET_FULL_RECT)
	if tr.has_method("set_anchors_and_offsets_preset"):
		tr.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	if darken < 0.999:
		tr.modulate = Color(darken, darken, darken, 1.0)
	return tr

# ---------------- 进度条 ----------------

## 进度条（HP/MP/行动条通用）
## 优先原版 224×18 条图（三宫格横切），其次旧 Pillow 图，最后纯色
static func gauge(fill_path: String, bg_path: String, fill_c: Color, bg_c: Color) -> ProgressBar:
	var pb := ProgressBar.new()
	pb.show_percentage = false
	pb.min_value = 0.0
	pb.max_value = 100.0
	pb.value = 100.0
	pb.add_theme_stylebox_override("background", _bar_style(bg_path, bg_c, true))
	pb.add_theme_stylebox_override("fill", _bar_style(fill_path, fill_c, false))
	# 隐藏百分比文字（4.x 用 theme override）
	pb.add_theme_font_size_override("font_size", 10)
	return pb

## 便捷：按语义色取血/气/行动条（自动拼原版路径 + 回退旧图）
static func bar_hp() -> ProgressBar:
	return gauge("res://assets/ui/jh_bar_hp.png", "res://assets/ui/jh_bar_bg.png",
			Color("b33a3a"), Color(0.10, 0.09, 0.09, 0.92))

static func bar_mp() -> ProgressBar:
	return gauge("res://assets/ui/jh_bar_mp.png", "res://assets/ui/jh_bar_bg.png",
			Color("3a5f8f"), Color(0.10, 0.10, 0.13, 0.92))

static func bar_gauge() -> ProgressBar:
	return gauge("res://assets/ui/jh_bar_gauge.png", "res://assets/ui/jh_bar_gauge_bg.png",
			GOLD, Color(0.10, 0.10, 0.10, 0.85))


static func _bar_style(path: String, fallback_c: Color, is_bg: bool) -> StyleBox:
	var t := tex(path)
	if t == null:
		return box(fallback_c, Color(0, 0, 0, 0.6) if is_bg else Color(0, 0, 0, 0.0),
				4, 1 if is_bg else 0)
	var s := StyleBoxTexture.new()
	s.texture = t
	# 条图 224×18：左右各留 8px 不拉伸（圆头），上下留 2px
	s.texture_margin_left = 8
	s.texture_margin_right = 8
	s.texture_margin_top = 2
	s.texture_margin_bottom = 2
	s.content_margin_left = 0
	s.content_margin_right = 0
	s.content_margin_top = 0
	s.content_margin_bottom = 0
	return s

# ---------------- 装饰 ----------------

## 整幅图 TextureRect（等比、居中裁切、不接收鼠标）
static func picture(path: String, keep_aspect: bool = true) -> TextureRect:
	var tr := TextureRect.new()
	tr.texture = tex(path)
	tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tr.stretch_mode = (TextureRect.STRETCH_KEEP_ASPECT_COVERED if keep_aspect
			else TextureRect.STRETCH_SCALE)
	tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return tr

## 横向花纹分隔线：两端渐隐的金色细线。
## 原版 `jh_ornament_v.png` 是 37×733 的**竖版**分隔线（1px 竖线 + 正中一枚菱形），
## 拿它转 90° 会因 KEEP_ASPECT_COVERED 的缩放把菱形糊成几个小三角，所以横线改成
## 程序化渐变（GradientTexture2D 线性渐变：透明→金→透明），干净且不依赖素材。
static func divider_h(width: int = 420) -> Control:
	var holder := Control.new()
	holder.custom_minimum_size = Vector2(width, 12)
	holder.size = Vector2(width, 12)
	holder.mouse_filter = Control.MOUSE_FILTER_IGNORE

	var grad := Gradient.new()
	grad.set_color(0, Color(0.72, 0.60, 0.32, 0.0))
	grad.set_color(1, Color(0.72, 0.60, 0.32, 0.0))
	grad.add_point(0.5, Color(0.82, 0.70, 0.40, 0.62))
	grad.add_point(0.28, Color(0.78, 0.66, 0.36, 0.30))
	grad.add_point(0.72, Color(0.78, 0.66, 0.36, 0.30))

	var gt := GradientTexture2D.new()
	gt.gradient = grad
	gt.width = maxi(width, 8)
	gt.height = 4
	gt.fill = GradientTexture2D.FILL_LINEAR
	gt.fill_from = Vector2(0, 0.5)
	gt.fill_to = Vector2(1, 0.5)

	var line := TextureRect.new()
	line.texture = gt
	line.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	line.stretch_mode = TextureRect.STRETCH_SCALE
	line.position = Vector2(0, 5)
	line.size = Vector2(width, 3)
	line.mouse_filter = Control.MOUSE_FILTER_IGNORE
	holder.add_child(line)

	# 正中一枚小菱形点缀
	var dot := ColorRect.new()
	dot.color = Color(0.86, 0.74, 0.42, 0.85)
	dot.position = Vector2(width * 0.5 - 3, 3)
	dot.size = Vector2(6, 6)
	dot.mouse_filter = Control.MOUSE_FILTER_IGNORE
	dot.pivot_offset = Vector2(3, 3)
	dot.rotation_degrees = 45.0
	holder.add_child(dot)
	return holder


## 纵向花纹分隔线：直接用原版 `jh_ornament_v.png`（1px 竖线 + 中央菱形）。
static func divider_v(height: int = 300) -> Control:
	var holder := Control.new()
	holder.custom_minimum_size = Vector2(12, height)
	holder.size = Vector2(12, height)
	holder.mouse_filter = Control.MOUSE_FILTER_IGNORE

	if ResourceLoader.exists("res://assets/ui/jh_ornament_v.png"):
		var tr := picture("res://assets/ui/jh_ornament_v.png", true)
		if tr.texture != null:
			tr.stretch_mode = TextureRect.STRETCH_SCALE
			tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
			tr.position = Vector2(0, 0)
			tr.size = Vector2(12, height)
			tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
			holder.add_child(tr)
			return holder

	var line := ColorRect.new()
	line.color = Color(0.62, 0.52, 0.28, 0.45)
	line.position = Vector2(5, 0)
	line.size = Vector2(2, height)
	line.mouse_filter = Control.MOUSE_FILTER_IGNORE
	holder.add_child(line)
	return holder

# ---------------- 输入（不依赖 InputMap 是否配置） ----------------

static func is_pressed(action: String, keys: Array) -> bool:
	if InputMap.has_action(action):
		return Input.is_action_pressed(action)
	for k in keys:
		if Input.is_key_pressed(k):
			return true
	return false

static func just_pressed(action: String, keys: Array) -> bool:
	if InputMap.has_action(action):
		return Input.is_action_just_pressed(action)
	for k in keys:
		if Input.is_key_pressed(k):
			return true
	return false

## 读方向向量（八向）
static func move_vector() -> Vector2:
	var v := Vector2.ZERO
	if is_pressed("move_left", [KEY_A, KEY_LEFT]):
		v.x -= 1.0
	if is_pressed("move_right", [KEY_D, KEY_RIGHT]):
		v.x += 1.0
	if is_pressed("move_up", [KEY_W, KEY_UP]):
		v.y -= 1.0
	if is_pressed("move_down", [KEY_S, KEY_DOWN]):
		v.y += 1.0
	return v.normalized()

static func interact_just() -> bool:
	return just_pressed("interact", [KEY_E, KEY_SPACE])

static func quest_log_just() -> bool:
	return just_pressed("open_quest_log", [KEY_TAB])

static func cancel_just() -> bool:
	return just_pressed("ui_cancel_menu", [KEY_ESCAPE])

# ---------------- 杂项 ----------------

## 淡入淡出补间
static func fade_node(node: CanvasItem, to_alpha: float, dur: float = 0.35) -> Tween:
	if node == null:
		return null
	var tw := node.create_tween()
	tw.tween_property(node, "modulate:a", to_alpha, dur)
	return tw

## 屏幕空间抖动（受击反馈）
static func shake(node: Node2D, amount: float = 8.0, dur: float = 0.22) -> void:
	if node == null or not is_instance_valid(node):
		return
	var base: Vector2 = node.position
	var tw := node.create_tween()
	for i in 4:
		var off := Vector2(randf_range(-amount, amount), randf_range(-amount, amount))
		tw.tween_property(node, "position", base + off, dur / 8.0)
	tw.tween_property(node, "position", base, dur / 8.0)
