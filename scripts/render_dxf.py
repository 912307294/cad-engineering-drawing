# -*- coding: utf-8 -*-
"""DXF → PNG 本地渲染校验（免开 AutoCAD、不受窗口遮挡影响）

用法::

    python render_dxf.py 图.dxf 预览.png
    python render_dxf.py 图.dxf 局部.png --bbox 190,25,420,160
    python render_dxf.py 图.dxf 预览.png --white --dpi 200

要点：
    - 默认**黑底**。AutoCAD 7 号色是白色，在白底上看不见，会被误判成"图没画出来"。
    - 已内置中日韩字体回退，汉字不会渲染成方块（matplotlib 需能找到系统字体）。
    - --white 用浅底 + 深色线，适合放进文档/汇报材料。
"""
from __future__ import annotations

import argparse

import ezdxf
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from ezdxf.addons.drawing import RenderContext, Frontend
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend

CJK_FONTS = [
    "Microsoft YaHei", "SimHei", "SimSun", "FangSong", "KaiTi",
    "Noto Sans CJK SC", "Source Han Sans SC", "PingFang SC", "WenQuanYi Zen Hei",
]


def _setup_fonts():
    # matplotlib 侧也设一份，保证 ezdxf 之外的元素（标题、坐标）不出方块
    plt.rcParams["font.sans-serif"] = CJK_FONTS + list(plt.rcParams["font.sans-serif"])
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["axes.unicode_minus"] = False


# --white 时必须把浅色（白/黄/青）压成深色，否则在白底上等于消失
WHITE_MAP = {
    "#FFFFFF": "#111111", "#000000": "#111111",
    "#FFFF00": "#8A6D00", "#00FFFF": "#00697A", "#00FF00": "#1B7A1B",
    "#FF00FF": "#8A0B8A", "#FF0000": "#B00000", "#808080": "#444444",
    "#C0C0C0": "#555555", "#0000FF": "#00008B",
}


def _darken(cfg):
    """递归把配置里的浅色换成深色。"""
    try:
        for key, val in list(cfg.__dict__.items()):
            if isinstance(val, str) and val.upper() in WHITE_MAP:
                setattr(cfg, key, WHITE_MAP[val.upper()])
    except Exception:
        pass


def render(dxf_path, png_path, bbox=None, dpi=140, width=20, white=False):
    _setup_fonts()
    doc = ezdxf.readfile(dxf_path)
    msp = doc.modelspace()

    # figure 的纵横比必须与裁剪窗口一致，否则按 equal 纵横比渲染时
    # matplotlib 会自行扩展坐标范围（画面被拉伸/内容偏移）。
    if bbox:
        x0, y0, x1, y1 = bbox
        ratio = max((y1 - y0) / max(x1 - x0, 1e-9), 1e-6)
    else:
        ratio = 0.7
    fig = plt.figure(figsize=(width, width * ratio), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_axis_off()
    bg = "#FFFFFF" if white else "#000000"
    fig.patch.set_facecolor(bg)
    ax.set_facecolor(bg)

    # 背景与线条反差靠 fig/ax 的 facecolor，线条颜色交给 ezdxf 默认策略；
    # 关键：finalize=True 才能让 ezdxf 按内容自适应视角。
    ctx = RenderContext(doc)
    cfg = None
    if white:
        # 白底：用 ezdxf 自带颜色策略把全部线条转成深色（改图层 rgb 会破坏实体渲染）
        from ezdxf.addons.drawing.config import Configuration, ColorPolicy
        cfg = Configuration(color_policy=ColorPolicy.MONOCHROME_LIGHT_BG)
    if cfg is not None:
        Frontend(ctx, MatplotlibBackend(ax), config=cfg).draw_layout(
            msp, finalize=bbox is None)
    else:
        Frontend(ctx, MatplotlibBackend(ax)).draw_layout(msp, finalize=bbox is None)
    if bbox:
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlim(x0, x1)
        ax.set_ylim(y0, y1)
        if ax.yaxis_inverted():
            ax.invert_yaxis()
    else:
        ax.set_aspect("equal", adjustable="datalim")
    fig.savefig(png_path, facecolor=bg, edgecolor=bg)
    plt.close(fig)
    return png_path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("dxf")
    ap.add_argument("png")
    ap.add_argument("--bbox", default=None, help="x0,y0,x1,y1（模型坐标）")
    ap.add_argument("--dpi", type=int, default=140)
    ap.add_argument("--width", type=float, default=20, help="画布宽度（英寸）")
    ap.add_argument("--white", action="store_true", help="浅底深线")
    a = ap.parse_args()
    bb = [float(v) for v in a.bbox.split(",")] if a.bbox else None
    print(render(a.dxf, a.png, bb, a.dpi, a.width, a.white))
