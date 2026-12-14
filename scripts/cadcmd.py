# -*- coding: utf-8 -*-
"""AutoCAD COM 通道 —— 补齐 MCP 工具缺失的能力，并批量执行工程图命令。

前提：AutoCAD 必须已经在运行（本脚本只连接，不启动）。

子命令::

    python cadcmd.py status                        # 连接状态 / 当前图纸 / 单位
    python cadcmd.py vars                          # 打印关键系统变量
    python cadcmd.py setvar LTSCALE 2 DIMSCALE 2   # 批量设置系统变量
    python cadcmd.py lisp "(+ 1 2)"                # 执行 AutoLISP 表达式
    python cadcmd.py cmd "_.zoom" "_e"             # 逐行送命令行（SendCommand）
    python cadcmd.py run job.scr                   # 用 SCRIPT 命令执行脚本文件
    python cadcmd.py setup-gb --scale 2            # 国标制图环境初始化（幂等）
    python cadcmd.py hatch --boundary "0,0;100,0;100,60;0,60" --pattern ANSI31 --scale 3
    python cadcmd.py rect 0,0 300,200              # 矩形（闭合多段线）
    python cadcmd.py mirror <handle> 0,0 0,1       # 镜像（默认删原对象）
    python cadcmd.py offset <handle> 10            # 偏移
    python cadcmd.py array-rect <handle> 2 3 50 40 # 矩形阵列
    python cadcmd.py array-polar <handle> 6 360 0,0
    python cadcmd.py rotate <handle> 0,0 90
    python cadcmd.py scale <handle> 0,0 2
    python cadcmd.py delete <handle>
    python cadcmd.py table 0,0 5 7 8 30 40          # 明细栏表格
    python cadcmd.py pdf out.pdf --layout Layout1
    python cadcmd.py entities [--layer 图层]        # 列出实体（拿 handle）

坐标单位统一为毫米（mm），与 MCP 工具一致。
"""
from __future__ import annotations

import argparse
import math
import os
import sys
import time

try:
    import pythoncom
    import win32com.client
except ImportError:  # pragma: no cover
    sys.exit("缺少 pywin32。请执行：pip install pywin32")


# --------------------------------------------------------------------------
# 国标图层方案（GB/T 4457.4 图线 + GB/T 18686 CAD 图线分层）
# name, ACI 颜色, 线型, 线宽(1/100 mm)
# --------------------------------------------------------------------------
GB_LAYERS = [
    ("01-粗实线",     7, "Continuous", 50),
    ("02-细实线",     3, "Continuous", 25),
    ("04-细虚线",     4, "HIDDEN",     25),
    ("05-细点画线",   1, "CENTER",     25),
    ("07-细双点画线", 6, "PHANTOM",    25),
    ("08-尺寸标注",   2, "Continuous", 25),
    ("09-剖面线",     4, "Continuous", 18),
    ("10-文字",       3, "Continuous", 25),
    ("11-图框标题栏", 7, "Continuous", 50),
    ("VIEWPORTS",     7, "Continuous", 25),  # 视口边框，设为不打印
]

# 线型定义：文件名, 线型名
LINETYPES = [
    ("HIDDEN",  "acadiso.lin"),
    ("CENTER",  "acadiso.lin"),
    ("PHANTOM", "acadiso.lin"),
    ("DASHED",  "acadiso.lin"),
]

# 关键系统变量：[名称, 说明]
KEY_VARS = [
    ("INSUNITS",   "插入时的缩放单位，4=毫米"),
    ("MEASUREMENT", "0=英制 1=公制，影响线型/填充库"),
    ("LTSCALE",    "全局线型比例"),
    ("PSLTSCALE",  "布局视口线型比例，应为 1"),
    ("MSLTSCALE",  "模型空间注释性线型比例，建议 1"),
    ("CELTSCALE",  "当前对象线型比例"),
    ("DIMSCALE",   "标注全局比例（非注释性标注）"),
    ("DIMLFAC",    "标注测量比例因子，必须为 1"),
    ("DIMASSOC",   "标注关联性，应为 2"),
    ("DIMTXSTY",   "标注文字样式"),
    ("DIMBLK",     "箭头块"),
    ("LWDISPLAY",  "是否显示线宽，应为 1"),
    ("MIRRTEXT",   "镜像时文字是否反转，应为 0"),
    ("HPNAME",     "默认填充图案"),
    ("HPSCALE",    "默认填充比例"),
    ("ANNOAUTOSCALE", "注释性自动添加比例"),
]


