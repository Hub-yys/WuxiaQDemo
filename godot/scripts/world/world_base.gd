extends Node2D
## 探索场景基类（Village / Forest / Shrine 共用）
## 负责：建地面、建玩家、NPC 生成与交互、对话播放、触发区、淡入、任务上报。
## 子类只需要 override `_build_world()` 描述地图内容。

const Util = preload("res://scripts/core/util.gd")
const Chibi = preload("res://scripts/core/chibi_sprite.gd")
const GroundScript = preload("res://scripts/world/world_ground.gd")
const PlayerScene = preload("res://scenes/Player.tscn")
const DLG_SCRIPT = preload("res://scripts/ui/dialogue_box.gd")

const TILE := 64.0
## NPC 在屏幕上的标准身高（像素）。HD 立绘 400px 高 → 缩到 160，
## 与主角（LEGACY_FRAME_H = 160）对齐；个体差异再乘 npcs.json 里的 scale。
const NPC_DISPLAY_H := 160.0
## NPC 脚底落在节点下方多少像素：与脚下阴影（30）/碰撞体（26）对齐。
const NPC_FOOT_Y := 28.0

var map_w := 40
var map_h := 30
var ground_kind := "grass"
var world_seed := 1

var ground: Variant
var player: Variant
var npc_root: Node2D
var props_solid: StaticBody2D

## 出生点：name -> Vector2(像素)
var spawns: Dictionary = {}
var default_spawn := "start"

## 已生成的 NPC：id -> Node2D
var npcs: Dictionary = {}

# 对话卡死兜底：记录玩家被冻住的持续时长
var _frozen_since: float = 0.0

var _dialogue_box: Control = null
var _near_interactable: Node = null
var _hint_label: Label
var _prompt_panel: Panel
var _transitioning := false
var _bgm_done := false

# --- 实时战斗 ---
var _rt_layer: Node2D = null
var _rt_system: Object = null
var combat_active := false


func _ready() -> void:
	ground_kind = _default_ground()
	_configure_map()
	_build_ground()
	_build_npcs()
	_build_player()
	_build_ui()
	_build_triggers()
	_build_extras()      # 子类的采集点 / 鸡 / 遭遇区 / 场景入口
	_build_ambient()

	# 出生点
	var g := get_node_or_null("/root/Game")
	var spawn_key := default_spawn
	if g != null and String(g.next_spawn) != "":
		spawn_key = String(g.next_spawn)
		g.next_spawn = ""
	if player != null:
		player.position = spawns.get(spawn_key, spawns.get(default_spawn, Vector2(320, 320)))
		# 把相机限制在地图内，避免走到边缘看到世界之外的黑边
		if player.has_method("set_camera_limits"):
			player.set_camera_limits(Vector2(float(map_w) * TILE, float(map_h) * TILE))

	# 场景开场淡入
	if g != null and g.has_method("_fade_to"):
		pass  # Game 自己会处理淡入
	# 进入场景上报（任务 kind=visit 可用）
	_report("visit", scene_key())

	# 自动接着播放的对话（战斗中胜利后剧情续接）
	if g != null and String(g.post_dialogue) != "":
		var d: String = String(g.post_dialogue)
		g.post_dialogue = ""
		await get_tree().create_timer(0.35).timeout
		start_dialogue(d)


# ---------------------------------------------------------------------
#  子类可 override
# ---------------------------------------------------------------------
func _default_ground() -> String:
	return "ground"


func _configure_map() -> void:
	map_w = 40
	map_h = 30
	world_seed = 1
	spawns = {"start": Vector2(20 * TILE, 15 * TILE)}


## 子类在这里铺地图：调用 ground.configure / ground.add_prop / ground.overrides
func _build_world(g: Node2D) -> void:
	pass


## 场景标识（用于任务/存档）
func scene_key() -> String:
	return "world"


## 地图实际像素尺寸（供相机边界等使用）
func get_map_pixel_size() -> Vector2:
	return Vector2(float(map_w) * TILE, float(map_h) * TILE)


