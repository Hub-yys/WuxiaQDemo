# 《沧海行》美术资源清单

> **Q版国风手绘卡通**，非像素风。全部资源由 `tools/art/` 下的 Python 脚本程序化生成，
> 使用 **Pillow + 4× 超采样 + LANCZOS 缩小**，因此所有边缘均为抗锯齿平滑边缘。
>
> 统一风格：**大头身（头:身 ≈ 1:1.2）** · **粗描边（深棕 `#3A2A22` / 深靛 `#26303F`）** ·
> **柔和渐变填充** · **明亮干净配色** · **圆润造型**
>
> 统一调色板：主色 青灰 `#7F9BA8` / 黛蓝 `#3B4A63` / 暖木 `#B98A5A` / 米白 `#F6EFE0`，
> 点缀 朱红 `#C8453A` 与 金 `#E9C25E`。见 `tools/art/artlib.py` 的 `PAL`。

---

## 重新生成

```bash
# Python（自带 Pillow 12.3 / numpy 2.3）
C:\Users\86176\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe ^
  tools\art\gen_all.py

# 只重生成某几组
... gen_all.py chars ui
```

| 脚本 | 职责 |
|---|---|
| `tools/art/artlib.py` | 公共绘制库：超采样画布、外描边膨胀、渐变、Q版头/身/道具、调色板、字体 |
| `tools/art/gen_chars.py` | 角色 spritesheet + 敌人立像 |
| `tools/art/gen_portraits.py` | 对话立绘 |
| `tools/art/gen_tiles.py` | **地面 tile（HD-2D 128×128 无缝）** |
| `tools/art/gen_deco.py` | **场景装饰件（HD-2D）：树/草丛/花/石/房/桶/箱/草堆** |
| `tools/art/hdq.py` | **HD-2D 原语库**：周期 fBm、环面 Voronoi、超采样精灵、法线打光 |
| `tools/art/seamcheck.py` | **无缝自检**（相对判据，只查地面 tile） |
| `tools/art/scene_mock.py` | **端到端拼装验证**，出 `out_scene_mock.png` |
| `tools/art/make_preview.py` | 出 `out_art_preview.png` 总览拼图 |
| `tools/art/gen_ui.py` | 面板 / 按钮 / 条 / 图标 / logo / 暗角 |
| `tools/art/gen_bg.py` | 战斗背景 + 标题背景 + 特效 |
| `tools/art/gen_all.py` | 一把跑完（约 24 秒） |

调参入口：`artlib.SS`（超采样倍率）、`artlib.OUTLINE_SCALE`（全局描边粗细）、`artlib.PAL`（调色板）。

---

## 1. 角色贴图 — `godot/assets/char/`

### 主角 / NPC —— 四向行走 spritesheet

**尺寸 384×480**，**4 行 × 4 列 = 16 帧**，每帧 **96×120**。
**行序（从上到下）= `down` / `left` / `right` / `up`**，列 = 走路 4 帧（0 并腿 / 1 右腿前 / 2 并腿 / 3 左腿前）。
底部对齐，脚部有柔和椭圆阴影，每帧有 2~3px 上下浮动（bob）。

| 文件 | 角色 | 特征 |
|---|---|---|
| `player_shenqingya.png` | 主角·沈青崖 | 青灰长衫、**背负断剑**、黑发束带（靛蓝）+ 脑后飘带 |
| `npc_liubo.png` | 柳伯（村长） | 白发老者、棕色长袍、白雪长须、**拄拐**、驼背 |
| `npc_ahe.png` | 阿禾（小童） | 小童体型(0.88)、短打、**双丫髻**、红肚兜边 |
| `npc_laotie.png` | 老铁（铁匠） | **光膀子**、皮围裙、络腮胡、**手持铁锤**、体型宽 1.18 |
| `npc_yaopo.png` | 药婆 | 灰蓝布衣、灰布包头巾、**背药篓**（露出草药）、驼背 |
| `npc_xiaoer.png` | 小二 | 灰布衣、白围裙、**肩上搭白毛巾** |
| `npc_sunsao.png` | 孙嫂（洗衣妇） | 成年妇人、**脑后圆髻 + 木簪**、蓝灰布裙、白围裙、**手边挂格纹洗衣布** |

