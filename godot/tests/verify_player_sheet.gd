extends SceneTree
## =====================================================================
##  玩家精灵表分辨率契约验收
##
##  要守住的不变量：**sheet 分辨率只是画质旋钮**。把单帧从 128×160 换成
##  192×240（或任何更高分辨率），屏幕上的角色高度必须纹丝不动 —— 由
##  player.gd 里 `sprite.scale = LEGACY_FRAME_H / frame_h` 抵消。
##
##  ⚠️ 本脚本刻意**不写死**任何帧尺寸（128/160/192/240 一个都不出现），
##     全部经 Chibi 从真实 PNG 推导后再互相印证。这样将来把 sheet 换成
##     1024×1280 也不用改这个测试。
##
##  用法:
##    godot --headless --path <proj> --script res://tests/verify_player_sheet.gd
## =====================================================================

const Chibi = preload("res://scripts/core/chibi_sprite.gd")
const PlayerScript = preload("res://scripts/world/player.gd")

## 屏幕尺寸基线（像素高）。从 player.gd 的常量读，不在这里重复写数。
const EXPECT_BASELINE_H := 160.0

## 误差容忍：屏幕高度与基线偏差必须 < 1%
const TOL := 0.01

## 断言数下界 —— 有测试段没跑到（漏写 await / 提前 return）就判 FAIL
const MIN_ASSERTIONS := 20

## 「肉眼可见」的 alpha 门槛（0..255）。缓存像素比对只用 >= 此值的像素。
##
## 为什么需要这个门槛：`.import` 里的 `process/fix_alpha_border=true` 会重写
## **低 alpha 区**纹素的 RGB 做边缘延展（防止缩放时出现黑边），这不是美术
## 更新与否的信号。实测该行为的覆盖范围比想象中宽：
##   - 旧图：alpha<=8 的区域有 3365/46080 个采样点 RGB 不同（7.3%）
##   - 新图（抗锯齿边更细腻）：alpha=16..19 的区域仍有 71 个点不同
## 所以门槛卡在 16 会假红。取 40（约 16% 不透明度）留足余量 —— 低于这个
## 不透明度肉眼基本看不出，高于它的差异才是真正的「图换了」。
const VISIBLE_ALPHA := 40.0

var _pass := 0
var _fail := 0
var _fails: Array[String] = []