## 子类可 override：生成额外物件（采集点、鸡、遭遇区）
func _build_extras() -> void:
	pass


# ---------------------------------------------------------------------
#  地面
# ---------------------------------------------------------------------
func _build_ground() -> void:
	ground = GroundScript.new()
	ground.name = "Ground"
	ground.configure(map_w, map_h, ground_kind, world_seed)
	_build_world(ground)      # 子类填充 overrides / props
	add_child(ground)         # configure 后再入树，_ready 才会用上正确参数


# ---------------------------------------------------------------------
#  NPC
# ---------------------------------------------------------------------
func _build_npcs() -> void:
	npc_root = Node2D.new()
	npc_root.name = "NPCs"
	add_child(npc_root)

	var g := get_node_or_null("/root/Game")
	if g == null or g.db == null:
		return
	var ids: Array = g.db.list_npcs()
	var here := scene_key()
	for nid in ids:
		var npc: Dictionary = g.db.get_npc(String(nid))
		if npc.is_empty():
			continue
		if bool(npc.get("hidden", false)):
			continue
		# 按场景归属过滤：npcs.json 里的 scene 字段缺省视为 village。
		# 没有这层过滤时，所有 NPC 会在每个场景都生成
		# （破庙里挤着柳伯/小二/孙嫂/药婆，就是漏了这个判断）。
		var npc_scene := String(npc.get("scene", "village"))
		if npc_scene != "" and npc_scene != here:
			continue
		if bool(npc.get("hidden", false)):
			continue
		var node := _make_npc_node(String(nid), npc)
		if node != null:
			npc_root.add_child(node)
			npcs[String(nid)] = node


