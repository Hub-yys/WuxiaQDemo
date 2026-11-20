#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 out_tex/ui 挑选原版 UI 素材，复制/缩放/裁切到 godot/assets/ui/。

两种用途，处理方式不同：
  - FULL ：整幅背景画（水墨笔触/渐变底），按目标宽度等比缩放，铺满不拉伸
  - NINE ：真正的九宫格素材（边框/按钮/条），保持原尺寸不动
  - TILE ：可重复平铺的小装饰

规则：单张最大边长 > 1024 且非 FULL 时等比缩到 1024。
"""
import os

from PIL import Image

SRC = "out_tex/ui/JH/JHNeoUI/UIAssets"
DST = "godot/assets/ui"
MAX_SIDE = 1024

# (目标名, 源相对路径, 用途, 目标宽度 or None)
PLAN = [
    # ---------- FULL：整幅背景（按 1280 目标宽度重采样） ----------
    ("jh_dialog_panel.png",   "Dialog/duihua00_dikuang.png",            "FULL",   "对话框水墨横幅"),
    ("jh_dialog_panel_w.png", "DERIVE:Dialog/duihua00_dikuang.png",     "FULL",   "独白框（宣纸白，从深底派生）"),
    ("jh_battle_banner.png",  "Battle/zhandou00_dadiban.png",           "FULL",   "战斗底栏画卷"),
    ("jh_result_win.png",     "BattleResult/jiesuan03_shengli.png",     "FULL",   "战斗胜利横幅"),
    ("jh_result_lose.png",    "BattleResult/jiesuan04_shibai.png",      "FULL",   "战斗失败横幅"),

    # ---------- FULL：整幅面板（保持原尺寸，程序里按需缩放） ----------
    ("jh_panel_main.png",     "Prime/Quest/renwu00_dadiban.png",        "FULL",   "全屏暗底（云纹）"),
    ("jh_panel_quest.png",    "Quest/renwu00_renwudikuang.png",         "FULL",   "任务列表面板（左）"),
    ("jh_panel_desc.png",     "Quest/renwu03_miaoshudikuang.png",       "FULL",   "任务详情面板（右）"),
    ("jh_panel_row.png",      "BattleResult/jiesuan08_baisedi.png",     "FULL",   "浅色行底板"),
    ("jh_portrait_frame.png", "HUD/zhujiemian00_touxiangkuang.png",     "FULL",   "HUD 头像框（菱形飘带）"),
    ("jh_battle_portrait.png", "Battle/zhandou01_Ltouxiangkuang.png",   "FULL",   "战斗头像框"),
    ("jh_dialog_site.png",    "Dialog/duihua09_zhanweidi.png",          "FULL",   "立绘站位地标"),
    ("jh_choice_bg.png",      "Dialog/duihua02_xuanxiangdikuang.png",   "FULL",   "选项组底框（水墨摊开）"),
    ("jh_choice_arrow.png",   "Dialog/duihua01_xiangxiajiantou.png",    "NINE",   "对话续行箭头（白）"),
    ("jh_choice_mark.png",    "Dialog/duihua03_xuanxiangjiantou.png",   "NINE",   "选项指示箭头（长横线）"),
    ("jh_choice_n.png",       "Dialog/duihua04_xuanxianganniou0.png",   "NINE",   "选项按钮·常态（墨块）"),
    ("jh_choice_h.png",       "Dialog/duihua05_xuanxianganniou1.png",   "NINE",   "选项按钮·悬停（宣纸白）"),
    ("jh_choice_p.png",       "Dialog/duihua06_xuanxianganniou2.png",   "NINE",   "选项按钮·按下（墨块）"),

    # ---------- NINE：真九宫格 ----------
    ("jh_btn_normal.png",     "Common/Buttons/jh_btn_normal.png",       "NINE",   "主按钮·常态"),
    ("jh_btn_hover.png",      "Common/Buttons/jh_btn_hover.png",        "NINE",   "主按钮·悬停"),
    ("jh_btn_pressed.png",    "Common/Buttons/jh_btn_Press.png",        "NINE",   "主按钮·按下"),
    ("jh_btn_disable.png",    "Common/Buttons/jh_btn_disable.png",      "NINE",   "主按钮·禁用"),
    ("jh_btns_normal.png",    "Common/Buttons/X_btn_normal.png",        "NINE",   "小按钮·常态"),
    ("jh_btns_hover.png",     "Common/Buttons/X_btn_hover.png",         "NINE",   "小按钮·悬停"),
    ("jh_btns_pressed.png",   "Common/Buttons/X_btn_Press.png",         "NINE",   "小按钮·按下"),
    ("jh_btns_disable.png",   "Common/Buttons/X_btn_disable.png",       "NINE",   "小按钮·禁用"),
    ("jh_btnw_normal.png",    "Common/Buttons/D_btn_normal.png",        "NINE",   "宽按钮·常态"),
    ("jh_btnw_hover.png",     "Common/Buttons/D_btn_hover.png",         "NINE",   "宽按钮·悬停"),
    ("jh_btnw_pressed.png",   "Common/Buttons/D_btn_Press.png",         "NINE",   "宽按钮·按下"),

    ("jh_tab_normal.png",     "Common/Buttons/X_btn_biaoqian00.png",    "NINE",   "页签·常态"),
    ("jh_tab_hover.png",      "Common/Buttons/X_btn_biaoqian01.png",    "NINE",   "页签·悬停"),
    ("jh_tab_active.png",     "Common/Buttons/X_btn_biaoqian03.png",    "NINE",   "页签·选中"),

    ("jh_panel_quest_title.png", "Quest/renwu01_renwubiaotikuang.png",  "NINE",   "标题条（木质）"),
    ("jh_panel_desc_title.png", "Quest/renwu04_miaoshubiaotikuang.png", "NINE",   "标题条（描述）"),
    ("jh_panel_title_bar.png", "System/xitong01_biaotikuang.png",       "NINE",   "标题条·金边黑底"),
    ("jh_panel_tip.png",      "Tips/Tips00_Q9Gdikuang.png",             "NINE",   "小提示框（点阵）"),
    ("jh_panel_hud_quest.png", "HUD/zhujiemian20_renwuzuizongkuang.png", "NINE",  "HUD 任务追踪框"),
    ("jh_panel_global.png",   "Common/GlobalFrameBG.png",               "NINE",   "全局底纹框"),
    ("jh_ornament_v.png",     "Common/gongyong12_huawenxian.png",       "NINE",   "花纹分隔线（竖 37×733，横用需旋转）"),

    # ---------- 血条 / 进度条（三宫格横切） ----------
    ("jh_bar_bg.png",         "Battle/zhandou02_Lxuecao.png",           "NINE",   "条·底槽"),
    ("jh_bar_hp.png",         "Battle/zhandou03_Lqixue.png",            "NINE",   "条·气血"),
    ("jh_bar_mp.png",         "Battle/zhandou04_Lzhenqi.png",           "NINE",   "条·真气"),
    ("jh_bar_gauge.png",      "HUD/zhujiemian02_qixue.png",             "NINE",   "条·行动条"),
    ("jh_bar_gauge_bg.png",   "HUD/zhujiemian03_qixuecao.png",          "NINE",   "条·行动条底"),

    # ---------- 图标 / 装饰 ----------
    ("jh_skill_frame.png",    "Battle/zhandou76_jinengkuang.png",       "NINE",   "技能格外框"),
    ("jh_skill_slot.png",     "Battle/zhandou21_jinengzhezhao.png",     "NINE",   "技能格遮罩"),
    ("jh_skill_sel.png",      "Battle/zhandou50_gaoliangkuang.png",     "NINE",   "技能格高亮"),
    ("jh_battle_hint.png",    "Battle/zhandou29_zhandoutishikuang.png", "NINE",   "战斗提示条"),
    ("jh_battle_info.png",    "Battle/zhandou75_zhanchangxinxi.png",    "NINE",   "战场信息条"),
    ("jh_battle_hotkey.png",  "Battle/zhandou37_zhandoukuaijiejian.png", "NINE",  "快捷键条"),
    ("jh_battle_arrow.png",   "Battle/zhandou38_jiantou.png",           "NINE",   "目标箭头"),
    ("jh_quality_gold.png",   "Common/pinzhi03_huangse.png",            "NINE",   "品质·金"),
    ("jh_quality_red.png",    "Common/pinzhi05_hongse.png",             "NINE",   "品质·红"),
    ("jh_rank_a.png",         "BattleResult/jiesuan15_patajiadeng.png", "NINE",   "评级·甲"),
    ("jh_rank_b.png",         "BattleResult/jiesuan16_patayideng.png",  "NINE",   "评级·乙"),
    ("jh_rank_c.png",         "BattleResult/jiesuan17_patabingdeng.png", "NINE",  "评级·丙"),

    # ---------- HUD 菱形功能图标（111×109，直接摆） ----------
    ("jh_icon_map.png",       "HUD/zhujiemian10_ditu.png",              "NINE",   "图标·地图"),
    ("jh_icon_bag.png",       "HUD/zhujiemian11_beibao.png",            "NINE",   "图标·背包"),
    ("jh_icon_skill.png",     "HUD/zhujiemian12_wugong.png",            "NINE",   "图标·武功"),
    ("jh_icon_quest.png",     "HUD/zhujiemian13_renwu.png",             "NINE",   "图标·任务"),
    ("jh_icon_meridian.png",  "HUD/zhujiemian14_jingmai.png",           "NINE",   "图标·经脉"),
    ("jh_icon_system.png",    "HUD/zhujiemian15_xitong.png",            "NINE",   "图标·系统"),
    ("jh_icon_selected.png",  "HUD/zhujiemian16_xuanzhongkuang.png",    "NINE",   "图标·选中框"),
]


def _derive_white(src_path, dst_path, target_w, max_side, tint=(238, 231, 214)):
    """从深色水墨横幅派生一张宣纸白变体（原版 pak 里 duihua07 与 duihua00 内容一致，
    没有真正的白底版）。做法：保留原图 alpha 笔触，RGB 全部替换为宣纸色，
    再按原图亮度做一点深浅起伏，让笔触边缘仍然可见。"""
    im = Image.open(src_path).convert("RGBA")
    ow, oh = im.size
    k = max_side / float(max(ow, oh))
    w, h = max(1, int(round(ow * k))), max(1, int(round(oh * k)))
    if (w, h) != (ow, oh):
        im = im.resize((w, h), Image.LANCZOS)

    px = im.load()
    tr, tg, tb = tint
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            # 原图亮度 0~1 用来调制新底色：中间偏实的地方更亮
            lum = (r * 0.299 + g * 0.587 + b * 0.114) / 255.0
            f = 0.62 + 0.38 * lum
            px[x, y] = (min(255, int(tr * f)), min(255, int(tg * f)),
                        min(255, int(tb * f)), a)
    im.save(dst_path, "PNG", optimize=True)
    return im.size, os.path.getsize(dst_path) / 1024.0


def main():
    os.makedirs(DST, exist_ok=True)
    ok, fail = 0, 0
    rows = []
    for dst_name, src_rel, kind, note in PLAN:
        # ---- 派生类：不是直接复制，而是对源图做色彩变换 ----
        if src_rel.startswith("DERIVE:"):
            src_real = src_rel[len("DERIVE:"):]
            src_full = os.path.join(SRC, src_real)
            if not os.path.exists(src_full):
                print(f"[MISS] {src_real}")
                fail += 1
                continue
            out_full = os.path.join(DST, dst_name)
            (dw, dh), kb = _derive_white(src_full, out_full, 1280, MAX_SIDE)
            print(f"[DER] {dst_name:28s} {kind:4s} -> {dw}x{dh}  {kb:6.1f}KB")
            rows.append((dst_name, kind, src_rel, 0, 0, dw, dh, round(kb, 1), note))
            ok += 1
            continue
        src = os.path.join(SRC, src_rel)
        if not os.path.exists(src):
            print(f"[MISS] {src_rel}")
            fail += 1
            continue
        im = Image.open(src).convert("RGBA")
        ow, oh = im.size
        w, h = ow, oh

        if kind == "FULL":
            # 横幅/整幅背景：等比缩放，但同样遵守"单张边长 ≤ 1024"的硬约束
            # （原版横幅是 1920 宽，缩到 1024 后在 Godot 里再拉伸回 1280，
            #   水墨笔触很软，1.25x 放大肉眼无感，但显存从 8MB 降到 2.4MB）
            name_low = dst_name
            if name_low in ("jh_dialog_panel.png", "jh_dialog_panel_w.png",
                            "jh_battle_banner.png", "jh_result_win.png", "jh_result_lose.png",
                            "jh_panel_main.png"):
                if max(ow, oh) > MAX_SIDE:
                    k = MAX_SIDE / float(max(ow, oh))
                    w, h = max(1, int(round(ow * k))), max(1, int(round(oh * k)))
                    im = im.resize((w, h), Image.LANCZOS)
        else:
            if max(ow, oh) > MAX_SIDE:
                k = MAX_SIDE / float(max(ow, oh))
                w, h = max(1, int(round(ow * k))), max(1, int(round(oh * k)))
                im = im.resize((w, h), Image.LANCZOS)

        out = os.path.join(DST, dst_name)
        im.save(out, "PNG", optimize=True)
        kb = os.path.getsize(out) / 1024.0
        rows.append((dst_name, kind, src_rel, ow, oh, w, h, round(kb, 1), note))
        print(f"[OK] {dst_name:28s} {kind:4s} {ow}x{oh} -> {w}x{h}  {kb:6.1f}KB")
        ok += 1

    print(f"\n成功 {ok} 张，失败 {fail} 张")

    with open("tools/ui_selected.tsv", "w", encoding="utf-8", newline="\n") as f:
        f.write("file\tkind\tsource\tsrc_w\tsrc_h\tdst_w\tdst_h\tkb\tnote\n")
        for r in rows:
            f.write("\t".join(str(x) for x in r) + "\n")
    print("清单 -> tools/ui_selected.tsv")


if __name__ == "__main__":
    main()
