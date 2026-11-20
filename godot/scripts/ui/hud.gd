extends CanvasLayer
## 常驻 HUD：左上角 姓名 / 等级 / 气血 / 内力 / 修为 / 银两 + 右上任务追踪。
## 由 Main 用 CanvasLayer + set_script 创建，跨场景存活。
##
## 原版素材接入：
##   jh_panel_hud_quest.png  202×204 纯黑 alpha=115（约 45% 透明）→ 通用底板，九宫格
##   jh_bar_bg / jh_bar_hp   224×18  原版气血条（底槽 + 橙红填充）
##   jh_bar_bg / jh_bar_mp           原版真气条（蓝）
##   jh_bar_gauge_bg / gauge 235×16  原版精力条（金）→ 这里当修为条
##   jh_panel_title_bar.png  423×56  金边黑底云纹标题条，两端尖角，九宫格边距 26
##   jh_icon_quest.png       111×109 菱形任务图标
##   jh_ornament_v.png       37×733  竖排花纹线（旋转 90° 当横线）

const Util = preload("res://scripts/core/util.gd")

var _panel: Panel
var _hp_bar: ProgressBar
var _mp_bar: ProgressBar
var _exp_bar: ProgressBar
var _hp_text: Label
var _mp_text: Label
var _name_label: Label
var _level_label: Label
var _silver_label: Label
var _quest_panel: Panel
var _quest_hint: RichTextLabel
var _quest_tip: Label
var _last_msg := ""

## 面板尺寸（改这里就能整体缩放 HUD）
const PANEL_POS := Vector2(12, 10)
const PANEL_SIZE := Vector2(320, 154)


func _ready() -> void:
	layer = 60
	_build()
	var g := get_node_or_null("/root/Game")
	if g != null:
		if g.has_signal("quest_updated") and not g.quest_updated.is_connected(_refresh):
			g.quest_updated.connect(_refresh)
		if g.has_signal("notify") and not g.notify.is_connected(_on_notify):
			g.notify.connect(_on_notify)
	_refresh()


func _build() -> void:
	# ---------- 左上角状态面板 ----------
	# 原版 HUD 底板（jh_panel_hud_quest）是**纯黑 alpha≈115（45% 透明）**的纹样层，
	# 直接当 Panel 底板会让后面的草地透上来、数字读不清。
	# 所以改用 layered_panel：不透明深色打底 + 金细边 + 上面叠原版纹样层。
	_panel = Util.layered_panel_first(Color(0.045, 0.042, 0.038, 0.94),
			[Util.UI_HUD_QUEST, Util.UI_MAIN], 10, Color(0.86, 0.86, 0.86, 0.55))
	_panel.position = PANEL_POS
	_panel.size = PANEL_SIZE
	_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_panel)

	# 姓名
	_name_label = Util.label("沈青崖", 20, Util.GOLD_LIGHT)
	_name_label.position = Vector2(14, 7)
	_name_label.size = Vector2(190, 26)
	_panel.add_child(_name_label)

	# 等级（右对齐）
	_level_label = Util.label("等级 1", 14, Color(0.82, 0.78, 0.66))
	_level_label.position = Vector2(200, 10)
	_level_label.size = Vector2(106, 20)
	_level_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_panel.add_child(_level_label)

	# 姓名下的花纹分隔线
	var div := Util.divider_h(292)
	div.position = Vector2(14, 33)
	_panel.add_child(div)

	# ---------- 三条状态条 ----------
	# 原版条是 224×18，这里压到 160 宽，高度保持比例（18 → 16）
	_hp_bar = _make_bar(Util.UI_BAR_HP, Util.UI_BAR_BG, "气血",
			Color("b33a3a"), 42, 16)
	_mp_bar = _make_bar(Util.UI_BAR_MP, Util.UI_BAR_BG, "内力",
			Color("3a5f8f"), 70, 14)
	_exp_bar = _make_bar(Util.UI_BAR_GAUGE, Util.UI_BAR_GAUGE_BG, "修为",
			Util.GOLD_DARK, 96, 8)

	# ---------- 银两 ----------
	# 放在三条状态条下方 + 面板内留白：PANEL_SIZE.y=154，银两底边到面板底还有 ~10px
	_silver_label = Util.label("银两 50", 15, Util.GOLD)
	_silver_label.position = Vector2(14, 122)
	_silver_label.size = Vector2(180, 24)
	_panel.add_child(_silver_label)

	# ---------- 右上角任务追踪 ----------
	_quest_panel = Util.layered_panel_first(Color(0.045, 0.042, 0.038, 0.94),
			[Util.UI_HUD_QUEST, Util.UI_MAIN], 10, Color(0.86, 0.86, 0.86, 0.55))
	_quest_panel.position = Vector2(1280 - 336, 10)
	_quest_panel.size = Vector2(320, 196)
	_quest_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_quest_panel.visible = false       # 无任务时整体隐藏
	add_child(_quest_panel)

	# 标题条（原版金边黑底云纹条，两端尖角 → 九宫格边距 26 保住尖角）
	var q_bar := Panel.new()
	q_bar.add_theme_stylebox_override("panel",
			Util.nine(Util.UI_TITLE_BAR, Color(0.08, 0.07, 0.05, 0.92), Util.GOLD_DARK, 26, 0.95))
	q_bar.position = Vector2(6, 4)
	q_bar.size = Vector2(308, 32)
	q_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_quest_panel.add_child(q_bar)

	var q_title := Util.label("任 务", 16, Util.GOLD_LIGHT)
	q_title.position = Vector2(0, 4)
	q_title.size = Vector2(308, 24)
	q_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	q_bar.add_child(q_title)

	# 小任务图标（菱形）
	var qi := Util.picture(Util.UI_ICON_QUEST, true)
	if qi.texture != null:
		qi.size = Vector2(26, 26)
		qi.position = Vector2(12, 3)
		qi.mouse_filter = Control.MOUSE_FILTER_IGNORE
		q_bar.add_child(qi)

	# 任务正文（用 RichTextLabel 支持行内颜色）
	_quest_hint = RichTextLabel.new()
	_quest_hint.bbcode_enabled = true
	_quest_hint.scroll_active = false
	_quest_hint.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_quest_hint.add_theme_font_size_override("normal_font_size", 14)
	_quest_hint.add_theme_constant_override("line_separation", 4)
	_quest_hint.position = Vector2(12, 40)
	_quest_hint.size = Vector2(296, 148)
	_quest_panel.add_child(_quest_hint)

	# 无任务时的一行小提示：贴在左上状态面板正下方（面板 PANEL_POS.y=10 高 154 → 底边 164）
	_quest_tip = Util.label("[Tab] 暂无任务", 13, Color(0.70, 0.66, 0.56))
	_quest_tip.position = Vector2(PANEL_POS.x + 6, PANEL_POS.y + PANEL_SIZE.y + 6)
	_quest_tip.size = Vector2(220, 20)
	_quest_tip.visible = false
	add_child(_quest_tip)