# --------------------------------------------------------------------------
# 基础工具
# --------------------------------------------------------------------------
def connect():
    """连接到正在运行的 AutoCAD。

    早绑定（EnsureDispatch 带 typelib）的 Application 缺少 Documents.Item /
    SendCommand 等集合与命令接口，所以这里先用 GetActiveObject（晚绑定）建立
    连接，再尝试 EnsureDispatch 拿到完整接口；失败则退回晚绑定。
    """
    acad = None
    # 1) 优先拿带类型库的完整接口（Documents/SendCommand 都可用）
    try:
        acad = win32com.client.gencache.EnsureDispatch("AutoCAD.Application")
    except Exception:
        acad = None
    # 2) 退回晚绑定
    if acad is None:
        try:
            acad = win32com.client.GetActiveObject("AutoCAD.Application")
        except Exception:
            sys.exit("未检测到运行中的 AutoCAD。请先启动 AutoCAD 并打开/新建一张图纸。")
    # 3) AutoCAD 忙碌时会抛 RPC_E_CALL_REJECTED(-2147418111)，重试几次
    for attempt in range(6):
        try:
            doc = acad.ActiveDocument
            _ = doc.Name
            return acad, doc
        except Exception:
            if attempt == 5:
                sys.exit("AutoCAD 忙（正在执行命令或弹窗）。稍后重试，或先处理弹出对话框。")
            time.sleep(0.8)


def pt(text):
    """'x,y' 或 'x,y,z' → 三元组（mm）。"""
    parts = [float(v) for v in str(text).split(",")]
    while len(parts) < 3:
        parts.append(0.0)
    return parts


def variant_point(p):
    """VARIANT(double array[3])，AutoCAD COM 要求的点类型。"""
    return win32com.client.VARIANT(
        pythoncom.VT_ARRAY | pythoncom.VT_R8, [float(p[0]), float(p[1]), float(p[2])]
    )


def variant_objects(objs):
    """VARIANT(dispatch array)，用于 AppendOuterLoop 等需要对象数组的接口。"""
    return win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_DISPATCH, list(objs))


def normalize_path(path):
    """AutoCAD 脚本里用正斜杠最稳。"""
    return os.path.abspath(path).replace("\\", "/")


def show(value):
    """把 COM 返回值转成可打印文本。"""
    if isinstance(value, (tuple, list)):
        return "(" + ", ".join(f"{v:.4f}" if isinstance(v, float) else str(v) for v in value) + ")"
    return str(value)


# --------------------------------------------------------------------------
# 子命令实现
# --------------------------------------------------------------------------
def cmd_status(_a):
    acad, doc = connect()
    print(f"AutoCAD: {acad.Version if hasattr(acad, 'Version') else '?'}")
    print(f"图纸:    {doc.Name}")
    print(f"路径:    {doc.Path}")
    print("单位:    INSUNITS=%s" % doc.GetVariable("INSUNITS"))
    print("模型空间实体数: %d" % doc.ModelSpace.Count)
    layouts = [l.Name for l in doc.Layouts]
    print("布局:    " + ", ".join(layouts))
    return 0


def cmd_vars(a):
    _, doc = connect()
    for name, desc in KEY_VARS:
        try:
            val = doc.GetVariable(name)
        except Exception:
            val = "<不可用>"
        print(f"{name:<14} = {val!s:<16}  # {desc}")
    return 0


def cmd_setvar(a):
    _, doc = connect()
    pairs = a.pairs
    if len(pairs) % 2 != 0:
        sys.exit("setvar 需要成对的 NAME VALUE")
    for i in range(0, len(pairs), 2):
        name, raw = pairs[i], pairs[i + 1]
        if raw.lower() in ("true", "false"):
            value = 1 if raw.lower() == "true" else 0
        else:
            try:
                value = int(raw)
            except ValueError:
                try:
                    value = float(raw)
                except ValueError:
                    value = raw
        doc.SetVariable(name, value)
        print(f"{name} = {doc.GetVariable(name)}")
    return 0


