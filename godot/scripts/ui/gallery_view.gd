extends Control
## =====================================================================
##  图鉴（GameMenuDesign §6 强制规范）
##
##  三分类：角色 / 道具 / 武学 —— 各自独立 Tab，不得合并
##  卡片：上图下名，两段式；立绘区 ≥ 卡片高 75%
##  悬浮：**只在图片区**触发浮层，角色卡弹简介、道具卡弹属性、武学卡弹效果
##  未解锁：显示剪影 + ???，且不弹真实简介
##  数据：全部来自 godot/data/*.json，禁止在 UI 里硬编码条目
## =====================================================================

const Util = preload("res://scripts/core/util.gd")

const CARD_W := 104.0
const CARD_H := 132.0
const IMG_RATIO := 0.76          # 立绘区占卡片高度比例（≥0.75）
const GAP := 10.0
const COLS := 6
const VIEW_W := 690.0          # 6*(104+10)-10
const GRID_H := 430.0          # 网格可视高度，超出的滚动

const THEME := {
	"text": Color(0.90, 0.87, 0.80),
	"dim": Color(0.62, 0.58, 0.50),
	"accent": Color("f0d18a"),
	"accent_dim": Color("9c7c2e"),
	"panel": Color(0.09, 0.08, 0.07, 0.90),
}

var _lang := "zh"
var _tab := "char"
var _grid: GridContainer
var _scroll: ScrollContainer
var _tip: PanelContainer
var _tip_title: Label
var _tip_body: Label
var _tip_timer: Timer
var _root: Control = null

# 解锁判定：用 GameState 的 flags 推导，未探索则显示 ???
var _unlocked_ids: Dictionary = {}


func build(tab: String, lang: String, tab_bar: HBoxContainer, menu_root: Control) -> void:
	_tab = tab
	_lang = lang
	_root = menu_root
	set_anchors_preset(Control.PRESET_FULL_RECT)
	# ★ 顺序很重要：_refresh_unlocked() 必须先跑，
	#   否则 _build_tab_bar 里的 _count_unlocked 读到空字典，Tab 会显示 0/N。
	_refresh_unlocked()
	_build_tab_bar(tab_bar)
	_build_tip()
	_build_grid()


func _t(zh: String, en: String) -> String:
	return en if _lang == "en" else zh


# ---------------------------------------------------------------------
#  Tab
# ---------------------------------------------------------------------
func _build_tab_bar(bar: HBoxContainer) -> void:
	for c in bar.get_children():
		c.queue_free()
	var data := _load("char")
	var data_item := _load("item")
	var data_skill := _load("skill")
	var tabs := [
		{"key": "char", "zh": "角色", "en": "Characters", "cur": _count_unlocked(data), "all": data.size()},
		{"key": "item", "zh": "道具", "en": "Items", "cur": _count_unlocked(data_item), "all": data_item.size()},
		{"key": "skill", "zh": "武学", "en": "Skills", "cur": _count_unlocked(data_skill), "all": data_skill.size()},
	]
	for t in tabs:
		var d: Dictionary = t
		var is_cur := String(d["key"]) == _tab
		var b := Button.new()
		b.name = "Tab_" + String(d["key"])
		b.text = "%s %d/%d" % [
			_t(String(d["zh"]), String(d["en"])), int(d["cur"]), int(d["all"])]
		b.flat = true
		b.add_theme_font_size_override("font_size", 17)
		b.add_theme_color_override("font_color", THEME["accent"] if is_cur else THEME["dim"])
		b.add_theme_color_override("font_hover_color", THEME["accent"])
		for st in ["normal", "hover", "pressed", "focus", "disabled"]:
			b.add_theme_stylebox_override(st, Util.box(Color(0, 0, 0, 0)))
		# 当前 tab 下方加一条强调线
		var sb := Util.box(Color(0, 0, 0, 0), THEME["accent"] if is_cur else Color(0, 0, 0, 0), 0, 2)
		sb.border_width_bottom = 2
		sb.border_width_top = 0
		sb.border_width_left = 0
		sb.border_width_right = 0
		sb.content_margin_bottom = 4
		b.add_theme_stylebox_override("normal", sb)
		var key := String(d["key"])
		b.pressed.connect(func():
			if _root != null and _root.has_method("set_tab"):
				_root.set_tab(key)
		)
		bar.add_child(b)


