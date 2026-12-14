# -*- coding: utf-8 -*-
"""生成国标图框 + 标题栏 + 明细栏的 DXF 模板（A0~A4，1:1 纸面尺寸）。

用法::

    python template_frame.py --size A3 --out A3_frame.dxf
    python template_frame.py --size A2 --out A2_frame.dxf --rows 6   # 明细栏 6 行
    python template_frame.py --size A4 --out A4_frame.dxf --simple  # 简化标题栏 180x32

生成的图框按「纸面 1:1」绘制（A3 = 420×297）。在布局里直接 1:1 插入；
若要在模型空间用，按出图比例放大 N 倍后再插入（1:2 → 放大 2 倍）。

依赖：ezdxf（可用 ~/.workbuddy/binaries/python/envs/cad 或 default 环境）
"""
from __future__ import annotations

import argparse

import ezdxf
from ezdxf.enums import TextEntityAlignment

# 幅面: (宽 B, 高 L)  单位 mm —— 工程图默认横放（长边水平）
SIZES = {
    "A0": (1189, 841),
    "A1": (841, 594),
    "A2": (594, 420),
    "A3": (420, 297),
    "A4": (297, 210),
}

C_MARGIN = 25.0   # 装订边
E_MARGIN = {"A0": 10.0, "A1": 10.0, "A2": 10.0, "A3": 5.0, "A4": 5.0}

TITLE_W = 180.0
TITLE_H = 56.0
TITLE_H_SIMPLE = 32.0

# 明细栏列宽（GB/T 10609.2 推荐值，合计 = 标题栏宽 180）
BOM_COLS = [8.0, 40.0, 40.0, 12.0, 24.0, 16.0, 40.0]
BOM_HEAD = ["序号", "代号", "名称", "数量", "材料", "单重", "备注"]
BOM_ROW_H = 7.0


def _layers(doc):
    spec = [
        ("11-图框标题栏", 7, 0.5),
        ("02-细实线", 3, 0.25),
        ("10-文字", 3, 0.25),
    ]
    for name, color, lw in spec:
        if name not in doc.layers:
            doc.layers.add(name, color=color, lineweight=int(lw * 100))
    return {n: n for n, _, _ in spec}


def _frame(msp, w, h, e_margin):
    """外框 + 内框。原点在图纸左下角。"""
    L = "11-图框标题栏"
    # 纸边（细实线，可选但便于核对）
    msp.add_lwpolyline([(0, 0), (w, 0), (w, h), (0, h)], close=True,
                       dxfattribs={"layer": "02-细实线"})
    # 图框（粗实线）：左边留装订边 c，其余 e
    msp.add_lwpolyline(
        [(C_MARGIN, e_margin), (w - e_margin, e_margin),
         (w - e_margin, h - e_margin), (C_MARGIN, h - e_margin)],
        close=True, dxfattribs={"layer": L})


def _title_block(msp, w, h, e_margin, simple=False):
    """标题栏贴在右下角，外框与图框重合。"""
    L = "11-图框标题栏"
    X = "11-图框标题栏"
    t_h = TITLE_H_SIMPLE if simple else TITLE_H
    x1 = w - e_margin
    y1 = e_margin
    x0 = x1 - TITLE_W
    y0 = y1 + t_h

    msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
                       close=True, dxfattribs={"layer": L})

    if simple:
        # 180×32：名称 / 比例 / 图号 / 日期
        msp.add_line((x0, y0 + 16), (x1, y0 + 16), dxfattribs={"layer": X})
        msp.add_line((x0 + 90, y0 + 16), (x1, y0 + 16), dxfattribs={"layer": X})
        msp.add_line((x0 + 120, y0), (x0 + 120, y0 + 16), dxfattribs={"layer": X})
        msp.add_line((x0 + 90, y0), (x0 + 90, y0 + 16), dxfattribs={"layer": X})
        labels = [(x0 + 4, y0 + 22, "名称"), (x0 + 4, y0 + 5, "设计"),
                  (x0 + 94, y0 + 5, "比例"), (x0 + 124, y0 + 5, "图号")]
        for lx, ly, txt in labels:
            _text(msp, txt, lx, ly, 3.5)
            _text(msp, "", lx + 20, ly, 3.5)
        return (x0, y0, x1, y1)

    # 标准 180×56
    # 横向分隔：底行 8（签字行）/ 中 24 / 顶 24
    msp.add_line((x0, y0 + 8), (x1, y0 + 8), dxfattribs={"layer": X})
    msp.add_line((x0, y0 + 32), (x1, y0 + 32), dxfattribs={"layer": X})
    # 竖向分隔（底行 5 格）
    for i in range(1, 5):
        xx = x0 + TITLE_W * i / 5
        msp.add_line((xx, y0), (xx, y0 + 8), dxfattribs={"layer": X})
    # 中行（材料/重量/比例/图号）
    for xx in (x0 + 30, x0 + 62, x0 + 92, x0 + 120):
        msp.add_line((xx, y0 + 8), (xx, y0 + 32), dxfattribs={"layer": X})
    # 顶行（名称大字区）
    msp.add_line((x0 + 120, y0 + 32), (x0 + 120, y0 + 56), dxfattribs={"layer": X})

    cells = [
        (x0 + 4, y0 + 18, "材料"), (x0 + 34, y0 + 18, "重量"),
        (x0 + 66, y0 + 18, "比例"), (x0 + 96, y0 + 18, "图号"),
        (x0 + 2, y0 + 36, "名称"),
        (x0 + 2, y0 + 2, "设计"), (x0 + 38, y0 + 2, "审核"),
        (x0 + 74, y0 + 2, "批准"), (x0 + 110, y0 + 2, "日期"), (x0 + 146, y0 + 2, "张次"),
    ]
    for tx, ty, txt in cells:
        _text(msp, txt, tx, ty, 3.5)
    return (x0, y0, x1, y1)