def cmd_lisp(a):
    acad, doc = connect()
    expr = a.expr
    # IAcadApplication::Eval 直接求值 AutoLISP 并返回 VARIANT，最可靠；
    # 但依赖 VBA 组件，未安装时会抛「加载 VBA 时出现问题」，此时走文件回传。
    try:
        print(show(acad.Eval(expr)))
        return 0
    except Exception:
        pass
    out = os.path.join(os.environ.get("TEMP", "."), "_wb_lisp_out.txt")
    out_acad = normalize_path(out)
    if os.path.exists(out):
        os.remove(out)
    send_command(acad, '(vl-load-com)(setq __f (open "%s" "w"))'
                       '(write-line (vl-princ-to-string %s) __f)(close __f)' % (out_acad, expr))
    for _ in range(40):
        time.sleep(0.15)
        if os.path.exists(out):
            with open(out, "r", encoding="utf-8", errors="replace") as fh:
                print(fh.read().strip())
            os.remove(out)
            return 0
    print("(超时：AutoCAD 未回写结果)")
    return 1


def doc_from_acad(acad):
    """AutoCAD 2027 的早绑定文档对象没有 SendCommand / GetVariable，
    必须从 Application.Documents 重新取晚绑定对象。"""
    return acad.Documents.Item(acad.ActiveDocument.Name)


def send_command(acad, command_text):
    """经 Documents 晚绑定对象执行 SendCommand。"""
    doc = doc_from_acad(acad)
    doc.SendCommand(command_text if command_text.endswith("\n") else command_text + "\n")
    return doc


def cmd_cmd(a):
    """逐行送命令行，例如：cadcmd.py cmd "_.zoom _e" "_.regen" """
    acad, _ = connect()
    for line in a.lines:
        send_command(acad, line)
        time.sleep(0.08)
    print("已执行 %d 条命令" % len(a.lines))
    return 0


def cmd_run(a):
    _, doc = connect()
    acad, _ = connect()
    path = normalize_path(a.scr)
    if not os.path.isfile(path):
        sys.exit(f"脚本文件不存在: {path}")
    send_command(acad, '(command "_.script" "%s")' % path)
    time.sleep(1.2)
    print(f"已执行脚本: {path}")
    return 0