# ---------------------------------------------------------------------
#  数据（唯一来源：data/*.json）
# ---------------------------------------------------------------------
func _load(kind: String) -> Array:
	var g := get_node_or_null("/root/Game")
	if g == null or g.db == null:
		return []
	var out: Array = []
	match kind:
		"char":
			# 角色图鉴 = NPC + 敌人
			for id in g.db.list_npcs():
				var d: Dictionary = g.db.get_npc(String(id))
				if d.is_empty():
					continue
				d["_kind"] = "npc"
				out.append(d)
			for id in g.db.list_enemies():
				var d2: Dictionary = g.db.get_enemy(String(id))
				if d2.is_empty():
					continue
				d2["_kind"] = "enemy"
				out.append(d2)
		"item":
			for id in g.db.list_items():
				var d3: Dictionary = g.db.get_item(String(id))
				if d3.is_empty():
					continue
				out.append(d3)
		"skill":
			for id in g.db.list_skills():
				var d4: Dictionary = g.db.get_skill(String(id))
				if d4.is_empty():
					continue
				out.append(d4)
	return out


## 解锁进度：地图上出现过的场景 / 已获得过的物品 / 学过的招式
func _refresh_unlocked() -> void:
	_unlocked_ids.clear()
	var g := get_node_or_null("/root/Game")
	if g == null or g.gs == null:
		return
	# 角色：见过即可（简化：所有村内 NPC 默认已解锁，敌人需击杀记录）
	for id in g.db.list_npcs():
		_unlocked_ids[String(id)] = true
	for id in g.db.list_enemies():
		var eid := String(id)
		_unlocked_ids[eid] = bool(g.gs.get_flag("met_" + eid)) or _any_kill_flag(eid)
	# 道具：背包里有过
	for id in g.db.list_items():
		var iid := String(id)
		_unlocked_ids[iid] = g.gs.get_item_count(iid) > 0
	# 武学：默认主角会的四个已解锁
	for id in g.db.list_skills():
		_unlocked_ids[String(id)] = true


func _any_kill_flag(eid: String) -> bool:
	var g := get_node_or_null("/root/Game")
	if g == null or g.gs == null:
		return false
	# 打过对应遭遇就算见过
	if eid.contains("yegou") and g.gs.get_flag("forest_dogs_done"):
		return true
	if eid.contains("shanzei") and g.gs.get_flag("forest_zhencha_done"):
		return true
	if eid.contains("toumu") and g.gs.get_flag("boss_defeated"):
		return true
	return false


func _is_unlocked(d: Dictionary) -> bool:
	var id := String(d.get("id", ""))
	return bool(_unlocked_ids.get(id, false))


func _count_unlocked(list: Array) -> int:
	var n := 0
	for d in list:
		if _is_unlocked(d):
			n += 1
	return n


# ---------------------------------------------------------------------
#  网格 + 卡片
# ---------------------------------------------------------------------
func _build_grid() -> void:
	if _scroll != null and is_instance_valid(_scroll):
		_scroll.queue_free()
	# 限高 + 滚动：角色有 17 个，一屏放不下，
	# 直接摊开会把"返回"按钮顶到卡片下面去。
	_scroll = ScrollContainer.new()
	_scroll.name = "GridScroll"
	_scroll.custom_minimum_size = Vector2(VIEW_W, GRID_H)
	_scroll.size = Vector2(VIEW_W, GRID_H)
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
	_scroll.add_theme_stylebox_override("panel", Util.box(Color(0, 0, 0, 0)))
	add_child(_scroll)

	_grid = GridContainer.new()
	_grid.name = "Grid"
	_grid.columns = COLS
	_grid.add_theme_constant_override("h_separation", int(GAP))
	_grid.add_theme_constant_override("v_separation", int(GAP))
	_scroll.add_child(_grid)

	var list := _load(_tab)
	if list.is_empty():
		var empty := Util.label(_t("尚未收集任何条目", "Nothing collected yet"), 17, THEME["dim"])
		empty.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		empty.custom_minimum_size = Vector2(VIEW_W, 80)
		_grid.add_child(empty)
		return

	for d in list:
		_grid.add_child(_make_card(d))