def _bom(msp, title_box, rows=5):
    """明细栏：紧贴标题栏上方，自下而上编号（最后一行数据紧贴标题栏顶边）。"""
    x0, y0, x1, y1 = title_box
    L = "11-图框标题栏"
    X = "11-图框标题栏"
    total_w = sum(BOM_COLS)
    left = x1 - total_w
    base = y1                              # 底边 = 标题栏顶边
    head_y = base + rows * BOM_ROW_H       # 表头起始
    top_y = head_y + BOM_ROW_H

    msp.add_lwpolyline([(left, base), (x1, base), (x1, top_y), (left, top_y)],
                       close=True, dxfattribs={"layer": L})

    for i in range(rows + 2):             # 含表头行
        yy = base + i * BOM_ROW_H
        msp.add_line((left, yy), (x1, yy), dxfattribs={"layer": X})

    acc = left
    for cw in BOM_COLS[:-1]:
        acc += cw
        msp.add_line((acc, base), (acc, top_y), dxfattribs={"layer": X})

    acc = left
    for cw, name in zip(BOM_COLS, BOM_HEAD):
        _text(msp, name, acc + 1.5, head_y + 2.2, 3.0)
        acc += cw

    # 自下而上的序号 1..rows（第 1 项紧贴标题栏）
    for i in range(rows):
        _text(msp, str(i + 1), left + 2.5, base + i * BOM_ROW_H + 2.2, 3.0)
    return (left, base, x1, top_y)


def _text(msp, txt, x, y, height, layer="10-文字"):
    t = msp.add_text(txt, dxfattribs={
        "height": height, "layer": layer, "style": _STYLE[0], "width": 0.7})
    t.set_placement((x, y), align=TextEntityAlignment.LEFT)
    return t


_STYLE = ["GB-长仿宋"]


def _text_style(doc):
    """建一个带中文字形的文字样式。

    坑：Standard 样式默认 font='txt'（单线体，无汉字字形），直接写中文在
    第三方渲染器里会变成方块/乱码。这里用 TTF（simfang.ttf，长仿宋）作为
    样式字体，AutoCAD 与其他渲染器都能定位到系统字体。
    若本机无 simfang.ttf，退回 simhei.ttf；导入 AutoCAD 后可改成
    gbeitc.shx + gbcbig.shx 以严格符合国标字形。
    """
    name = "GB-长仿宋"
    if name in doc.styles:
        return name
    for candidate in ("simfang.ttf", "simsun.ttc", "simhei.ttf"):
        try:
            doc.styles.add(name, font=candidate)
            return name
        except Exception:
            continue
    return "Standard"


def build(size="A3", rows=5, simple=False, out="frame.dxf"):
    if size.upper() not in SIZES:
        raise SystemExit(f"不支持的幅面: {size}，可选 {', '.join(SIZES)}")
    w, h = SIZES[size.upper()]
    e = E_MARGIN[size.upper()]

    doc = ezdxf.new("R2013", setup=True)
    # 中文关键：先声明 UTF-8 编码（DXF R2007+ 默认 UTF-8，但 ezdxf 建文件默认 cp1252），
    # 再声明代码页 ANSI_936。否则中文写进去变 \U+XXXX 转义或被当 cp1252 解码成乱码。
    doc.encoding = "utf-8"
    doc.header["$DWGCODEPAGE"] = "ANSI_936"
    doc.header["$INSUNITS"] = 4      # 毫米
    doc.header["$MEASUREMENT"] = 1   # 公制
    doc.header["$LTSCALE"] = 1.0
    _layers(doc)
    _text_style(doc)
    msp = doc.modelspace()

    _frame(msp, w, h, e)
    box = _title_block(msp, w, h, e, simple=simple)
    if not simple and rows > 0:
        _bom(msp, box, rows=rows)

    doc.saveas(out, encoding="utf-8")
    return out, (w, h)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", default="A3", help="A0/A1/A2/A3/A4")
    ap.add_argument("--rows", type=int, default=5, help="明细栏数据行数")
    ap.add_argument("--simple", action="store_true", help="简化标题栏 180×32")
    ap.add_argument("--out", default="frame.dxf")
    a = ap.parse_args()
    path, wh = build(a.size, a.rows, a.simple, a.out)
    print(f"OK {a.size} {wh[0]:g}×{wh[1]:g} mm → {path}")