def cmd_setup_gb(a):
    acad, doc = connect()
    scale = a.scale

    # 1) 加载线型
    existing_lt = {lt.Name.upper() for lt in doc.Linetypes}
    for lt_name, lin_file in LINETYPES:
        if lt_name.upper() in existing_lt:
            continue
        try:
            doc.Linetypes.Load(lt_name, lin_file)
            print(f"  线型已加载: {lt_name}")
        except Exception as exc:
            print(f"  [警告] 线型 {lt_name} 加载失败: {exc}")

    # 2) 图层
    for name, color, lt_name, lw in GB_LAYERS:
        try:
            layer = doc.Layers.Add(name)
        except Exception:
            layer = doc.Layers.Item(name)
        layer.Color = color
        try:
            layer.Linetype = lt_name
        except Exception:
            pass
        try:
            layer.Lineweight = lw  # 13=0.13mm,18,25,35,50,70...
        except Exception:
            pass
        if name == "VIEWPORTS":
            try:
                layer.Plottable = False
            except Exception:
                pass
        print(f"  图层就绪: {name} (色{color} / {lt_name} / {lw})")

    # 3) 文字样式（长仿宋；无 SHX 时退回 TTF）
    acad_path = os.path.dirname(acad.Application.FullName) if hasattr(acad.Application, "FullName") else ""
    font_dir = os.path.join(acad_path, "Fonts")
    shx = os.path.join(font_dir, "gbeitc.shx")
    bigfont = os.path.join(font_dir, "gbcbig.shx")
    ts_name = "GB-长仿宋"
    try:
        ts = doc.TextStyles.Add(ts_name)
    except Exception:
        ts = doc.TextStyles.Item(ts_name)
    try:
        if os.path.isfile(shx):
            ts.fontFile = normalize_path(shx)
            if os.path.isfile(bigfont):
                ts.BigFontFile = normalize_path(bigfont)
        else:
            ts.fontFile = "simfang.ttf"
            print("  [提示] 未找到 gbeitc.shx，已退回 simfang.ttf")
    except Exception as exc:
        print(f"  [警告] 文字样式字体设置失败: {exc}")
    ts.Height = 0.0        # 高度由调用方指定
    ts.Width = 0.7         # 长仿宋宽高比 ≈ 0.7
    ts.ObliqueAngle = 0.0  # 汉字不倾斜；字母数字如需斜体改为 15
    print(f"  文字样式就绪: {ts_name}")

    # 4) 标注样式（GB/T 4458.4：实心闭合箭头、文字 3.5mm、界线超出 2mm）
    #    顺序很重要：必须先切到目标标注样式，再写系统变量，最后 CopyFrom。
    #    反过来的话 ActiveDimStyle 赋值会把新建样式的默认值（DIMSCALE=1）灌回当前变量。
    ds_name = "GB-3.5"
    try:
        ds = doc.DimStyles.Add(ds_name)
    except Exception:
        ds = doc.DimStyles.Item(ds_name)
    try:
        doc.ActiveDimStyle = ds
    except Exception as exc:
        print(f"  [警告] 切换标注样式失败: {exc}")
    settings = {
        "DIMSCALE": scale,     # 非注释性标注的全局比例
        "DIMLFAC": 1,          # 测量比例因子必须为 1
        "DIMZIN": 8,           # 抑制尾随零（配合整数显示）
        "DIMTXSTY": ts_name,
        "DIMTXT": 3.5,         # 尺寸数字字高
        "DIMASZ": 2.5,         # 箭头长度 ≈ 4×箭头宽，常用 2.5~3.5
        "DIMEXE": 2.0,         # 尺寸界线超出尺寸线
        "DIMEXO": 0.625,       # 尺寸界线起点偏移
        "DIMGAP": 0.875,       # 文字距尺寸线间隙
        "DIMDLI": 8.0,         # 基线标注间距
        "DIMTIH": 0,           # 尺寸线内文字不强制水平（机械按尺寸线方向）
        "DIMTOH": 0,
        "DIMTAD": 1,           # 文字置于尺寸线上方
        "DIMBLK": "",          # 默认实心闭合箭头
        "DIMDEC": 0,           # 小数位数（机械整数尺寸）；公差另设 DIMTDEC
        "DIMTDEC": 2,
        "DIMASSOC": 2,         # 标注关联
    }
    for k, v in settings.items():
        try:
            doc.SetVariable(k, v)
        except Exception:
            pass
    try:
        doc.ActiveDimStyle.CopyFrom(doc)
    except Exception as exc:
        print(f"  [警告] 标注样式写入失败: {exc}")
    print(f"  标注样式就绪: {ds_name} (DIMSCALE={doc.GetVariable('DIMSCALE')})")

    # 5) 系统变量
    for k, v in (
        ("MEASUREMENT", 1),   # 公制线型/填充库
        ("INSUNITS", 4),      # 毫米
        ("LUNITS", 2),        # 十进制
        ("LUPREC", 4),
        ("AUPREC", 2),
        ("LTSCALE", scale),
        ("PSLTSCALE", 1),
        ("MSLTSCALE", 1),
        ("CELTSCALE", 1),
        ("LWDISPLAY", 1),
        ("MIRRTEXT", 0),
        ("HPNAME", "ANSI31"),
        ("HPSCALE", scale),
        ("HPANG", 45),
        ("PDMODE", 3),
        ("ATTDIA", 0),
        ("FILEDIA", 0),
        ("CMDDIA", 0),
        ("EXPERT", 3),        # 抑制部分提示，便于脚本运行
        ("OSMODE", 4133),     # 端点+中点+圆心+交点+垂足+最近点
    ):
        try:
            doc.SetVariable(k, v)
        except Exception:
            pass
    print("  系统变量已按公制/国标设置")
    return 0