func _make_card(d: Dictionary) -> Control:
	var unlocked := _is_unlocked(d)

	var card := PanelContainer.new()
	card.name = "Card_" + String(d.get("id", "?"))
	card.custom_minimum_size = Vector2(CARD_W, CARD_H)
	card.add_theme_stylebox_override("panel",
		Util.box(THEME["panel"], THEME["accent_dim"] if unlocked else Color(0.22, 0.21, 0.19), 6, 1))

	var vb := VBoxContainer.new()
	vb.add_theme_constant_override("separation", 0)
	card.add_child(vb)

	# 上半：立绘区（占 ≥76% 高）
	var img_h := CARD_H * IMG_RATIO - 4.0
	var img_holder := Control.new()
	img_holder.name = "ImgArea"
	img_holder.custom_minimum_size = Vector2(CARD_W - 8, img_h)
	img_holder.mouse_filter = Control.MOUSE_FILTER_STOP   # 只有这里触发浮层
	vb.add_child(img_holder)

	var tex := _texture_for(d)
	if tex != null and unlocked:
		var tr := TextureRect.new()
		tr.texture = tex
		tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		tr.set_anchors_preset(Control.PRESET_FULL_RECT)
		if tr.has_method("set_anchors_and_offsets_preset"):
			tr.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
		img_holder.add_child(tr)
	else:
		# 未解锁：占位剪影 + 问号
		var sil := ColorRect.new()
		sil.color = Color(0.14, 0.13, 0.13, 0.95)
		sil.set_anchors_preset(Control.PRESET_FULL_RECT)
		if sil.has_method("set_anchors_and_offsets_preset"):
			sil.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		sil.mouse_filter = Control.MOUSE_FILTER_IGNORE
		img_holder.add_child(sil)
		var q := Util.label("?", 40, Color(0.36, 0.34, 0.31))
		q.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		q.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		q.set_anchors_preset(Control.PRESET_FULL_RECT)
		if q.has_method("set_anchors_and_offsets_preset"):
			q.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		q.mouse_filter = Control.MOUSE_FILTER_IGNORE
		img_holder.add_child(q)

	# 下半：名称（紧凑单行居中）
	var name_text := String(d.get("name", "???")) if unlocked else "???"
	var nl := Util.label(name_text, 14, THEME["text"] if unlocked else Color(0.42, 0.40, 0.37))
	nl.name = "NameLabel"
	nl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	nl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	nl.custom_minimum_size = Vector2(CARD_W - 8, 0)
	nl.clip_text = true
	nl.mouse_filter = Control.MOUSE_FILTER_IGNORE   # 名称区不触发浮层
	vb.add_child(nl)

	# 悬浮反馈 + 浮层（只在图片区）
	img_holder.mouse_entered.connect(func(): _card_hover(card, d, unlocked, true))
	img_holder.mouse_exited.connect(func(): _card_hover(card, d, unlocked, false))

	return card


func _texture_for(d: Dictionary) -> Texture2D:
	for key in ["portrait", "sprite", "icon"]:
		if d.has(key):
			var t := Util.tex(String(d[key]))
			if t != null:
				return t
	return null


func _card_hover(card: PanelContainer, d: Dictionary, unlocked: bool, on: bool) -> void:
	if not is_instance_valid(card):
		return
	if card.pivot_offset == Vector2.ZERO:
		card.pivot_offset = card.size * 0.5
	var tw := create_tween()
	tw.tween_property(card, "scale", Vector2.ONE * (1.05 if on else 1.0), 0.12)

	if on:
		# 延迟 0.15s 再显示，避免划过闪成一串
		_tip_timer.start()
		_pending_tip = {"data": d, "unlocked": unlocked}
	else:
		_tip_timer.stop()
		_hide_tip()


var _pending_tip: Dictionary = {}