## 造一行「标签 + 进度条 + 数值」
func _make_bar(fill_path: String, bg_path: String, tag: String,
		fill_c: Color, y: int, h: int) -> ProgressBar:
	var icon := Util.label(tag, 13, Color(0.88, 0.84, 0.72))
	icon.position = Vector2(14, y - 1)
	icon.size = Vector2(40, 20)
	_panel.add_child(icon)

	var bar := Util.gauge(fill_path, bg_path, fill_c, Color(0.10, 0.10, 0.12, 0.9))
	bar.position = Vector2(56, y + 2)
	bar.size = Vector2(160, h)
	bar.show_percentage = false
	_panel.add_child(bar)

	# 数值贴右侧
	var val := Util.label("", 12, Color(0.90, 0.87, 0.78))
	val.position = Vector2(220, y - 1)
	val.size = Vector2(88, 20)
	val.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_panel.add_child(val)

	if tag == "气血":
		_hp_text = val
	elif tag == "内力":
		_mp_text = val
	return bar


# ---------------------------------------------------------------------
#  刷新
# ---------------------------------------------------------------------
func _refresh() -> void:
	var g := get_node_or_null("/root/Game")
	if g == null or g.gs == null:
		return
	var gs = g.gs
	var max_hp := int(gs.max_hp)
	var max_mp := int(gs.max_mp)
	var hp := int(gs.hp)
	var mp := int(gs.mp)

	_name_label.text = String(gs.player_name)
	_level_label.text = "等级 %d" % int(gs.level)

	_hp_bar.max_value = maxi(1, max_hp)
	_hp_bar.value = hp
	_hp_text.text = "%d/%d" % [hp, max_hp]
	_mp_bar.max_value = maxi(1, max_mp)
	_mp_bar.value = mp
	_mp_text.text = "%d/%d" % [mp, max_mp]

	# 与 GameState.add_exp 的升级曲线保持一致（level * 100）
	var need := int(gs.level) * 100
	_exp_bar.max_value = maxi(1, need)
	_exp_bar.value = mini(int(gs.exp), need)

	_silver_label.text = "银两 %d" % int(gs.silver)

	_refresh_quests()


func _refresh_quests() -> void:
	var g := get_node_or_null("/root/Game")
	if g == null or g.quests == null or not g.quests.has_method("get_active_quests"):
		_quest_panel.visible = false
		_quest_tip.visible = true
		return

	var act: Array = g.quests.get_active_quests()
	if act.is_empty():
		_quest_panel.visible = false
		_quest_tip.visible = true
		return

	_quest_panel.visible = true
	_quest_tip.visible = false

	# 只展示前 3 个任务，避免面板撑爆；每个任务最多 2 条未完成目标
	var lines: Array = []
	var shown := 0
	for q in act:
		if shown >= 3:
			break
		shown += 1
		var qd: Dictionary = q
		lines.append("[color=#e8c46a]◆[/color] [color=#f6e3ac]%s[/color]"
				% String(qd.get("name", "")))
		var objectives: Array = qd.get("objectives", [])
		var obj_shown := 0
		for o in objectives:
			var od: Dictionary = o
			if bool(od.get("done", false)):
				continue                  # 已完成目标不占行
			if obj_shown >= 2:
				lines.append("[color=#8a8577]   …[/color]")
				break
			obj_shown += 1
			var need2 := int(od.get("need", 1))
			var cur := int(od.get("current", 0))
			var suffix := ""
			if need2 > 1:
				suffix = " [color=#8a8577]%d/%d[/color]" % [cur, need2]
			lines.append("[color=#dcd4c0]   · %s[/color]%s"
					% [String(od.get("desc", "")), suffix])
		if obj_shown == 0 and objectives.size() > 0:
			lines.append("[color=#7aa87a]   ✔ 已完成[/color]")

	_quest_hint.text = "\n".join(lines)


func _on_notify(text: String) -> void:
	_last_msg = text