def cmd_hatch(a):
    _, doc = connect()
    ms = doc.ModelSpace

    # 生成边界闭合多段线（放在当前层，随后可删除）
    verts = [pt(v) for v in a.boundary.split(";")]
    pts = []
    for v in verts:
        pts.extend([float(v[0]), float(v[1])])
    pl = ms.AddLightWeightPolyline(win32com.client.VARIANT(
        pythoncom.VT_ARRAY | pythoncom.VT_R8, pts))
    pl.Closed = True
    pl.Update()

    hatch = ms.AddHatch(a.pattern_type, a.pattern, True)
    try:
        hatch.AppendOuterLoop(variant_objects([pl]))
    except Exception as exc:
        sys.exit(f"剖面线边界无效（需闭合且无自交）：{exc}")
    hatch.PatternScale = a.scale
    hatch.PatternAngle = math.radians(a.angle)
    if a.layer:
        hatch.Layer = a.layer
    hatch.Evaluate()
    pl.Delete()
    print(f"OK 剖面线已生成: {a.pattern} scale={a.scale} angle={a.angle} layer={hatch.Layer}")
    return 0


def cmd_rect(a):
    _, doc = connect()
    p0, p1 = pt(a.p0), pt(a.p1)
    x0, y0 = min(p0[0], p1[0]), min(p0[1], p1[1])
    x1, y1 = max(p0[0], p1[0]), max(p0[1], p1[1])
    coords = [x0, y0, x1, y0, x1, y1, x0, y1]
    ms = doc.ModelSpace
    pl = ms.AddLightWeightPolyline(win32com.client.VARIANT(
        pythoncom.VT_ARRAY | pythoncom.VT_R8, coords))
    pl.Closed = True
    pl.Update()
    print(f"OK 矩形 {x1-x0:g}×{y1-y0:g} handle={pl.Handle}")
    return 0


def _entity(doc, handle):
    return doc.HandleToObject(handle)


def cmd_mirror(a):
    _, doc = connect()
    ent = _entity(doc, a.handle)
    new_objs = ent.Mirror(variant_point(pt(a.p1)), variant_point(pt(a.p2)))
    handle = new_objs[0].Handle if isinstance(new_objs, (tuple, list)) else getattr(new_objs, "Handle", "?")
    if not a.keep:
        ent.Delete()
    print(f"OK 镜像完成，新对象 handle={handle}")
    return 0


def cmd_offset(a):
    _, doc = connect()
    ent = _entity(doc, a.handle)
    new_objs = ent.Offset(float(a.distance))
    hs = [getattr(o, "Handle", "?") for o in new_objs] if isinstance(new_objs, (tuple, list)) else [getattr(new_objs, "Handle", "?")]
    print("OK 偏移完成: " + ", ".join(hs))
    return 0


def cmd_array_rect(a):
    _, doc = connect()
    ent = _entity(doc, a.handle)
    res = ent.ArrayRectangular(int(a.rows), int(a.cols), 1, float(a.dr), float(a.dc), 0)
    n = len(res) if isinstance(res, (tuple, list)) else 1
    print(f"OK 矩形阵列 {a.rows}×{a.cols}，共 {n} 个对象")
    return 0


def cmd_array_polar(a):
    _, doc = connect()
    ent = _entity(doc, a.handle)
    res = ent.ArrayPolar(int(a.count), math.radians(float(a.angle)), variant_point(pt(a.center)))
    n = len(res) if isinstance(res, (tuple, list)) else 1
    print(f"OK 环形阵列 {a.count} 个")
    return 0


def cmd_rotate(a):
    _, doc = connect()
    ent = _entity(doc, a.handle)
    ent.Rotate(variant_point(pt(a.center)), math.radians(float(a.angle)))
    print("OK 旋转完成")
    return 0


def cmd_scale(a):
    _, doc = connect()
    ent = _entity(doc, a.handle)
    ent.ScaleEntity(variant_point(pt(a.center)), float(a.factor))
    print("OK 缩放完成")
    return 0


def cmd_delete(a):
    _, doc = connect()
    _entity(doc, a.handle).Delete()
    print("OK 已删除")
    return 0