func _make_npc_node(nid: String, npc: Dictionary) -> Node2D:
	var pos: Array = npc.get("pos", [0, 0])
	var cell := Vector2(float(pos[0]) if pos.size() > 0 else 0.0,
			float(pos[1]) if pos.size() > 1 else 0.0)
	# 若超出本场景范围，就不放
	if cell.x < 0 or cell.y < 0 or cell.x >= map_w or cell.y >= map_h:
		return null

	var root := Node2D.new()
	root.name = "NPC_" + nid
	root.position = Vector2(cell.x * TILE + TILE * 0.5, cell.y * TILE + TILE * 0.5)
	# 与装饰件/玩家用同一个 y-sort 公式，保证遮挡关系一致。
	# z_as_relative 关掉，避免被父节点（Village 根，z=0）或任何祖先的 z 二次偏移。
	# 基准用脚底（+NPC_FOOT_Y），和玩家（position.y + FOOT_Y）、道具（贴图底边）一致。
	root.z_as_relative = false
	root.z_index = GroundScript.ysort_z(root.position.y + NPC_FOOT_Y)
	root.set_meta("npc_id", nid)
	root.set_meta("npc_data", npc)
	root.set_meta("dialogue_id", String(npc.get("dialogue", "")))
	root.add_to_group("interactable")

	# 小人（单帧尺寸由 chibi_sprite.gd 自动推导，不写死 96×120）
	var npc_sprite_path := String(npc.get("sprite", ""))
	var spr_tex := Chibi.make_texture(npc_sprite_path, "down", 0)
	# 脚底锚点：贴图中心在节点原点（centered），要脚底落在 NPC_FOOT_Y 就得按帧高反推 offset。
	var npc_fh := float(Chibi.frame_size_of(npc_sprite_path).y)
	# 屏幕尺寸锁死：立绘分辨率只是画质旋钮，显示高度恒为 NPC_DISPLAY_H。
	var npc_data_scale := float(npc.get("scale", 1.0))
	var npc_scale := NPC_DISPLAY_H / npc_fh * npc_data_scale
	var disp_h := NPC_DISPLAY_H * npc_data_scale
	# offset 是帧内像素坐标，会跟着 scale 缩放，所以先除以 npc_scale。
	# +8：hd_character.py 的 fit_cell() 把内容底边放在 cell_h - 8。
	var foot_y := NPC_FOOT_Y / npc_scale - npc_fh * 0.5 + 8.0
	var spr := AnimatedSprite2D.new()
	spr.name = "Sprite"
	spr.offset = Vector2(0, foot_y)
	if spr_tex != null:
		# 单帧贴图 + 轻微上下浮动（NPC 呼吸感）
		spr.visible = false
		var st := Sprite2D.new()
		st.name = "Body"
		st.texture = spr_tex
		st.offset = Vector2(0, foot_y)
		st.scale = Vector2(npc_scale, npc_scale)
		root.add_child(st)
		var bob := create_tween().set_loops()
		var by := st.offset.y
		var bd := 1.3 + randf() * 0.6
		bob.tween_property(st, "offset:y", by - 2.5 / npc_scale, bd).set_trans(Tween.TRANS_SINE)
		bob.tween_property(st, "offset:y", by, bd).set_trans(Tween.TRANS_SINE)
	else:
		# 缺图用色块小人
		var r := ColorRect.new()
		r.color = _npc_fallback_color(nid)
		r.size = Vector2(40, 62)
		r.position = Vector2(-20, -58)
		r.mouse_filter = Control.MOUSE_FILTER_IGNORE
		root.add_child(r)
		spr.visible = false
	root.add_child(spr)

	# 阴影
	var sh := Node2D.new()
	var poly := Polygon2D.new()
	var pts := PackedVector2Array()
	for i in 16:
		var a := TAU * float(i) / 16.0
		pts.append(Vector2(cos(a) * 18.0, 30.0 + sin(a) * 7.0))
	poly.polygon = pts
	poly.color = Color(0, 0, 0, 0.26)
	sh.add_child(poly)
	root.add_child(sh)

	# 碰撞（挡路）
	var body := StaticBody2D.new()
	body.collision_layer = 1
	body.collision_mask = 0
	var cs := CollisionShape2D.new()
	var circle := CircleShape2D.new()
	circle.radius = 18.0
	cs.shape = circle
	cs.position = Vector2(0, 26)
	body.add_child(cs)
	root.add_child(body)

	# 头顶名字标签
	# 注意：Label 是 Control，挂在 Node2D 下时 position/size 需要显式给，
	#       而且 Control 的 z_index 不参与 Node2D 的排序 —— 所以给一个较大的 z_index 保证在最上层。
	#
	# ⚠️ 纵向位置必须避开角色本体：头顶在 NPC_FOOT_Y - disp_h，标签一律按这个基准往上排，
	#    写死数值会在换了立绘/身高（阿禾 0.78、独眼豹 1.12）后压到头发或胸口上。
	var head_top := NPC_FOOT_Y - disp_h
	var nl := Util.label(String(npc.get("name", nid)), 18, Util.GOLD_LIGHT)
	nl.name = "NameTag"
	nl.position = Vector2(-80, head_top - 38.0)
	nl.size = Vector2(160, 26)
	nl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	nl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	nl.z_index = 500
	nl.add_theme_constant_override("outline_size", 6)
	root.add_child(nl)

	# 标题（小字，副标题）：只在玩家靠近时显示，避免远景一堆文字糊住角色
	var title := String(npc.get("title", ""))
	if title != "":
		var tl := Util.label(title, 13, Color(0.78, 0.74, 0.62))
		tl.name = "TitleTag"
		tl.position = Vector2(-90, head_top - 62.0)
		tl.size = Vector2(180, 20)
		tl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		tl.modulate.a = 0.7
		tl.visible = false
		root.add_child(tl)

	# 头顶「E 对话」提示（靠近才显示）
	var hint := Util.label("[E] 交谈", 16, Util.GOLD)
	hint.name = "InteractHint"
	hint.position = Vector2(-60, head_top - 22.0)
	hint.size = Vector2(120, 22)
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	hint.visible = false
	root.add_child(hint)

	return root