# ---------------------------------------------------------------------
#  浮层（跟随鼠标，边缘翻转，z 最高）
# ---------------------------------------------------------------------
func _build_tip() -> void:
	_tip = PanelContainer.new()
	_tip.name = "GalleryTooltip"
	_tip.visible = false
	_tip.z_index = 4096
	_tip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_tip.custom_minimum_size = Vector2(230, 0)
	var sb := Util.box(Color(0.06, 0.06, 0.07, 0.97), THEME["accent"], 8, 1)
	sb.content_margin_left = 12
	sb.content_margin_right = 12
	sb.content_margin_top = 10
	sb.content_margin_bottom = 10
	_tip.add_theme_stylebox_override("panel", sb)
	# 挂到最高层，不被卡片遮挡
	var cl := CanvasLayer.new()
	cl.name = "TooltipLayer"
	cl.layer = 128
	add_child(cl)
	cl.add_child(_tip)

	var vb := VBoxContainer.new()
	vb.add_theme_constant_override("separation", 6)
	_tip.add_child(vb)

	_tip_title = Util.label("", 16, THEME["accent"])
	vb.add_child(_tip_title)

	_tip_body = Util.label("", 13, THEME["text"])
	_tip_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_tip_body.custom_minimum_size = Vector2(206, 0)
	vb.add_child(_tip_body)

	_tip_timer = Timer.new()
	_tip_timer.one_shot = true
	_tip_timer.wait_time = 0.15
	_tip_timer.timeout.connect(_show_pending_tip)
	add_child(_tip_timer)


func _show_pending_tip() -> void:
	if _pending_tip.is_empty():
		return
	var d: Dictionary = _pending_tip.get("data", {})
	var unlocked: bool = bool(_pending_tip.get("unlocked", false))

	if not unlocked:
		_tip_title.text = "???"
		_tip_body.text = _t("尚未解锁", "Locked")
	else:
		_tip_title.text = String(d.get("name", ""))
		_tip_body.text = _tip_text_for(d)

	_tip.visible = true
	_tip.reset_size()
	_position_tip()


func _tip_text_for(d: Dictionary) -> String:
	var kind := String(d.get("_kind", ""))
	var lines: Array = []

	if d.has("title"):
		lines.append(String(d["title"]))
	if d.has("level"):
		lines.append(_t("等级 %d" % int(d["level"]), "Lv %d" % int(d["level"])))
	if d.has("hp") and d.has("atk"):
		lines.append("气血 %d  攻击 %d  防御 %d" % [int(d["hp"]), int(d["atk"]), int(d.get("def", 0))])
	if d.has("element"):
		lines.append("属性 " + _element_name(String(d["element"])))
	if d.has("desc"):
		lines.append(String(d["desc"]))
	if d.has("power"):
		var pw := int(d["power"])
		if pw > 0:
			lines.append("威力 %d  内力 %d" % [pw, int(d.get("mp_cost", 0))])
		else:
			lines.append("辅助招式  内力 %d" % int(d.get("mp_cost", 0)))
	if d.has("type") and kind == "":
		lines.append("类型 " + String(d["type"]))
	if d.has("price"):
		lines.append("价格 %d 文" % int(d["price"]))
	if d.has("heal_hp") and int(d["heal_hp"]) > 0:
		lines.append("回复气血 %d" % int(d["heal_hp"]))
	if d.has("heal_mp") and int(d["heal_mp"]) > 0:
		lines.append("回复内力 %d" % int(d["heal_mp"]))
	if lines.is_empty():
		lines.append(_t("（暂无更多信息）", "(No further info)"))
	return "\n".join(lines)


func _element_name(e: String) -> String:
	match e:
		"gang": return "刚"
		"rou": return "柔"
		"xun": return "迅"
	return e


func _position_tip() -> void:
	var mp := get_global_mouse_position()
	var vp := get_viewport_rect().size
	var sz := _tip.size
	var x := mp.x + 18.0
	var y := mp.y + 16.0
	# 靠近右/下边缘时翻转
	if x + sz.x > vp.x - 8.0:
		x = mp.x - sz.x - 18.0
	if y + sz.y > vp.y - 8.0:
		y = mp.y - sz.y - 16.0
	x = clampf(x, 8.0, maxf(8.0, vp.x - sz.x - 8.0))
	y = clampf(y, 8.0, maxf(8.0, vp.y - sz.y - 8.0))
	_tip.position = Vector2(x, y)


func _process(_delta: float) -> void:
	if _tip != null and _tip.visible:
		_position_tip()


func _hide_tip() -> void:
	if _tip != null:
		_tip.visible = false
	_pending_tip = {}