def cmd_recover(_a):
    """AutoCAD 卡在某个未完成命令里时的急救。

    症状：任何 COM 调用都抛「被呼叫方拒绝接收呼叫 (-2147418111)」，
    或 mcp__autocad__* 连上但 active_document 为空。
    对策：把 AutoCAD 窗口前置 → 焦点送进绘图区 → 连按 ESC 三到五次。
    """
    try:
        import win32api
        import win32con
        import win32gui
    except ImportError:
        sys.exit("缺少 pywin32")

    target = 0

    def _find(hwnd, _):
        nonlocal target
        if win32gui.GetWindowText(hwnd).startswith("Autodesk AutoCAD"):
            target = hwnd

    win32gui.EnumWindows(_find, None)
    if not target:
        sys.exit("没找到 AutoCAD 主窗口，确认它已启动。")

    win32gui.ShowWindow(target, win32con.SW_MAXIMIZE)
    win32gui.BringWindowToTop(target)
    # Alt 轻按可绕过 Windows 的前台窗口限制
    win32api.keybd_event(0x12, 0, 0, 0)
    win32api.keybd_event(0x12, 0, win32con.KEYEVENTF_KEYUP, 0)
    try:
        win32gui.SetForegroundWindow(target)
    except Exception:
        pass
    time.sleep(0.8)

    l, t, r, b = win32gui.GetClientRect(target)
    win32api.SetCursorPos((l + int((r - l) * 0.5), t + int((b - t) * 0.4)))
    time.sleep(0.2)
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
    time.sleep(0.3)

    for _ in range(5):
        win32api.keybd_event(0x1B, 0, 0, 0)
        win32api.keybd_event(0x1B, 0, win32con.KEYEVENTF_KEYUP, 0)
        time.sleep(0.3)
    print("已发送 5 次 ESC。稍等 2 秒后执行 `cadcmd.py status` 复检。")
    time.sleep(2.0)
    return 0


def cmd_table(a):
    _, doc = connect()
    ms = doc.ModelSpace
    ins = pt(a.insert)
    tbl = ms.AddTable(variant_point(ins), int(a.rows), int(a.cols), float(a.rowh), float(a.colw))
    if a.layer:
        tbl.Layer = a.layer
    if a.title:
        tbl.SetText(0, 0, a.title)
    for item in a.cell:
        r, c, text = item.split(",", 2)
        tbl.SetText(int(r), int(c), text)
    print(f"OK 表格已插入 {a.rows}×{a.cols} handle={tbl.Handle}")
    return 0