func _setup_npc_frames(spr: AnimatedSprite2D, frames: Array) -> void:
	var sf := SpriteFrames.new()
	if sf.has_animation("default"):
		sf.remove_animation("default")
	var dirs := {"down": 0, "left": 1, "right": 2, "up": 3}
	for dname in dirs.keys():
		var row: int = dirs[dname]
		sf.add_animation(dname)
		sf.set_animation_speed(dname, 6.0)
		if row < frames.size():
			for t in frames[row]:
				if t != null:
					sf.add_frame(dname, t)
		if sf.get_frame_count(dname) == 0 and not frames.is_empty():
			var fr: Array = frames[0]
			if not fr.is_empty() and fr[0] != null:
				sf.add_frame(dname, fr[0])
	spr.sprite_frames = sf
	if sf.has_animation("down") and sf.get_frame_count("down") > 0:
		spr.play("down")
		spr.visible = true


func _npc_fallback_color(nid: String) -> Color:
	var palette := {
		"liubo": Color("7a6a4a"), "ahe": Color("8a5a3a"), "xiaoer": Color("7a7a8a"),
		"laotie": Color("5a4a3a"), "yaopo": Color("6a5a6a"), "sunsao": Color("8a6a5a"),
		"duyanbao": Color("7a2a2a"),
	}
	return palette.get(nid, Color("666666"))


# ---------------------------------------------------------------------
#  玩家
# ---------------------------------------------------------------------
func _build_player() -> void:
	player = PlayerScene.instantiate()
	if player == null:
		# Player.tscn 不存在时现场拼一个，保证永远能跑
		player = load("res://scripts/world/player.gd").new()
	player.name = "Player"
	add_child(player)


# ---------------------------------------------------------------------
#  UI（提示条 / 交互提示）
# ---------------------------------------------------------------------
func _build_ui() -> void:
	var layer := CanvasLayer.new()
	layer.name = "WorldUI"
	layer.layer = 40
	add_child(layer)

	var hint := Util.label("WASD 移动     E/空格 交谈     Tab 任务     Esc 菜单", 15,
			Color(0.88, 0.84, 0.72))
	hint.name = "KeyHint"
	hint.position = Vector2(16, 684)
	hint.size = Vector2(760, 22)
	layer.add_child(hint)
	_hint_label = hint

	# 底部半透明底条，避免文字压在草地边缘看不清。
	# 不能用一块 42px 高的纯色 ColorRect —— 它叠在后处理暗角上会变成
	# 一整条死黑带（实测 688..719 行亮度 <12）。改用向上渐隐的贴图：
	# 顶部透明、只有底部一点点压暗，视觉上是自然的阴影过渡。
	var hint_bar := TextureRect.new()
	hint_bar.texture = _hint_gradient_tex()
	hint_bar.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	hint_bar.stretch_mode = TextureRect.STRETCH_SCALE
	hint_bar.position = Vector2(0, 648)
	hint_bar.size = Vector2(1280, 72)
	hint_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layer.add_child(hint_bar)
	layer.move_child(hint_bar, hint.get_index())   # 底条在文字下面

	# 场景名（左上飘一会就淡出）
	var sname := _scene_display_name()
	if sname != "":
		var sn := Util.label(sname, 30, Util.GOLD_LIGHT)
		sn.name = "SceneName"
		sn.position = Vector2(560, 40)
		sn.size = Vector2(320, 44)
		sn.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		sn.modulate.a = 0.0
		layer.add_child(sn)
		var tw := create_tween()
		tw.tween_property(sn, "modulate:a", 1.0, 0.6)
		tw.tween_interval(1.4)
		tw.tween_property(sn, "modulate:a", 0.0, 1.0)
		tw.tween_callback(sn.queue_free)


func _scene_display_name() -> String:
	return ""