> 生成参数见 `gen_chars.py` 的 `CHARS` 字典；`scale` / `broad` / `hunch` 控制体型差异，
> `props` 指定道具（`sword_back` / `staff` / `hammer` / `basket` / `towel` /
> `washcloth` / `knife` / `broadsword`）。
> 头部 `style` 支持 `short` / `peak` / `bun`（双丫髻）/ `coil`（妇人圆髻+木簪）/
> `topknot` / `white_long` / `bald`。

### 敌人 —— **单帧站立像**（不是 spritesheet）

透明背景，整图直接显示，底部有柔和阴影。

| 文件 | 敌人 | 尺寸 | 特征 |
|---|---|---|---|
| `enemy_yegou.png` | 野狗 | 96×120 | 土黄、竖耳、龇牙、蓬尾 |
| `enemy_yebianfu.png` | 野蝙蝠 | 96×120 | 紫黑、展翅、红眼、尖牙 |
| `enemy_shanzei_zhencha.png` | 山贼斥候 | 96×120 | 灰衣、**蒙面**、靛蓝头巾、短刀 |
| `enemy_shanzei_louluo.png` | 山贼喽啰 | 96×120 | 棕衣、棕色头巾、蒙面、短刀 |
| `enemy_yezhu.png` | 野猪 | 96×120 | 深棕、背鬃、上弯獠牙、粉猪鼻 |
| `enemy_duzhu.png` | 毒蛛 | 96×120 | 紫黑、红纹腹、四只红眼、八腿、螯牙 |
| `enemy_shanzei_toumu.png` | 山贼头目·独眼豹 | **128×150** | 体型更大(1.1)、黑红劲装、**眼罩**、脸上疤、背后大刀、怒相 |
| `enemy_shanlang.png` | 山狼 | 96×120 | 灰蓝、尖耳、金瞳、鬃毛、獠牙 |

---

## 2. 对话立绘 — `godot/assets/portrait/`

**400×500**，透明背景，**底部渐隐**（60% 处开始淡出）。
统一构图：**头占上半约 45%**，半身肩胸，胸以下淡出。
比 spritesheet 头部更精细：耳朵 / 睫毛 / 双眼高光 + 虹膜三层 / 鼻影 / 耳垂 / 侧脸暗部。

| 文件 | 角色 |
|---|---|
| `shenqingya.png` | 主角·沈青崖（青灰长衫、束发带 + 飘带） |
| `liubo.png` | 柳伯（白发白须、老者皱纹、拐杖、八字胡） |
| `ahe.png` | 阿禾（双丫髻、大眼、张嘴笑、红领） |
| `laotie.png` | 老铁（光头、络腮胡、粗眉、怒相、光膀子） |
| `yaopo.png` | 药婆（白头巾、月牙眼、老者皱纹、灰蓝衣） |
| `xiaoer.png` | 小二（灰衣、白领巾、月牙眼、微笑） |
| `duyanbao.png` | 独眼豹（**眼罩**+绑带、脸疤、怒眉、龇牙、黑红劲装） |

---

## 3. 场景美术（HD-2D）— `godot/assets/tiles/` + `godot/assets/deco/`

> **2025 升级**：场景美术已从「低清平面色块」整体重做为 **2D HDQ / HD-2D**
> （类《逸剑风云决》）。要点：
> **不用粗黑描边**（体积感来自自投影 + alpha 30~50 的极淡轮廓）· **统一右上打光** ·
> **程序化材质**（环面 Voronoi 拼石、周期 fBm、元球高度场 + 法线打光）· **高分辨率**。

### 3.1 地面 tile — `godot/assets/tiles/`（**128×128 正方形，四边严格无缝**）

**不透明、无描边**，直接按 128×128 网格平铺。用于 Godot `TileMapLayer`。

