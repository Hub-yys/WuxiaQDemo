# 《沧海行》UI 素材清单与使用规范

> 本文档记录 `godot/assets/ui/` 下全部界面素材的来源、尺寸、性质与**正确用法**。
> 素材分两批：
> - **原版 UI**（63 个 `jh_` 前缀文件）：从《下一站江湖》的 UE pak 中提取、按本项目需求重制。
> - **手绘 UI**（32 个旧文件）：项目初期用 Pillow 程序化生成的兜底素材，保留作兼容。

---

## 一、总览

| 批次 | 数量 | 命名前缀 | 说明 |
| --- | --- | --- | --- |
| 原版 UI | **63** | `jh_` | 从 `Wandering_Sword/Content/JH/JHNeoUI/UIAssets/**` 提取，统一重采样 |
| 手绘 UI | 32 | 无 | Pillow 生成的纯色/StyleBox 兜底，缺图时自动回退 |
| **合计** | **95** | | |

### 转换工具

| 工具 | 作用 |
| --- | --- |
| `tools/ui_inventory.py` | 全量扫描原版 2120 张图，输出 `out_tex/ui/_inventory.json` |
| `tools/ui_candidates.py` | 生成 `out_tex/ui_montage/*.png` 关键字拼图，用于人工挑选 |
| `tools/ui_bands.py` | 打印面板图 12 分带的 alpha 覆盖率，用于判断"能否九宫格" |
| `tools/ui_alpha.py` | 打印单图四边前 40px 平均 alpha 与中心色，用于定九宫格边距 |
| `tools/ui_preview.py` | 把素材合成到深色背景上肉眼校对 → `out_tex/ui_preview.png` |
| **`tools/ui_convert.py`** | **主转换脚本**，按 `PLAN` 表输出到 `godot/assets/ui/`，清单见 `tools/ui_selected.tsv` |
| `tools/ui_hud_preview.py` | HUD 素材合成预览 → `out_tex/ui_hud_preview.png` |
| `tools/ui_chapter_preview.py` | 章节卡素材合成预览 → `out_tex/ui_chapter_preview.png` |

### 两条硬性约束（踩过坑）

1. **单张边长 ≤ 1024**：`ui_convert.py` 的 `FULL` 类也遵守此规则（1920 宽的重采样到 1024）。
2. **不得覆盖旧的 32 张 Pillow 图**：所有新素材一律 `jh_` 前缀，旧文件原样保留，
   `Util` 里的 `tex_first([...])` / `panel_first([...])` 优先取 `jh_`，取不到再回退旧图。

---

## 二、素材分类与用法

### 2.1 FULL 类 —— 整幅背景画（**不能九宫格**）

这类素材是**一整幅有笔触/渐变的画**，九宫格拉伸会把笔触切碎或把渐变拉断。
正确做法：`TextureRect` + `expand_mode = EXPAND_IGNORE_SIZE` + `stretch_mode = STRETCH_SCALE`
整幅拉伸到目标区（`Util.panel_full()` / `Util.picture()`）。

