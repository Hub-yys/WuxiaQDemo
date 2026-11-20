extends SceneTree
## =====================================================================
##  战斗技能特效截图（开发期辅助）
##
##  用法:
##    godot --path <proj> --resolution 1280x720 \
##          --script res://tests/shot_fx.gd -- <out_dir> [fx_name]
##
##  做的事：进 Battle 场景 → 等开战 → 手动在玩家/敌人位置播放
##          6 种技能特效，每个特效截 3 帧（0/35%/70%），拼成对比图。
##
##  注意：CanvasLayer 下的特效是 Control 坐标系，位置用 _unit_layer 的局部坐标。
## =====================================================================

const OUT_DIR_DEFAULT := "D:/AI WorkSpace/DeepseekSpace/WuxiaQDemo/out_shots/fx"


func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var out_dir := OUT_DIR_DEFAULT
	var only := ""
	if args.size() >= 1:
		out_dir = String(args[0])
	if args.size() >= 2:
		only = String(args[1])

	var waited := 0
	while get_root() == null or get_root().get_node_or_null("Game") == null:
		await process_frame
		waited += 1
		if waited > 400:
			print("[FXSHOT] ERROR: Game autoload never appeared")
			quit(1)
			return

	# 先塞一场战斗数据（一玩家一敌人，方便定位）
	var game = get_root().get_node_or_null("Game")
	if game != null and game.has_method("setup_battle"):
		game.setup_battle(["player"], ["yegou"])
	elif game != null and game.has_method("start_battle"):
		game.start_battle(["player"], ["yegou"])

	var ps := load("res://scenes/battle/Battle.tscn")
	if ps == null:
		print("[FXSHOT] ERROR: battle scene missing")
		quit(1)
		return
	var battle = ps.instantiate()
	get_root().add_child(battle)
	for i in 6:
		await process_frame
	# 等开战演出与单位视图建立
	for i in 90:
		await process_frame

	var layer = battle.get("_unit_layer")
	if layer == null:
		print("[FXSHOT] ERROR: _unit_layer null")
		quit(1)
		return

	# 找一个玩家视图和一个敌人视图的位置
	var views: Dictionary = battle.get("_unit_views")
	if views == null or views.is_empty():
		print("[FXSHOT] ERROR: _unit_views empty")
		quit(1)
		return
	var p_at := Vector2(360, 380)
	var e_at := Vector2(900, 360)
	for k in views.keys():
		var v: Dictionary = views[k]
		var root = v.get("root")
		if root == null:
			continue
		var u = battle.call("_find_unit", k)
		var is_p := true
		if u != null and u.get("is_player") != null:
			is_p = bool(u.get("is_player"))
		var c: Vector2 = (root as Control).position + (root as Control).size * 0.5
		if is_p:
			p_at = c
		else:
			e_at = c
	print("[FXSHOT] player at ", p_at, " enemy at ", e_at)

	var names := ["fx_slash", "fx_thrust", "fx_poison", "fx_heal", "fx_step", "fx_hit"]
	if only != "":
		names = [only]

	DirAccess.make_dir_recursive_absolute(out_dir)

	for nm in names:
		# 三个采样点：0% / 35% / 70%
		var shots := []
		for frac in [0.0, 0.35, 0.70]:
			var sf = battle.call("_fx_frames", nm)
			if sf == null:
				print("[FXSHOT] missing frames for ", nm)
				break
			var spr := AnimatedSprite2D.new()
			spr.sprite_frames = sf
			spr.animation = "play"
			spr.centered = true
			spr.z_index = 1000
			var preset: Dictionary = battle.get("FX_PRESET").get(nm, {})
			var sc := float(preset.get("scale", 1.0))
			spr.scale = Vector2(sc, sc)
			# 放在敌我之间
			var at := (p_at + e_at) * 0.5 + (preset.get("offset", Vector2.ZERO) as Vector2)
			spr.position = at
			layer.add_child(spr)
			# 定格到指定帧（不能 play()，否则 tween/时间推进抓不准）
			var f := int(round(frac * 7.0))
			spr.frame = f
			for i in 4:
				await process_frame
			var img := get_root().get_texture().get_image()
			var p := out_dir.path_join("%s_%02d.png" % [nm, f])
			img.save_png(p)
			shots.append(p)
			spr.queue_free()
			for i in 3:
				await process_frame
		print("[FXSHOT] ", nm, " -> ", shots.size(), " frames")

	print("[FXSHOT] done")
	quit(0)