| 文件 | 尺寸 | 内容 |
|---|---|---|
| `grass.png` | **128×128** | 草地：三层草叶簇（暗/中/亮）+ 大尺度草皮斑驳 + 踩秃土斑 |
| `grass_dark.png` | **128×128** | 深草（整体压暗一档） |
| `dirt.png` | **128×128** | 泥土地：粗颗粒 + 湿泥暗斑 + 干土亮斑 + 低频大色斑 |
| `path.png` | **128×128** | 土路：**两道车辙（压暗沟 + 辙心压亮 + 辙边松散土）** + 中间踩实带 |
| `stone.png` | **128×128** | 青石板：**环面 Voronoi 不规则拼石**，缝里有湿苔绿 |
| `water_0/1/2.png` | **128×128** | 水面 **3 帧动画**，每一帧都无缝，循环播放 |

**无缝是怎么保证的（踩过的坑，别再踩）**：
1. 所有噪声必须是**周期**的 —— 用 `hdq.fbm()`（自带首尾相接），不要用 `random` 撒点。
2. 所有撒点/笔触几何**只算一次**，再平移到 9 个环绕位置（`-m,0,m` × `-m,0,m`）各画一遍。
   **不能在循环里重新调 rng**，否则 9 份副本各不相同 → 接缝必崩。
3. 所有正弦波矢必须是**整数**，相位只乘一次 `k = tau/m`（写成 `k*tau` 会把周期算错）。
4. 降采样**不能用 LANCZOS**：Pillow 在边界做 clamp（复制边缘像素），会破坏周期。
   改用 `_periodic_downscale()`（`a.reshape(n,k,n,k,-1).mean(axis=(1,3))`，BOX 均值，
   对周期图是严格保周期的）。

**自检**：`python tools/art/seamcheck.py`，判据是**相对的** ——
`接缝色差 < 12` **或** `接缝色差 <= 内部相邻行列差 p90 × 1.30`。
（固定阈值 12 会误判草地：草地纹理本身相邻两列就差 9~12。）

| 文件 | L/R | T/B | 内部 L/R | 内部 T/B | 结果 |
|---|---|---|---|---|---|
| `grass.png` | 5.66 | 4.32 | 8.84 | 6.44 | OK |
| `grass_dark.png` | 11.39 | 6.03 | 10.60 | 8.36 | OK |
| `stone.png` | 2.39 | 11.43 | 7.41 | 7.35 | OK |
| `dirt.png` | 2.22 | 1.88 | 3.81 | 3.60 | OK |
| `path.png` | 0.66 | 0.72 | 2.28 | 1.98 | OK |
| `water_0/1/2.png` | 1.02~1.06 | 2.29~4.32 | 1.94~2.08 | 5.67~6.03 | OK |

> **`deco/floor_grass.png` / `deco/floor_stone.png`** 是 `grass.png` / `stone.png` 的副本，
> 给「用 Sprite 摆地面」的场景用。

### 3.2 场景装饰件 — `godot/assets/deco/`（透明背景精灵，按 Y 排序叠放）

| 文件 | 尺寸 | 内容 |
|---|---|---|
| `tree_green_1.png` | **320×420** | 阔叶树：**5~7 个大圆团硬并集高度场** + 法线打光 + 1500 片六边形叶笔触 |
| `tree_green_2.png` | **288×388** | 同型，不同树形种子 |
| `tree_blossom.png` | **304×404** | 花树（粉白叶 + 64 片落花瓣） |
| `tree_autumn.png` | **320×420** | 秋树（暖橙黄叶） |
| `house_inn.png` | **440×360** | 客栈：两层灰瓦歇山、**起翘檐角**、木格窗暖光、红灯笼、红布幌子、白墙脏旧 |
| `house_wall_1.png` | **420×340** | 民居（大）：同上风格 |
| `house_wall_2.png` | **400×320** | 民居（窄）：同上风格 |
| `house_smith.png` | **400×330** | 铁匠铺：半开放、炉膛暖光 |
| `tuft_1/2/3.png` | **96×96** | 草丛：2~3 个偏移小簇，每片叶**沿自身叶轴连续渐变**（根暗→腰中→梢亮） |
| `flower_yellow/white/mix.png` | **128×84** | 小花丛：11 片带弧度尖叶 + 5 瓣花 + 花心 |
| `rock_big_1.png` | **160×128** | 大石：椭圆并集遮罩 → 伪高度场法线打光 + 窄脊裂纹 |
| `rock_small_1.png` | **120×92** | 小石 |
| `pebbles.png` | **128×56** | 碎石堆 |
| `barrel.png` | **120×140** | 木桶 |
| `crate.png` | **112×112** | 木箱 |
| `haystack.png` | **176×164** | 干草堆：锥形轮廓 + 2600 根草秆纹理 + 3 道捆绳 |
| `floor_grass.png` | **128×128** | = `tiles/grass.png` 副本 |
| `floor_stone.png` | **128×128** | = `tiles/stone.png` 副本 |