| 文件 | 尺寸 | 来源 | 用途 |
| --- | --- | --- | --- |
| `jh_dialog_panel.png` | 1024×131 | `Dialog/duihua00_dikuang.png` 1920×246 | **对话框主横幅**（水墨笔触 + 两端笔刷形状，alpha 上限 0.68） |
| `jh_dialog_panel_w.png` | 1024×131 | 从上面**派生**（宣纸白） | **旁白/独白框**：原版 pak 里 `duihua07_duibaikuang.png` 与深底版逐像素相同，故用 `_derive_white()` 重制 |
| `jh_battle_banner.png` | 1024×110 | `Battle/zhandou00_dadiban.png` 1920×207 | 战斗底栏画卷（水墨笔刷 + 6 个卷轴形状） |
| `jh_result_win.png` | 1024×130 | `BattleResult/jiesuan03_shengli.png` 1920×243 | 「战斗胜利」白描篆书横幅 |
| `jh_result_lose.png` | 1024×99 | `BattleResult/jiesuan04_shibai.png` 1551×150 | 「战斗失败」横幅 |
| `jh_panel_main.png` | 1024×576 | `Prime/Quest/renwu00_dadiban.png` 1920×1080 | **全屏云纹暗底**（不透明 47.6%，用作模态背景 / HUD 底板兜底） |
| `jh_panel_quest.png` | 646×882 | `Quest/renwu00_renwudikuang.png` | 任务**列表**底板 —— 见下方⚠️ |
| `jh_panel_desc.png` | 811×882 | `Quest/renwu03_miaoshudikuang.png` | 任务**详情**底板 —— 见下方⚠️ |
| `jh_panel_row.png` | 377×106 | `BattleResult/jiesuan08_baisedi.png` | 浅色行底板（结算条目） |
| `jh_portrait_frame.png` | 425×208 | `HUD/zhujiemian00_touxiangkuang.png` | HUD 头像框（菱形 + 水墨飘带，alpha0=50% / 中心 186） |
| `jh_battle_portrait.png` | 412×178 | `Battle/zhandou01_Ltouxiangkuang.png` | 战斗侧头像框（**菱形**，非水墨笔触） |
| `jh_dialog_site.png` | 160×91 | `Dialog/duihua09_zhanweidi.png` | 立绘站位菱形地标 |
| `jh_choice_bg.png` | 379×252 | `Dialog/duihua02_xuanxiangdikuang.png` | 选项组底框（水墨摊开笔触） |

> **⚠️ `jh_panel_quest.png` / `jh_panel_desc.png` 的真相**
>
> 实测像素：`RGB ≈ (4, 0, 0)` **近黑**，alpha 从顶部 `0` 线性升到底部 `153`（≈60%）。
> 它本质是**纯黑 alpha 渐变遮罩**，不是"面板底图"。
>
> - ❌ **不能用九宫格**：会把竖向渐变切成三截（上/中/下断裂）。
> - ❌ **不能当白色蒙版染色**：RGB 是黑的，染暖色只会得到黑块。
> - ✅ **正确用法**：暖木色底 `Panel` → 整幅拉伸叠这层黑渐变 →
>   顶部透出暖色、底部沉入墨黑，得到"宣纸受光"效果。
>   参考 `godot/scripts/ui/quest_log.gd` 的 `_add_gradient_overlay()`。

### 2.2 NINE 类 —— 真九宫格素材

四边 alpha 均匀、纹样可平铺，用 `StyleBoxTexture` + `texture_margin_*` 拉伸
（`Util.nine()` / `Util.nine_first()`）。**margin 值来自 `tools/ui_alpha.py` 实测**。

#### 按钮（三态/四态）

| 文件 | 尺寸 | 中心色实测 | 用途 |
| --- | --- | --- | --- |
| `jh_btn_normal.png` | 166×61 | (165,165,165) 银灰 | 主按钮·常态 |
| `jh_btn_hover.png` | 166×61 | (200,185,133) 金 | 主按钮·悬停 |
| `jh_btn_pressed.png` | 166×61 | (198,183,131) 金 | 主按钮·按下 |
| `jh_btn_disable.png` | 166×61 | (108,108,108) 深灰 | 主按钮·禁用 |
| `jh_btns_*.png` | 114×61 | 同上 | 小按钮（紧凑场景） |
| `jh_btnw_*.png` | 277×61 | 同上 | 宽按钮（菜单项） |
| `jh_tab_normal/hover/active.png` | 90×45 | — | 页签三态 |

> **⚠️ 按钮是浅色底**（银灰/金），文字**必须用深色**才能在按钮上读清。
> `Util.button()` 已改为深色字：
> 常态 `#23201a` / 悬停 `#1a1408` / 按下 `#12100a` / 禁用 `rgba(107,105,97)`。
> 九宫格 margin = **22**。