## 底部提示条的背景：128x72 的竖直渐变，顶部全透明、底部 0.55 黑，
## 中间用平方曲线过渡。缓存成静态变量，避免每个场景重算。
static var _hint_grad: ImageTexture = null

static func _hint_gradient_tex() -> ImageTexture:
	if _hint_grad != null:
		return _hint_grad
	var h := 72
	var img := Image.create(1, h, false, Image.FORMAT_RGBA8)
	for y in range(h):
		var t := float(y) / float(h - 1)
		var a := 0.55 * pow(t, 1.6)
		img.set_pixel(0, y, Color(0.03, 0.03, 0.04, a))
	_hint_grad = ImageTexture.create_from_image(img)
	return _hint_grad


func _build_triggers() -> void:
	pass


func _build_ambient() -> void:
	pass


# ---------------------------------------------------------------------
#  交互
# ---------------------------------------------------------------------
func _process(delta: float) -> void:
	# 无论是否在转场，都先做一次"玩家不应被冻"的兜底检查，
	# 避免任何异常路径导致人物永久不能动。
	_guard_player_freeze()

	# 二级兜底：如果玩家被冻超过 8 秒且这段时间内对话没有任何推进，
	# 强制解冻（防止任何未预料的死锁把玩家永久卡住）。
	if player != null and player.has_method("freeze"):
		if not bool(player.get("can_move")):
			_frozen_since += delta
			if _frozen_since > 8.0:
				push_warning("[WorldBase] 玩家被冻超过 8 秒，强制解冻")
				if _dialogue_box != null and is_instance_valid(_dialogue_box):
					_dialogue_box.queue_free()
					_dialogue_box = null
				player.freeze(false)
				_frozen_since = 0.0
		else:
			_frozen_since = 0.0

	if _transitioning:
		return

	# 实时战斗中：不弹交互提示、不响应对话键，避免和 J/K/L 抢输入
	if combat_active:
		return

	# 交互提示：找最近的可交互对象
	var best: Node = null
	var best_d := 78.0
	if player != null:
		for n in _interactables():
			if not is_instance_valid(n):
				continue
			var d: float = player.position.distance_to(n.position)
			if d < best_d:
				best_d = d
				best = n
	if best != _near_interactable:
		_show_interact_hint(_near_interactable, false)
		_near_interactable = best
		_show_interact_hint(_near_interactable, true)

	if _near_interactable != null and player != null and _dialogue_box == null:
		if Util.interact_just():
			_interact(_near_interactable)

	# 任务日志
	if Util.quest_log_just() and _dialogue_box == null:
		_toggle_quest_log()


func _interactables() -> Array:
	var out: Array = []
	out.append_array(get_tree().get_nodes_in_group("interactable"))
	return out


func _show_interact_hint(n: Node, on: bool) -> void:
	if n == null or not is_instance_valid(n):
		return
	var h := n.get_node_or_null("InteractHint")
	if h is Label:
		(h as Label).visible = on
	# 称号跟着提示一起显隐：远景不显示，靠近才出来
	var t := n.get_node_or_null("TitleTag")
	if t is Label:
		(t as Label).visible = on


func _interact(n: Node) -> void:
	if n.has_method("on_interact"):
		n.call("on_interact")
		return
	var door := String(n.get_meta("door_scene", ""))
	if door != "":
		_use_door(door, String(n.get_meta("door_spawn", "")))
		return
	var dlg := String(n.get_meta("dialogue_id", ""))
	if dlg == "":
		return
	start_dialogue(dlg)


## 门口进出：切换到目标场景并指定落点（spawns 里有对应 key）
func _use_door(scene_key: String, spawn: String) -> void:
	if _transitioning:
		return
	var g := get_node_or_null("/root/Game")
	if g == null:
		return
	_transitioning = true
	g.goto_scene_key(scene_key, spawn)