def cmd_pdf(a):
    """导出 PDF。

    实测结论（别再走弯路）：
      - `Plot.PlotToFile` 常常静默返回成功但**不落文件**，不可用。
      - `-PLOT` 命令行序列的提示项在不同版本/配置下会变（是否弹出"图纸尺寸"、
        是否询问打印样式表都不一样），靠猜回答会把 AutoCAD 卡在交互提示里，
        后续所有 COM 调用都报「被呼叫方拒绝接收呼叫」。
    因此这里只做**可验证的两件事**：
      1) 用 Layouts.Item + Plot 对象先按当前页面设置尝试输出一次；
      2) 立刻检查文件是否真的生成，没生成就明确报错并给出人工路径。
    """
    acad, _ = connect()
    doc = doc_from_acad(acad)
    out = normalize_path(a.pdf)
    if os.path.exists(out):
        os.remove(out)

    try:
        layout = doc.Layouts.Item(a.layout)
        doc.ActiveLayout = layout
        if a.pc3:
            layout.ConfigName = a.pc3
        doc.Plot.PlotToFile(out)
    except Exception as exc:
        print(f"[提示] PlotToFile 调用异常: {exc}")

    for _ in range(20):
        time.sleep(0.5)
        if os.path.exists(out) and os.path.getsize(out) > 0:
            print(f"OK 已导出 PDF: {out} ({os.path.getsize(out)} bytes)")
            return 0

    print("[失败] PDF 未生成。建议人工导出（更可靠）：")
    print("  1) AutoCAD 里切换到目标布局，右键选项卡 → 页面设置管理器，选图幅/打印样式(monochrome.ctb)/比例1:1")
    print("  2) 命令 PUBLISH 选布局 → 发布为 PDF；或 Ctrl+P → 打印机选 DWG To PDF.pc3 → 勾选'打印到文件'")
    print("  3) 批量多张：PUBLISH 一次输出整本")
    return 1


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(description="AutoCAD COM 通道")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="连接状态").set_defaults(func=cmd_status)
    sub.add_parser("vars", help="关键系统变量").set_defaults(func=cmd_vars)
    sub.add_parser("recover", help="AutoCAD 卡命令时按 ESC 急救").set_defaults(func=cmd_recover)

    p = sub.add_parser("setvar")
    p.add_argument("pairs", nargs="+")
    p.set_defaults(func=cmd_setvar)

    p = sub.add_parser("lisp")
    p.add_argument("expr")
    p.set_defaults(func=cmd_lisp)

    p = sub.add_parser("cmd", help="逐行送命令行")
    p.add_argument("lines", nargs="+")
    p.set_defaults(func=cmd_cmd)

    p = sub.add_parser("run", help="执行 .scr 脚本文件")
    p.add_argument("scr")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("setup-gb", help="国标制图环境初始化")
    p.add_argument("--scale", type=float, default=1.0, help="出图比例分母，如 1:2 填 2")
    p.set_defaults(func=cmd_setup_gb)

    p = sub.add_parser("hatch", help="生成剖面线")
    p.add_argument("--boundary", required=True, help="闭合顶点 'x,y;x,y;...'")
    p.add_argument("--pattern", default="ANSI31")
    p.add_argument("--pattern-type", dest="pattern_type", type=int, default=1,
                   help="0=用户定义 1=预定义 2=自定义")
    p.add_argument("--scale", type=float, default=1.0)
    p.add_argument("--angle", type=float, default=45.0)
    p.add_argument("--layer", default="09-剖面线")
    p.set_defaults(func=cmd_hatch)

    p = sub.add_parser("rect", help="矩形（闭合多段线）")
    p.add_argument("p0")
    p.add_argument("p1")
    p.set_defaults(func=cmd_rect)

    p = sub.add_parser("mirror")
    p.add_argument("handle")
    p.add_argument("p1")
    p.add_argument("p2")
    p.add_argument("--keep", action="store_true", help="保留原对象")
    p.set_defaults(func=cmd_mirror)

    p = sub.add_parser("offset")
    p.add_argument("handle")
    p.add_argument("distance")
    p.set_defaults(func=cmd_offset)

    p = sub.add_parser("array-rect")
    p.add_argument("handle")
    p.add_argument("rows")
    p.add_argument("cols")
    p.add_argument("dr")
    p.add_argument("dc")
    p.set_defaults(func=cmd_array_rect)

    p = sub.add_parser("array-polar")
    p.add_argument("handle")
    p.add_argument("count")
    p.add_argument("angle")
    p.add_argument("center")
    p.set_defaults(func=cmd_array_polar)

    p = sub.add_parser("rotate")
    p.add_argument("handle")
    p.add_argument("center")
    p.add_argument("angle")
    p.set_defaults(func=cmd_rotate)

    p = sub.add_parser("scale")
    p.add_argument("handle")
    p.add_argument("center")
    p.add_argument("factor")
    p.set_defaults(func=cmd_scale)

    p = sub.add_parser("delete")
    p.add_argument("handle")
    p.set_defaults(func=cmd_delete)

    p = sub.add_parser("table", help="插入明细栏表格")
    p.add_argument("insert")
    p.add_argument("rows")
    p.add_argument("cols")
    p.add_argument("rowh")
    p.add_argument("colw")
    p.add_argument("--layer", default="11-图框标题栏")
    p.add_argument("--title", default=None)
    p.add_argument("--cell", action="append", default=[], help="'行,列,文字'")
    p.set_defaults(func=cmd_table)

    p = sub.add_parser("pdf")
    p.add_argument("pdf")
    p.add_argument("--layout", default="Layout1")
    p.add_argument("--pc3", default="DWG To PDF.pc3")
    p.add_argument("--paper", default="ISO_A3 (420.00 x 297.00 MM)",
                   help="图纸尺寸名，需与 pc3 支持的一致，如 ISO_A2/ISO_A4")
    p.add_argument("--orientation", default="Landscape", choices=["Landscape", "Portrait"])
    p.add_argument("--scale", default="1:1", help="打印比例；布满图幅用 Fit")
    p.add_argument("--ctb", default="monochrome.ctb", help="打印样式表")
    p.set_defaults(func=cmd_pdf)

    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