#### 选项按钮（**反色**，注意与上面相反）

| 文件 | 尺寸 | 实测 | 用途 |
| --- | --- | --- | --- |
| `jh_choice_n.png` | 420×54 | 中心 alpha=173 **纯黑墨块** | 选项·常态 |
| `jh_choice_h.png` | 349×54 | 中心 alpha=173 **纯白** | 选项·悬停 |
| `jh_choice_p.png` | 420×54 | 中心 alpha=173 **纯黑墨块** | 选项·按下 |
| `jh_choice_arrow.png` | 32×22 | 白色 | 对话续行箭头（▼） |
| `jh_choice_mark.png` | 189×25 | 白色 | 选项指示长横线 |

> **⚠️ 选项按钮三态是反的**：常态墨黑底 → 悬停宣纸白底。
> 所以文字色也要反：**常态浅米白 `#e6dcc2`，悬停深墨 `#1c1710`**。
> `Util.button_choice()` 已实现。九宫格 margin = **18**。

#### 面板 / 标题条

| 文件 | 尺寸 | 特性 | 九宫格 margin | 用途 |
| --- | --- | --- | --- | --- |
| `jh_panel_title_bar.png` | 423×56 | 两端**尖角** | **26**（保尖角） | 金边黑底标题条（章节卡 / 任务日志顶栏） |
| `jh_panel_quest_title.png` | 644×45 | 木质横条 | 14 | 任务列表标题条 |
| `jh_panel_desc_title.png` | 809×45 | 木质横条 | 14 | 任务详情标题条 |
| `jh_panel_hud_quest.png` | 202×204 | 纯黑 alpha=115（≈45%） | **10** | HUD 底板 / 任务追踪框（半透、不抢画面） |
| `jh_panel_global.png` | 100×100 | 不透明黑 + 4px 周期点阵 | **≥8**（否则点阵糊） | 全局底纹框 |
| `jh_panel_tip.png` | 100×100 | 点阵小框 | 8 | 小提示框 |
| `jh_ornament_v.png` | 37×733 | 1px 竖线 + 正中菱形 | — | **竖**分隔线（`Util.divider_v()`）；横线用 `Util.divider_h()` 程序化渐变 |

#### 状态条

| 文件 | 尺寸 | 用途 |
| --- | --- | --- |
| `jh_bar_bg.png` | 224×18 | 条·底槽 |
| `jh_bar_hp.png` | 224×18 | 气血（橙红→浅橙横向渐变） |
| `jh_bar_mp.png` | 224×18 | 真气（蓝） |
| `jh_bar_gauge.png` | 235×16 | 行动条填充 |
| `jh_bar_gauge_bg.png` | 235×16 | 行动条底槽 |

> 九宫格左右 margin = **8**（适配 224×18 的圆头端点，`Util._bar_style()`）。

#### 战斗专用

| 文件 | 尺寸 | 用途 |
| --- | --- | --- |
| `jh_skill_frame.png` | 108×108 | 技能格外框 |
| `jh_skill_slot.png` | 68×68 | 技能格遮罩 |
| `jh_skill_sel.png` | 82×82 | 技能格高亮角标 |
| `jh_battle_hint.png` | 530×40 | 战斗提示条 |
| `jh_battle_info.png` | 177×46 | 战场信息条 |
| `jh_battle_hotkey.png` | 633×45 | 快捷键条 |
| `jh_battle_arrow.png` | 39×49 | 目标选择箭头 |
| `jh_rank_a/b/c.png` | 130×130 | 结算评级印章（甲/乙/丙） |
| `jh_quality_gold/red.png` | 19×19 | 品质角标（金/红） |

#### 图标（菱形，111×109）

`jh_icon_map` / `bag` / `skill` / `quest` / `meridian` / `system` / `selected`（选中框 109×102）。
实际使用尺寸 26~30px。

---

## 三、旧手绘素材（保留作兜底）