# ---------------------------------------------------------------------
#  对话
# ---------------------------------------------------------------------
func start_dialogue(dialogue_id: String, done_cb: Callable = Callable()) -> void:
	if dialogue_id == "":
		return
	if _dialogue_box != null and is_instance_valid(_dialogue_box):
		return
	if player != null and player.has_method("freeze"):
		player.freeze(true)

	var box = DLG_SCRIPT.new()
	box.set_anchors_preset(Control.PRESET_FULL_RECT)
	if box.has_method("set_anchors_and_offsets_preset"):
		box.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	# world_base 是 Node2D，直接 add_child 会让 UI 继承 Camera2D 的 zoom，
	# screen_transform 变成 0.8 缩放版、global_rect 的 size 归零 ——
	# 对话框对玩家完全不可见。所以先挂到根，再让 ensure_canvas 把它
	# reparent 到一个 CanvasLayer 下（幂等：已有 CanvasLayer 祖先就什么都不做）。
	add_child(box)
	Util.ensure_canvas(box, 70)
	_dialogue_box = box
	box.finished.connect(_on_dialogue_finished.bind(done_cb))
	box.play(dialogue_id)


func _on_dialogue_finished(done_cb: Callable) -> void:
	_dialogue_box = null
	if player != null and player.has_method("freeze"):
		player.freeze(false)
	# 对话中可能改了 flag / 接任务，刷新一下提示
	var g := get_node_or_null("/root/Game")
	if g != null:
		for n in npcs.values():
			if is_instance_valid(n):
				_refresh_npc_dialogue(n)
	if done_cb.is_valid():
		done_cb.call_deferred()


## 兜底：每帧检查「对话框已经不存在但玩家还被冻着」的情况并自动解冻。
## 防止任何异常路径（对话节点被意外释放 / 信号丢失）把玩家永久卡住。
func _guard_player_freeze() -> void:
	if player == null or not player.has_method("freeze"):
		return
	var frozen: bool = not bool(player.get("can_move"))
	if not frozen:
		return

	# 条件 1：对话框已经不存在 / 已不可见 -> 必须解冻
	if _dialogue_box == null or not is_instance_valid(_dialogue_box):
		player.freeze(false)
		return
	if not _dialogue_box.visible:
		player.freeze(false)
		return

	# 条件 2：对话框还在，但 Game.dialogue 已经 finished（对话逻辑走完了，
	#         可能是 finished 信号没送到）-> 也要解冻，避免永久卡死。
	var g := get_node_or_null("/root/Game")
	if g != null and g.dialogue != null:
		if bool(g.dialogue.is_finished()):
			# 顺便把残留的对话框关掉
			if _dialogue_box != null and is_instance_valid(_dialogue_box):
				_dialogue_box.queue_free()
				_dialogue_box = null
			player.freeze(false)


## 根据 flag 动态换 NPC 的对话（接任务后 / 完成后的不同台词）
func _refresh_npc_dialogue(n: Node) -> void:
	var g := get_node_or_null("/root/Game")
	if g == null or g.quests == null or g.db == null:
		return
	var nid := String(n.get_meta("npc_id", ""))
	var npc_data: Dictionary = g.db.get_npc(nid)
	var base := String(npc_data.get("dialogue", ""))
	var nxt := _pick_dialogue_for(nid, base, g)
	if nxt != "":
		n.set_meta("dialogue_id", nxt)


func _pick_dialogue_for(nid: String, base: String, g: Node) -> String:
	var qs: Object = g.quests
	# 各 NPC 的进度分支
	match nid:
		"sunsao":
			if qs.get_quest_state("side_chicken") == "ready" or qs.get_quest_state("side_chicken") == "completed":
				return "sunsao_done" if qs.get_quest_state("side_chicken") == "ready" else base
			if qs.get_quest_state("side_chicken") == "active":
				return "sunsao_wait"
		"laotie":
			if qs.get_quest_state("side_ore") == "ready":
				return "laotie_done"
			if qs.get_quest_state("side_ore") == "active":
				return "laotie_wait"
		"yaopo":
			if qs.get_quest_state("side_herb") == "ready":
				return "yaopo_done"
			if qs.get_quest_state("side_herb") == "active":
				return "yaopo_wait"
		"liubo":
			if qs.get_quest_state("main_1") == "ready":
				return "liubo_report"
			if qs.get_quest_state("main_1") == "active":
				return "liubo_progress"
	return base