> **树的画法教训（试了 8 版才对）**：
> 用「球的并集」去逼近树冠，改成多少瓣都会**要么糊成一团、要么长出卫星球**。
> 正解是 **`np.maximum` 硬并集若干大圆团的穹顶高度场**（不是 `sum` 后取阈值 —— 求和会把凹口抹平），
> 再从高度场 `np.gradient` 算法线打光，最后撒上千片小叶笔触破掉光滑感。
>
> **草丛的教训**：沿叶长切 N 段硬填色 → 等距横向条纹（像斑马）；
> 必须**每片叶单独用 (root→tip) 轴投影算连续渐变**，再按 mask 合成。

### 3.3 旧版遗留场景件（仍在 `godot/assets/tiles/`，未重做）

| 文件 | 尺寸 | 内容 |
|---|---|---|
| `house_liubo.png` | 384×320 | 村长家（Q版平面风，风格偏旧） |
| `house_inn.png` | 384×320 | 客栈（旧版）——**建议改用 `deco/house_inn.png`** |
| `house_smith.png` | 320×288 | 铁匠铺（旧版）——**建议改用 `deco/house_smith.png`** |
| `house_herb.png` | 320×288 | 药庐 |
| `shrine.png` | 384×352 | 破庙（序章） |
| `tree.png` | 256×320 | 秋日梧桐（旧版）——**建议改用 `deco/tree_*`** |
| `fence.png` | 128×96 | 竹篱笆 |
| `well.png` | 128×128 | 村口水井 |
| `barrel.png` / `crate.png` | 128×128 | 木桶 / 木箱（旧版）——**建议改用 `deco/`** |
| `lantern.png` | 96×128 | 石灯笼（暖光 + 柔光晕） |

---

## 4. UI — `godot/assets/ui/`

### 九宫格面板（木质 + 宣纸 + 四角云纹）

| 文件 | 尺寸 | 说明 |
|---|---|---|
| `panel_dialogue.png` | **1200×260** | 对话框。**九宫格边距建议 68**（外描边 4 + 木框 20 + 圆角 48） |
| `panel_main.png` | 640×480 | 通用面板（菜单/背包/任务），九宫格边距建议 60 |

木纹噪点 + 宣纸纤维质感 + `#BE943A` 云纹勾线角饰。

### 按钮（280×72，圆角 34，描边 + 内高光 + 金边）

| 文件 | 状态 |
|---|---|
| `btn_normal.png` | 常态（暖木渐变） |
| `btn_hover.png` | 悬停（金秋渐变 + 外发光） |
| `btn_pressed.png` | 按下（深木 + 下沉 2px + 高光减弱） |

### 条

| 文件 | 尺寸 | 内容 |
|---|---|---|
| `hp_bar_bg.png` | 320×28 | 血条底（深靛内凹） |
| `hp_bar_fill.png` | 320×28 | 血条填充（朱红渐变） |
| `mp_bar_bg.png` | 320×20 | 内力条底 |
| `mp_bar_fill.png` | 320×20 | 内力条填充（水蓝渐变） |
| `gauge_bg.png` | 200×16 | 行动条底 |
| `gauge_fill.png` | 200×16 | 行动条填充（金渐变） |