32 张，全部在缺 `jh_` 图时经 `Util.tex_first()` / `panel_first()` 自动回退：

- **面板**：`panel_dialogue.png`、`panel_main.png`
- **按钮**：`btn_normal.png`、`btn_hover.png`、`btn_pressed.png`
- **状态条**：`hp_bar_bg/fill.png`、`mp_bar_bg/fill.png`、`gauge_bg/fill.png`
- **标题**：`title_bg.png`、`logo.png`、`vignette.png`、`icon.png`
- **技能图标**：`skill_{liuyun,pofeng,canglang,shanbu,zhixue,sixiang,shanzeidao,duzhang,kuanglong}.png`
- **物品图标**：`item_{jine,huichun,neili,zhixuecao,tiekuangshi,jianpu,duanshui,luhuaji}.png`

---

## 四、脚本接入点

| 脚本 | 用到的素材 | 关键实现 |
| --- | --- | --- |
| `godot/scripts/core/util.gd` | 全部 | `UI_*` 路径常量（60+）、`tex_first` 多级回退、`panel_full` 整幅拉伸、`nine`/`nine_first` 九宫格、`button`/`button_choice`/`button_small`/`button_menu`、`gauge`/`bar_hp`/`bar_mp`/`bar_gauge`、`divider_h`/`divider_v`、`backdrop`、`picture` |
| `godot/scripts/ui/dialogue_box.gd` | `jh_dialog_panel(_w)`、`jh_choice_*`、`jh_choice_bg` | `_swap_panel(is_narration)` 切深色/白色横幅；白底时正文转深墨 22px |
| `godot/scripts/ui/hud.gd` | `jh_panel_hud_quest`、`jh_bar_*`、`jh_panel_title_bar`、`jh_icon_quest` | 三条状态条 + 任务追踪面板 |
| `godot/scripts/ui/quest_log.gd` | `jh_panel_quest/desc`、`jh_panel_title_bar`、`jh_icon_quest` | `_add_gradient_overlay()` 正确使用渐变蒙版 |
| `godot/scripts/ui/chapter_end.gd` | `jh_panel_main`、`jh_panel_title_bar` | 章节卡演出 |

---

## 五、踩坑记录

| # | 问题 | 原因 | 修法 |
| --- | --- | --- | --- |
| 1 | 面板全是黑的，`load()` 返回 null | `jh_` 素材没跑过 Godot 导入，缺 `.import` | 跑一次 `godot --headless --path godot --import` |
| 2 | `jh_panel_quest` 当九宫格底板 → 渐变断裂成三段 | 它是竖向渐变，不是可平铺纹样 | 深色底 + 整幅拉伸叠层（`_add_gradient_overlay`） |
| 3 | 用暖色 modulate 染 `jh_panel_quest` → 变成黑块 | RGB 是 `(4,0,0)` 黑，不是白 | 只能原色叠加，靠底板的暖色透出来 |
| 4 | 分隔线横穿到旁边面板 | `Control.rotation` 绕 pivot 在**局部坐标**转，`rotation=90` 使矩形朝 **-x** 铺开且 Control 不裁切子节点 | 改程序化 `GradientTexture2D` 横线（`divider_h`），竖线才用原图 |
| 5 | `offset_position` 属性报错 | Godot 4 没有该属性 | 改 `position` |
| 6 | `Util.nine_first()` 的返回值赋给 Panel 报错 | 它返回的是 `StyleBox` 不是 `Panel` | 先 `panel_first()` 造 Panel，再 `add_theme_stylebox_override()` |
| 7 | 银两文字压面板下边框 | `PANEL_SIZE.y=142` 但文字 y=112+24=136 太贴边 | 面板加高到 154，文字下移到 y=122 |
| 8 | 章节卡截图拍不到落款/提示 | `create_timer` 是**实时**演出（~5.7s），按帧数等不够 | 截图工具改按真实时间 `await create_timer(7.2)` |