func _toggle_quest_log() -> void:
	var ql := get_node_or_null("/root/Game/QuestLogInstance")
	if ql != null:
		ql.queue_free()
		return
	var script := load("res://scripts/ui/quest_log.gd")
	if script == null:
		return
	var inst := Control.new()
	inst.set_script(script)
	inst.name = "QuestLogInstance"
	add_child(inst)
	# 同 start_dialogue：Node2D 直接挂 Control 会被相机变换吃掉，必须进 CanvasLayer
	Util.ensure_canvas(inst, 72)
	if inst.has_method("open"):
		inst.call("open")


# ---------------------------------------------------------------------
#  任务上报 / 工具
# ---------------------------------------------------------------------
func _report(kind: String, target: String, count: int = 1) -> void:
	var g := get_node_or_null("/root/Game")
	if g != null and g.has_method("report_event"):
		g.report_event(kind, target, count)


## 添加一个可交互物件（采集点、宝箱、告示等）
# =====================================================================
#  实时战斗（大世界原地开打）
# =====================================================================
## 在当前世界地图上直接开打，不切场景。
## enemy_ids 来自 Game.get_encounter_config()；结束后回调 on_done(victory, result)。
func start_realtime_battle(enemy_ids: Array, on_done: Callable = Callable()) -> void:
	if combat_active:
		return
	var g := get_node_or_null("/root/Game")
	if g == null:
		return
	if not ClassDB.class_exists("CangHaiRTSystem"):
		push_warning("[WorldBase] 实时战斗核心不可用（CangHaiRTSystem 未注册）")
		if on_done.is_valid():
			on_done.call(true, {})
		return

	_rt_system = ClassDB.instantiate("CangHaiRTSystem")
	add_child(_rt_system)
	_rt_system.setup(g.db, g.gs)

	var ppos: Vector2 = player.position if player != null else Vector2(640, 400)
	_rt_system.begin(enemy_ids, ppos)

	var layer_script := load("res://scripts/battle/realtime_layer.gd")
	if layer_script == null:
		push_error("[WorldBase] 缺少 realtime_layer.gd")
		return
	_rt_layer = Node2D.new()
	_rt_layer.name = "RTBattleLayer"
	_rt_layer.set_script(layer_script)
	add_child(_rt_layer)
	_rt_layer.start(_rt_system, self, player)
	_rt_layer.battle_finished.connect(_on_rt_battle_finished.bind(on_done))
	combat_active = true


func _on_rt_battle_finished(victory: bool, result: Dictionary, on_done: Callable) -> void:
	combat_active = false
	if _rt_layer != null and is_instance_valid(_rt_layer):
		_rt_layer = null
	# C++ 系统节点由 layer 释放时留下的引用一并清掉
	if _rt_system != null and is_instance_valid(_rt_system):
		_rt_system.queue_free()
		_rt_system = null
	if on_done.is_valid():
		on_done.call(victory, result)


func set_combat_active(v: bool) -> void:
	combat_active = v


func is_combat_active() -> bool:
	return combat_active