> 填充图与底图同尺寸，直接用 `TextureProgressBar` 或按比例裁剪绘制即可。

### 招式图标 — 96×96（圆角方框 + 意象图形 + 顶部柔光）

| 文件 | 招式 | 图形 |
|---|---|---|
| `skill_liuyun.png` | 流云剑 | 剑光弧 |
| `skill_pofeng.png` | 破风 | 罡风（三重风刃） |
| `skill_canglang.png` | 沧浪 | 水波剑气（3 层波浪 + 剑影） |
| `skill_shanbu.png` | 闪步 | 残影（三重虚影 + 速度线） |
| `skill_zhixue.png` | 止血 | 药草 |
| `skill_sixiang.png` | 四象爪 | 爪痕（3 道弧爪） |
| `skill_shanzeidao.png` | 山贼刀 | 朴刀 |
| `skill_duzhang.png` | 毒瘴 | 毒雾（雾团 + 毒滴） |
| `skill_kuanglong.png` | 狂龙 | 龙形（S 形龙身 + 龙头 + 鳞点） |

### 物品图标 — 96×96

| 文件 | 物品 | 图形 |
|---|---|---|
| `item_jine.png` | 金疮药 | 蓝瓶 + 木塞 + 标签 |
| `item_huichun.png` | 回春丹 | 金色丹丸 |
| `item_neili.png` | 内力丹 | 蓝色丸 + 光点 |
| `item_zhixuecao.png` | 止血草 | 草药（5 叶） |
| `item_tiekuangshi.png` | 铁矿石 | 矿石 + 晶面 + 铁锈点 |
| `item_jianpu.png` | 剑谱 | 书册（靛蓝书脊 + 剑纹 + 书签） |
| `item_duanshui.png` | 断水剑 | 断剑（锯齿断口 + 金护手 + 靛柄） |
| `item_luhuaji.png` | 芦花鸡 | 鸡（红冠 + 芦花斑 + 尾羽） |

### 标题

| 文件 | 尺寸 | 内容 |
|---|---|---|
| `logo.png` | **900×300** | 「沧海行」毛笔书法（华文楷体 `simkai.ttf`）+ 金色→朱红竖向渐变 + 墨纹 + 外描边 + 投影 + 水墨飞白 + 副标题「沧海一行 · 武侠起于微末」+ 紫金细线 + 朱红「行」印 |
| `title_bg.png` | **1920×1080** | 水墨山川 + 夕阳：夕阳光晕、太阳、4 层水墨山（逐层加深模糊）、水雾带、水面倒影光带、墨点飞白、7 只飞鸟 |
| `vignette.png` | **1920×1080** | 暗角遮罩（中心透明 → 边缘 `#121018` **α≈180**，从 `r=0.52` 起渐深），可直接 `CanvasLayer` 叠加 |
| `icon.png` | **128×128** | 应用/窗口图标：黛蓝圆角底 + 水墨晕染 + 暗金剑纹 + 金色「沧」字（带墨纹）。用于 `project.godot` 的 `config/icon` |

---

## 5. 战斗背景 — `godot/assets/bg/`

全部 **1920×1080**，纯 RGB 不透明（无 alpha 需求）。

| 文件 | 场景 | 内容 |
|---|---|---|
| `battle_bg_village.png` | 村口夜战 | 满星夜空 + 月亮柔光 + 2 层远山 + 雾带 + **7 座房屋剪影带窗火** + 大红灯笼 + 地面月光 |
| `battle_bg_forest.png` | 树林 | 暮色渐变 + 夕阳双光晕 + 3 层远山 + 雾带 + **11 棵树影** + 前景大树 + 地面 + 90 片落叶 |
| `battle_bg_shrine.png` | 破庙前 | 乌云遮月 + 远山 + **破庙剪影（大翘檐/破洞/匾额/门洞暖光/双柱）** + 前景树影 + **340 条雨丝** |

---

## 6. 特效 — `godot/assets/fx/`

