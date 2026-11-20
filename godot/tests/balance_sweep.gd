extends SceneTree
## =====================================================================
##  战斗平衡复核工具
##
##  用**真实 C++ 战斗系统**在玩家"实际会处于的等级"下测量每个战斗配置的
##  胜率 / 时长 / 残血%，用于改数值后快速回归。
##
##  ⚠️ 关键：不能用 gs.from_dict({}) 重置状态。
##     C++ 的 CangHaiGameState::from_dict 是「有 key 才覆盖」，
##     传空字典等于什么都不做 —— 上一场战败留下的 1HP 会污染下一场，
##     测出完全错误的（0%）胜率。必须逐字段 set_*。
##
##  用法:
##    godot --headless --path <proj> --script res://tests/balance_sweep.gd
## =====================================================================

var db = null
var gs = null
var N := 40


func _init() -> void:
	var waited := 0
	while get_root() == null or get_root().get_node_or_null("Game") == null:
		await process_frame
		waited += 1
		if waited > 300:
			print("FATAL: Game autoload never appeared")
			quit(1)
			return
	var g = get_root().get_node_or_null("Game")
	db = g.db
	gs = g.gs

	print("######## Battle balance (%d runs per case, real C++ engine) ########" % N)
	print("")
	_measure("chicken_dogs    prologue - forest dogs", 1, ["player"], ["yegou", "yegou"])
	_measure("shanzei_zhencha side - mountain scout", 2, ["player"], ["shanzei_zhencha"])
	_measure("forest_ambush   side - forest ambush", 3, ["player"], ["shanzei_zhencha", "yegou"])
	_measure("boss_night @Lv3 night raid", 3, ["player"], ["shanzei_toumu"])
	_measure("boss_night @Lv4 night raid", 4, ["player"], ["shanzei_toumu"])
	_measure("boss_night @Lv5 night raid", 5, ["player"], ["shanzei_toumu"])
	print("")
	print("Target: prologue 55-80% win (tense but likely), boss Lv4 ~100% in 15-25s")

	# 可选：扫参模式（改数值前找手感用）
	if OS.get_cmdline_user_args().has("--sweep-yegou"):
		print("")
		print("---- yegou x2 @Lv1 sweep ----")
		for hp in [34, 36, 38, 40]:
			_sweep_yegou(hp, 9)
	quit(0)


func _sweep_yegou(hp: int, atk: int) -> void:
	var wins := 0
	var tsum := 0.0
	var hp_left := 0.0
	for i in range(N):
		_reset_player(1)
		var bs = ClassDB.instantiate("CangHaiBattleSystem")
		get_root().add_child(bs)
		bs.setup(["player"], ["yegou", "yegou"], db, gs)
		for u in bs.get_enemies():
			u.set_max_hp(hp)
			u.set_hp(hp)
			u.set_atk(atk)
		bs.start()
		var t := 0.0
		while t < 150.0 and not bs.is_finished():
			bs.tick(1.0 / 60.0)
			t += 1.0 / 60.0
			if bs.is_waiting_player_input():
				_act(bs)
		var r: Dictionary = bs.get_result()
		if bool(r.get("victory", false)):
			wins += 1
			tsum += t
			var a = bs.get_allies()[0]
			hp_left += float(a.hp) / max(1.0, float(a.max_hp))
		bs.queue_free()
	var wr: float = 100.0 * float(wins) / float(N)
	var at: float = tsum / float(max(1, wins))
	var ah: float = 100.0 * hp_left / float(max(1, wins))
	print("  hp=%-3d atk=%-3d  WR=%5.1f%%  T=%6.1fs  HP=%5.1f%%" % [hp, atk, wr, at, ah])


## 严格重置：逐字段显式设回，绝不用 from_dict({})
func _reset_player(lv: int) -> void:
	var hp: int = 60 + 12 * (lv - 1)
	var mp: int = 20 + 4 * (lv - 1)
	gs.set_level(lv)
	gs.set_exp(0)
	gs.set_max_hp(hp)
	gs.set_hp(hp)
	gs.set_max_mp(mp)
	gs.set_mp(mp)


func _measure(label: String, lv: int, party: Array, enemies: Array) -> void:
	var wins := 0
	var tsum := 0.0
	var hp_left := 0.0

	for i in range(N):
		_reset_player(lv)
		var bs = ClassDB.instantiate("CangHaiBattleSystem")
		get_root().add_child(bs)
		bs.setup(party, enemies, db, gs)
		bs.start()

		var t := 0.0
		while t < 150.0 and not bs.is_finished():
			bs.tick(1.0 / 60.0)
			t += 1.0 / 60.0
			if bs.is_waiting_player_input():
				_act(bs)

		var r: Dictionary = bs.get_result()
		if bool(r.get("victory", false)):
			wins += 1
			tsum += t
			var a = bs.get_allies()[0]
			hp_left += float(a.hp) / max(1.0, float(a.max_hp))
		bs.queue_free()

	var wr: float = 100.0 * float(wins) / float(N)
	var at: float = tsum / float(max(1, wins))
	var ah: float = 100.0 * hp_left / float(max(1, wins))
	print("  %-34s Lv%d  WR=%5.1f%%  T=%6.1fs  HP=%5.1f%%" % [label, lv, wr, at, ah])


## 玩家 AI：选威力最高的可用招式，打第一个存活敌人
func _act(bs) -> void:
	var best := -1.0
	var chosen := ""
	for s in bs.get_actor_skills():
		var sd: Dictionary = s
		if not bool(sd.get("affordable", true)):
			continue
		if float(sd.get("power", 0)) > best:
			best = float(sd.get("power", 0))
			chosen = String(sd.get("id", ""))
	if chosen == "":
		return
	bs.select_skill(chosen)
	for tu in bs.get_valid_targets():
		if bool(tu.is_alive):
			bs.select_target(String(tu.id))
			break
	bs.confirm_action()