func add_interactable(px_pos: Vector2, dialogue_id: String, tip: String = "[E] 查看",
		color: Color = Color(0.8, 0.7, 0.3), shape: String = "box",
		door_scene: String = "", door_spawn: String = "") -> Node2D:
	var root := Node2D.new()
	root.position = px_pos
	root.z_index = GroundScript.ysort_z(px_pos.y)
	root.set_meta("dialogue_id", dialogue_id)
	if door_scene != "":
		root.set_meta("door_scene", door_scene)
		root.set_meta("door_spawn", door_spawn)
	root.add_to_group("interactable")

	var visual := Node2D.new()
	visual.name = "Visual"
	if shape == "door":
		# 门口地垫：贴地椭圆，不像"色块按钮"
		for r in [Vector2(30, 11), Vector2(22, 7)]:
			var mat := Polygon2D.new()
			var mpts := PackedVector2Array()
			for i in 20:
				var ma := TAU * float(i) / 20.0
				mpts.append(Vector2(cos(ma) * r.x, sin(ma) * r.y))
			mat.polygon = mpts
			mat.color = Color(0.32, 0.22, 0.15, 0.55) if r.x > 25 else Color(0.45, 0.32, 0.22, 0.55)
			visual.add_child(mat)
	elif shape == "glow":
		# 采集点：贴地柔光 + 一株草药贴图。
		#
		# 旧实现是一个 18px 的十二边形纯色块，悬在 y=-12 的空中
		# —— 截图里就是「草地上一颗绿色泡泡糖」，完全不像草药。
		# 现在拆成两层：
		#   ① 贴地椭圆柔光（rx 20 / ry 8，压扁成地面投影的透视形，alpha 0.34）
		#   ② 真实草株贴图（assets/deco/tuft_*.png，底边对齐到 y=+2）
		var glow := Polygon2D.new()
		var gpts := PackedVector2Array()
		for i in 16:
			var ga := TAU * float(i) / 16.0
			gpts.append(Vector2(cos(ga) * 20.0, sin(ga) * 8.0))
		glow.polygon = gpts
		glow.color = Color(color.r, color.g, color.b, 0.34)
		visual.add_child(glow)

		var gtex: Texture2D = null
		for nm in ["tuft_2", "tuft_1", "tuft_3"]:
			gtex = Util.tex("res://assets/deco/%s.png" % String(nm))
			if gtex != null:
				break
		if gtex != null:
			var gs := Sprite2D.new()
			gs.texture = gtex
			gs.centered = false
			var gsc := 0.52
			gs.scale = Vector2(gsc, gsc)
			# offset 是未缩放的本地像素，不要再乘 scale
			var raw: Vector2 = gtex.get_size()
			gs.offset = Vector2(-raw.x * 0.5, -raw.y + 2.0)
			visual.add_child(gs)
	else:
		var r := ColorRect.new()
		r.color = color
		r.size = Vector2(30, 30)
		r.position = Vector2(-15, -30)
		r.mouse_filter = Control.MOUSE_FILTER_IGNORE
		visual.add_child(r)
	root.add_child(visual)

	var hint := Util.label(tip, 15, Util.GOLD)
	hint.name = "InteractHint"
	hint.position = Vector2(-80, -104) if shape == "door" else Vector2(-70, -70)
	hint.z_index = 100          # 提示文字永远压在角色/家具之上
	hint.size = Vector2(140, 20)
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	hint.visible = false
	root.add_child(hint)

	var box := StaticBody2D.new()
	box.collision_layer = 0
	box.collision_mask = 0
	var cs := CollisionShape2D.new()
	var circle := CircleShape2D.new()
	circle.radius = 20.0
	cs.shape = circle
	box.add_child(cs)
	root.add_child(box)

	add_child(root)
	return root


## 区域触发器：进入即触发一次
func add_area_trigger(px_rect: Rect2, on_enter: Callable, once: bool = true) -> Area2D:
	var area := Area2D.new()
	area.collision_layer = 0
	area.collision_mask = 1
	area.monitoring = true
	var cs := CollisionShape2D.new()
	var rect := RectangleShape2D.new()
	rect.size = px_rect.size
	cs.shape = rect
	cs.position = px_rect.position + px_rect.size * 0.5
	area.add_child(cs)
	add_child(area)

	var state := {"fired": false}
	area.body_entered.connect(func(body: Node2D) -> void:
		if body != player:
			return
		if once and state["fired"]:
			return
		state["fired"] = true
		if on_enter.is_valid():
			on_enter.call())
	return area