透明背景，中心对齐，可直接当 `Sprite2D` / `AnimatedSprite2D` 用。

| 文件 | 尺寸 | 内容 |
|---|---|---|
| `slash.png` | **256×256** | 弧光斩：3 层同心月牙（白/淡金）+ 拖尾弧线 |
| `impact.png` | **192×192** | 爆点：中心亮斑 + 12 道尖刺 + 外环 |
| `heal_glow.png` | **192×192** | 治疗光环：柔光中心 + 2 层光环 + 14 个上升光点 |
| `dust.png` | **128×128** | 尘土：9 个团块径向散开 + 模糊 |

---

## 资源统计

| 分类 | 数量 |
|---|---|
| 角色 spritesheet（主角 + 6 名 NPC） | 7 |
| 敌人单帧 | 8 |
| 对话立绘 | 7 |
| 地面 tile（HD-2D 128×128 无缝） | 10 |
| 场景装饰件（HD-2D `deco/`） | 22 |
| 旧版场景件（仍在 `tiles/`，未重做） | 9 |
| UI（面板/按钮/条/17 图标/logo/标题/暗角/应用图标） | 32 |
| 战斗背景 | 3 |
| 特效 | 4 |
| **合计** | **95** |

## 已知不足 / 后续可改进

### HD-2D 场景部分

1. **`dirt` / `path` 的车辙在 1:1 尺度下偏淡**。128×128 一块地铺满全屏后，
   任何「米粒状」小物体（碎石、土块）重复 128px 就会立刻暴露图案感，
   所以最终版**把碎石和土块全部去掉了**，改由低频大色斑承担视觉信息。
   细节交给 `deco/pebbles.png` / `deco/rock_small_1.png` 这类独立精灵去补。
   若要更强的泥土感，建议做 **`dirt_2` / `dirt_3` 变体** + Godot 侧随机权重，
   而不是在单张 tile 里堆细节。
2. **地面没有区域过渡 tile**（草地↔土路是硬边）。要平滑需要
   `grass_dirt_*` 过渡图块，或用 `TileMapLayer` 的 terrain 自动混合。
3. **水面只有 3 帧**，帧间平均色差 ≈ 7（有流动感但不算丝滑）。
   想要更顺可以扩到 6 帧（`gen_tiles.make_water` 的 `phase` 参数）。
4. **`deco/` 里的树只有 4 种**（绿×2 / 花 / 秋）。若要更丰富的林相，
   改 `gen_deco.TREE_LEAF` 加配色 + 换 `seed` 重跑即可。
5. **`gen_deco.py` 单次全量生成约 3~5 分钟**（每棵树要做 1500 片叶笔触 + 全分辨率法线），
   比 `gen_tiles.py`（约 40 秒）慢很多。调参数时用 `python tools/art/gen_deco.py tree` 只跑一类。
6. **旧版场景件（`tiles/house_*`、`tiles/tree.png`、`tiles/shrine.png` 等 9 个）
   仍是旧的 Q 版平面风**，与新的 HD-2D 装饰件风格不一致。
   若全部替换，需要额外补 `deco/shrine_hd.png` / `deco/well_hd.png` / `deco/fence_hd.png`。

### 角色 / 立绘 / UI / 背景部分

7. **`right` 朝向是 `left` 的水平翻转**（`gen_chars.gen_char_sheet` 里做 `FLIP_LEFT_RIGHT`），
   省一半工作量且保证对称；若需要左右真正不对称（如单手持剑的一侧），要单独绘制。
8. **敌人只有单帧站立**，没有攻击/受击帧。战斗里建议用 Tween 做位移/缩放/闪白来补。
9. **立绘底部渐隐到 60%**，若对话 UI 需要更长身体，把 `gen_portraits.portrait()` 里的
   `fade_start = int(h * 0.60)` 调大即可。
10. `panel_dialogue.png` 的九宫格边距按 **68** 设计，若在 Godot 里改了
    `NinePatchRect` 的 margin 要相应调整，否则云纹会被拉伸。