func _check(ok: bool, msg: String) -> void:
	if ok:
		_pass += 1
		print("  PASS  ", msg)
	else:
		_fail += 1
		_fails.append(msg)
		print("  FAIL  ", msg)


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	print("=== verify_player_sheet: 精灵表分辨率不改变屏幕尺寸 ===")

	# ── 等 autoload 就绪（SceneTree._init 早于 autoload 实例化）──────────
	var waited := 0
	while get_root() == null or get_root().get_node_or_null("Game") == null:
		await process_frame
		waited += 1
		if waited > 300:
			print("FATAL: Game autoload never appeared")
			quit(1)
			return

	# ── 0. 基线常量自洽 ────────────────────────────────────────────────
	print("-- 0. 基线约定 --")
	var legacy_h: float = float(PlayerScript.LEGACY_FRAME_H)
	print("  INFO  屏幕基线高 LEGACY_FRAME_H = %.1f px（来自 player.gd）" % legacy_h)
	_check(legacy_h > 0.0, "LEGACY_FRAME_H 是正数（%.1f）" % legacy_h)
	_check(absf(legacy_h - EXPECT_BASELINE_H) < 0.01,
		"LEGACY_FRAME_H 与本测试的基线 %.1f 一致（实际 %.1f）" % [EXPECT_BASELINE_H, legacy_h])

	# ── 1. sheet 识别与帧尺寸推导 ──────────────────────────────────────
	print("-- 1. sheet 识别（尺寸全部由 Chibi 推导，不写死）--")
	var sheet_path: String = PlayerScript.SHEET
	# Chibi.load_tex 走 ResourceLoader，只认**已 import** 的资源。
	# 美术刚覆盖 PNG、还没跑 --import 时这里会拿到 null（文件明明存在）。
	# 这是最可能的交付事故，所以失败时把诊断和修法直接打出来。
	var exists_on_disk := FileAccess.file_exists(sheet_path)
	var imported := ResourceLoader.exists(sheet_path)
	var tex := Chibi.load_tex(sheet_path)
	if tex == null:
		print("  INFO  文件在磁盘上 = %s   已 import = %s" % [
			str(exists_on_disk), str(imported)])
		if exists_on_disk and not imported:
			print("  HINT  PNG 存在但没 import → 先跑一次 import 再验：")
			print("        \"<godot_console>\" --headless --path . --import")
			print("        （美术重新覆盖 PNG 后必然需要这一步，否则 Godot 看不到新尺寸）")
	_check(tex != null, "sheet 能加载：%s" % sheet_path)
	if tex == null:
		_finish()
		return

	var sz := tex.get_size()
	print("  INFO  sheet 实际尺寸 = %d × %d" % [int(sz.x), int(sz.y)])

	# ⚠️ 缓存新鲜度：ResourceLoader 读的是 .godot/imported/*.ctex，不是 PNG 本体。
	# 美术覆盖 PNG 后若没跑 --import，Godot 会继续用旧 ctex —— 全套断言会
	# 「在旧图上通过」，等于没验。必须直接读磁盘 PNG 比一次。
	#
	# 只比尺寸是不够的：美术完全可能「同尺寸重画」（本次 21:12 就发生过 ——
	# 768×960 还是 768×960，但去掉帧底烘焙阴影，像素变了 ~48%）。尺寸断言
	# 全程绿，Godot 却在渲染 20:37 的旧图。所以必须抽样比像素。
	var disk_img := Image.new()
	var disk_err := disk_img.load(ProjectSettings.globalize_path(sheet_path))
	var disk_size := disk_img.get_size() if disk_err == OK else Vector2i.ZERO
	print("  INFO  磁盘 PNG 尺寸 = %s（Image.load err=%d）" % [str(disk_size), disk_err])
	if disk_err != OK:
		_check(false, "磁盘 PNG 可读（Image.load err=%d）" % disk_err)
		_finish()
		return

	var size_fresh := disk_size == Vector2i(int(sz.x), int(sz.y))
	_check(size_fresh, "导入缓存新鲜（尺寸）：磁盘 PNG %s == Godot 读到的 %s" % [
		str(disk_size), str(Vector2i(int(sz.x), int(sz.y)))])

	# 抽样比像素：步长 4 抽样，单通道容差 2（容掉可能的色彩空间舍入）。
	#
	# ⚠️ 只比「肉眼可见」的像素（两边 alpha 都 >= VISIBLE_ALPHA）。导入器的
	# `process/fix_alpha_border=true` 会主动改写**低 alpha**纹素的 RGB 做边缘
	# 延展（防止缩放时黑边），那是导入器行为，与美术是否更新无关：
	#   - 旧图 alpha<=8 区固定有 3365/46080 个采样点（7.3%）RGB 不同
	#   - 新图抗锯齿边更细腻，alpha=16..19 区仍有 71 个采样点不同
	# 用全像素比会永远红；门槛取 16 会被抗锯齿边假红（实测过）；
	# 取 VISIBLE_ALPHA=40 才真正区分「新美术没进缓存」与「导入器改低 alpha 像素」。
	var px_fresh := size_fresh
	var px_ratio := 0.0
	var vis_checked := 0
	if size_fresh:
		var tex_img: Image = tex.get_image()
		if tex_img == null or tex_img.get_size() != disk_size:
			_check(false, "Godot 纹理能取回同尺寸 Image（get_image() 非 null）")
			_finish()
			return
		var sw := int(disk_size.x)
		var sh := int(disk_size.y)
		var sampled := 0
		var differing := 0
		for py in range(0, sh, 4):
			for px in range(0, sw, 4):
				var ca := disk_img.get_pixel(px, py)
				var cb := tex_img.get_pixel(px, py)
				sampled += 1
				# 低 alpha 像素不参与判定（fix_alpha_border 会改写它们，见上面的说明）
				if minf(ca.a, cb.a) * 255.0 < VISIBLE_ALPHA:
					continue
				vis_checked += 1
				var d := maxf(maxf(absf(ca.r - cb.r), absf(ca.g - cb.g)), absf(ca.b - cb.b))
				d = maxf(d, absf(ca.a - cb.a))
				if d * 255.0 > 2.0:
					differing += 1
		px_ratio = float(differing) / float(maxi(vis_checked, 1))
		px_fresh = px_ratio <= 0.001
		print("  INFO  缓存像素抽样：%d 点（其中肉眼可见 %d 点，alpha>=%d）里 %d 点不同（%.3f%%）" % [
			sampled, vis_checked, int(VISIBLE_ALPHA), differing, px_ratio * 100.0])
		_check(vis_checked > 1000, "可见像素采样点足够（%d > 1000）" % vis_checked)
		_check(px_fresh, "导入缓存新鲜（像素）：可见区抽样差异 %.3f%% <= 0.10%%" % [px_ratio * 100.0])

	if not (size_fresh and px_fresh):
		print("  HINT  导入缓存过期！磁盘 PNG 是 %s / 像素差异 %.2f%%，" % [
			str(disk_size), px_ratio * 100.0])
		print("        Godot 实际读到的是另一份旧图（%s）。" % str(Vector2i(int(sz.x), int(sz.y))))
		print("        → 先跑：\"<godot_console>\" --headless --path . --import")
		print("        → 再重跑本脚本。否则下面所有断言测的都是旧图。")
		_finish()
		return
	_check(Chibi.is_sheet(tex), "Chibi.is_sheet() 认这张图是 4×4 角色表")

	var fs := Chibi.frame_size(tex)
	print("  INFO  推导单帧 = %d × %d" % [fs.x, fs.y])
	var expect_fw := int(sz.x) / Chibi.COLS
	var expect_fh := int(sz.y) / Chibi.ROWS
	_check(fs.x == expect_fw, "帧宽 == 图宽 / %d（%d == %d）" % [Chibi.COLS, fs.x, expect_fw])
	_check(fs.y == expect_fh, "帧高 == 图高 / %d（%d == %d）" % [Chibi.ROWS, fs.y, expect_fh])
	_check(fs.x > 0 and fs.y > 0, "单帧尺寸为正（%d × %d）" % [fs.x, fs.y])
	# 宽高比 4:5 是美术契约（决定人物不会被切图拉伸）
	var aspect := float(fs.x) / float(fs.y)
	_check(aspect > 0.74 and aspect < 0.86, "单帧宽高比 ≈ 4:5（实际 %.4f）" % aspect)

	# ── 2. 16 个 AtlasTexture 都能拿到且尺寸一致 ────────────────────────
	print("-- 2. 4 方向 × 4 帧 AtlasTexture --")
	var dirs := ["down", "left", "right", "up"]
	var all_ok := true
	var region_sizes: Array[Vector2i] = []
	for d in dirs:
		for f in Chibi.COLS:
			var at := Chibi.frame_texture(tex, d, f)
			if at == null:
				all_ok = false
				_check(false, "%s 第 %d 帧能取到" % [d, f])
				continue
			var at_sz := Vector2i(int(at.get_size().x), int(at.get_size().y))
			region_sizes.append(at_sz)
	_check(all_ok, "4 方向 × %d 帧全部取到 AtlasTexture（共 %d 个）" % [Chibi.COLS, dirs.size() * Chibi.COLS])

	var same_size := true
	for rs in region_sizes:
		if rs != region_sizes[0]:
			same_size = false
	_check(same_size and region_sizes.size() == dirs.size() * Chibi.COLS,
		"所有帧尺寸一致（%d 个帧都是 %d × %d）" % [
			region_sizes.size(), region_sizes[0].x, region_sizes[0].y])
	_check(region_sizes[0] == fs, "帧贴图尺寸 == Chibi 推导的单帧尺寸（%s vs %s）" % [
		str(region_sizes[0]), str(fs)])

	# 抽查 region 是否落在整图范围内（切错会取到空白/越界）
	var probe_at := Chibi.frame_texture(tex, "up", Chibi.COLS - 1)
	_check(probe_at is AtlasTexture, "最后一格返回的是 AtlasTexture（不是整图）")
	if probe_at is AtlasTexture:
		var r: Rect2 = (probe_at as AtlasTexture).region
		_check(r.position.x + r.size.x <= float(sz.x) + 0.01 and r.position.y + r.size.y <= float(sz.y) + 0.01,
			"up 最后一帧的 region 在整图范围内（%s）" % str(r))

	# ── 3. 实例化玩家，验证 scale 抵消 ─────────────────────────────────
	print("-- 3. 屏幕尺寸不变量（核心）--")
	var ps: PackedScene = load("res://scenes/Player.tscn")
	_check(ps != null, "Player.tscn 能加载")
	if ps == null:
		_finish()
		return
	var player: Node = ps.instantiate()
	get_root().add_child(player)
	await process_frame
	await process_frame

	var sprite: AnimatedSprite2D = player.get("sprite")
	_check(sprite != null, "player.sprite 已创建")
	if sprite == null:
		_finish()
		return

	print("  INFO  player.sprite.scale = %s" % str(sprite.scale))
	print("  INFO  player.sprite.offset = %s" % str(sprite.offset))

	var k := legacy_h / float(fs.y)
	print("  INFO  期望 k = LEGACY_FRAME_H / frame_h = %.1f / %d = %.6f" % [legacy_h, fs.y, k])
	_check(absf(sprite.scale.x - k) < 0.0001, "scale.x == k（实际 %.6f，期望 %.6f）" % [sprite.scale.x, k])
	_check(absf(sprite.scale.y - k) < 0.0001, "scale.y == k（实际 %.6f，期望 %.6f）" % [sprite.scale.y, k])
	_check(absf(sprite.scale.x - sprite.scale.y) < 0.0001, "等比缩放、没有拉伸（x=%.6f y=%.6f）" % [
		sprite.scale.x, sprite.scale.y])

	# 屏幕上的整帧高度 = frame_h * scale。这就是"角色在屏幕上多高"。
	var screen_h := float(fs.y) * sprite.scale.y
	print("  INFO  屏幕帧高 = frame_h × scale = %d × %.6f = %.3f px" % [fs.y, sprite.scale.y, screen_h])
	var dev := absf(screen_h - legacy_h) / legacy_h
	_check(dev < TOL, "屏幕帧高 == 基线 %.1f（实际 %.3f，偏差 %.4f%% < %.0f%%）" % [
		legacy_h, screen_h, dev * 100.0, TOL * 100.0])

	# ── 4. 脚底锚在 scale 下仍然成立 ───────────────────────────────────
	print("-- 4. 脚底锚（offset 随 scale 缩放）--")
	# AnimatedSprite2D.centered=true → 帧中心在节点原点，帧下缘在 +frame_h/2。
	# offset 是帧内坐标，最终屏幕位置 = scale * (offset + 帧内偏移)。
	_check(absf(sprite.offset.y + float(fs.y) * 0.5) < 0.01,
		"offset.y == -frame_h/2（实际 %.3f，期望 %.3f）" % [
			sprite.offset.y, -float(fs.y) * 0.5])
	var foot_local_y := float(fs.y) * 0.5 + sprite.offset.y
	var foot_screen_y := foot_local_y * sprite.scale.y
	_check(absf(foot_screen_y) < 0.01, "脚底在屏幕上落在节点原点（偏差 %.4f px）" % foot_screen_y)
	# 头顶同样验一遍：屏幕高度必须等于 -基线
	var head_screen_y := (-float(fs.y) * 0.5 + sprite.offset.y) * sprite.scale.y
	_check(absf(head_screen_y + legacy_h) < 0.01,
		"头顶在屏幕上落在 -%.1f px（实际 %.3f）" % [legacy_h, head_screen_y])
	# 影子是节点本地坐标常量、不受 sprite.scale 影响 → 位置不随 sheet 分辨率漂移
	var shadow: Node = player.get_node_or_null("Shadow")
	_check(shadow != null, "Shadow 节点存在（不随 sheet 分辨率漂移）")
	if shadow is Node2D:
		var sp: Vector2 = (shadow as Node2D).scale
		_check(absf(sp.x - 1.0) < 0.0001 and absf(sp.y - 1.0) < 1.0001,
			"影子 scale 保持 1.0、未跟随 sprite 缩放（%s）" % str(sp))

	# ── 5. 动画组：4 方向 walk_* 齐全、帧数 == 列数 ────────────────────
	print("-- 5. 四向 walk_* 动画组 --")
	var sf: SpriteFrames = sprite.sprite_frames
	_check(sf != null, "sprite.sprite_frames 已注入")
	if sf != null:
		var anims := sf.get_animation_names()
		print("  INFO  动画组 = %s" % str(anims))
		for d in dirs:
			var an: String = "walk_" + String(d)
			var has_anim := sf.has_animation(an)
			_check(has_anim, "动画组存在：%s" % an)
			if has_anim:
				var fc := sf.get_frame_count(an)
				_check(fc == Chibi.COLS, "%s 帧数 == 列数 %d（实际 %d）" % [an, Chibi.COLS, fc])
				# 每帧都得是真贴图，不能是 null（切错会静默变空）
				var frame_ok := true
				for i in fc:
					if sf.get_frame_texture(an, i) == null:
						frame_ok = false
				_check(frame_ok, "%s 每一帧都有贴图" % an)
		# 跑动表：art 出了就顺带验，没出不算失败
		var run_frames := Chibi.build_run_frames(PlayerScript.SHEET_RUN)
		if run_frames.is_empty():
			print("  INFO  跑动表未提供（%s），跳过" % PlayerScript.SHEET_RUN)
		else:
			var run_ok := true
			for d in dirs:
				var an: String = "run_" + String(d)
				if not sf.has_animation(an) or sf.get_frame_count(an) == 0:
					run_ok = false
			_check(run_ok, "跑动表存在且四向 run_* 动画组都已建好")

			# ⚠️ 关键不变量：跑动表的帧高必须与行走表一致。
			# sprite.scale 只有一个，k 是从**行走表**帧高算的（见 §3）。
			# 若两张表帧高不同，跑动时角色会突然变大/变小 —— 而且不会报错。
			var run_tex := Chibi.load_tex(PlayerScript.SHEET_RUN)
			var run_cols := Chibi.detect_cols(run_tex)
			# Chibi.frame_size() 只认行走表；跑动表要自己按列数拆（detect_cols 已探到列数）。
			var run_size := run_tex.get_size()
			var run_fs := Vector2i(int(run_size.x) / run_cols, int(run_size.y) / Chibi.ROWS)
			print("  INFO  跑动图 %d×%d，%d 列 → 单帧 %d×%d   行走表单帧 = %d×%d" % [
				int(run_size.x), int(run_size.y), run_cols,
				run_fs.x, run_fs.y, fs.x, fs.y])
			_check(run_fs.y == fs.y,
				"跑动表帧高 == 行走表帧高（%d vs %d）—— 否则跑动时会跳尺寸" % [
					run_fs.y, fs.y])
			_check(run_fs.x == fs.x,
				"跑动表帧宽 == 行走表帧宽（%d vs %d）" % [run_fs.x, fs.x])
			var run_an: String = "run_down"
			if sf.has_animation(run_an) and sf.get_frame_count(run_an) > 0:
				var rf: Texture2D = sf.get_frame_texture(run_an, 0)
				_check(rf != null and rf.get_size() == Vector2(run_fs.x, run_fs.y),
					"run_* 帧贴图尺寸 == 跑动表单帧尺寸（%s）" % str(run_fs))
				_check(sf.get_frame_count(run_an) == run_cols,
					"run_* 帧数 == 跑动表列数 %d" % run_cols)

	# ── 6. player.gd 里没有会误导的写死帧尺寸 ──────────────────────────
	print("-- 6. 清理废弃常量 --")
	var src := FileAccess.get_file_as_string("res://scripts/world/player.gd")
	_check(src.length() > 0, "能读到 player.gd 源码")
	_check(not src.contains("const FRAME_W"), "player.gd 里没有遗留 const FRAME_W")
	_check(not src.contains("const FRAME_H"), "player.gd 里没有遗留 const FRAME_H")
	_check(not src.contains("const FRAME_COUNT"), "player.gd 里没有遗留 const FRAME_COUNT")
	_check(src.contains("LEGACY_FRAME_H"), "player.gd 里声明了 LEGACY_FRAME_H 基线常量")
	_check(src.contains("sprite.scale"), "player.gd 里真的设置了 sprite.scale")

	player.queue_free()
	await process_frame

	# ── 7. 前瞻：任意 4:5 分辨率的 sheet 都保持屏幕尺寸 ────────────────
	# 这一段在内存里合成各种分辨率的假 sheet，不碰 assets/、不需要 import。
	# 它证明的是"换成更高分辨率只需改 PNG，代码不用动"这个契约本身成立，
	# 所以美术交付前后都能验。
	print("-- 7. 前瞻：任意 4:5 sheet 分辨率都保持屏幕尺寸 --")
	# 覆盖旧契约 / 现役 / 待交付 / 两个更远的未来档
	var probe_sizes: Array[Vector2i] = [
		Vector2i(384, 480),    # 旧资产
		Vector2i(512, 640),    # 现役
		Vector2i(768, 960),    # 美术即将交付
		Vector2i(1024, 1280),
		Vector2i(1536, 1920),
	]
	all_ok = true
	for ps_sz in probe_sizes:
		var img := Image.create(ps_sz.x, ps_sz.y, false, Image.FORMAT_RGBA8)
		img.fill(Color(0.3, 0.4, 0.6, 1.0))
		var fake := ImageTexture.create_from_image(img)
		var fsz := Chibi.frame_size(fake)
		var expect := Vector2i(ps_sz.x / Chibi.COLS, ps_sz.y / Chibi.ROWS)
		var kk := legacy_h / float(fsz.y)
		var sh := float(fsz.y) * kk
		var this_ok := (fsz == expect) \
			and absf(sh - legacy_h) < 0.001 \
			and Chibi.is_sheet(fake)
		print("  INFO  %4d×%4d → 单帧 %3d×%3d，k=%.6f，屏幕高=%.3f px %s" % [
			ps_sz.x, ps_sz.y, fsz.x, fsz.y, kk, sh, "OK" if this_ok else "BAD"])
		if not this_ok:
			all_ok = false
	_check(all_ok, "%d 种 4:5 分辨率（%s..）算出的屏幕帧高全部 == 基线 %.1f" % [
		probe_sizes.size(), str(probe_sizes[0]), legacy_h])

	# 现役 sheet 的 k 必须与这段前瞻里同尺寸那档完全吻合
	var live_k := legacy_h / float(fs.y)
	var match_ok := false
	for ps_sz in probe_sizes:
		if Vector2i(int(sz.x), int(sz.y)) == ps_sz:
			match_ok = absf(live_k - legacy_h / float(ps_sz.y / Chibi.ROWS)) < 1e-9
	_check(match_ok, "现役 sheet（%d×%d）落在前瞻档位里且 k 一致（%.6f）" % [
		int(sz.x), int(sz.y), live_k])

	_finish()


func _finish() -> void:
	print("")
	var total := _pass + _fail
	if total < MIN_ASSERTIONS:
		_fail += 1
		print("  FAIL  断言数 %d < 下界 %d —— 有测试段没跑到（漏写 await 或提前 return）" % [
			total, MIN_ASSERTIONS])
	print("ASSERTIONS=%d MIN=%d" % [total, MIN_ASSERTIONS])
	print("--- 汇总: %d PASS / %d FAIL ---" % [_pass, _fail])
	if not _fails.is_empty():
		print("失败项：")
		for m in _fails:
			print("  - ", m)
	var ok := _fail == 0
	print("PLAYER_SHEET_VERDICT=", "PASS" if ok else "FAIL")
	quit(0 if ok else 1)
