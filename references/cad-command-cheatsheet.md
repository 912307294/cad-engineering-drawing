# CAD 命令速查（AutoCAD）

分三栏对照：**命令 / 快捷键** → 用法 → **本技能对应的自动化接口**。
MCP = `mcp__autocad__*`；COM = `scripts/cadcmd.py` 子命令。

## 1. 环境与单位

| 命令 | 快捷键 | 用法 | 自动化 |
|---|---|---|---|
| UNITS | UN | 图形单位（十进制、精度 0.0000） | `cadcmd.py setvar LUNITS 2 LUPREC 4` |
| INSUNITS | — | 插入单位，4=毫米 | `setvar INSUNITS 4` |
| MEASUREMENT | — | 0=英制 1=公制（决定线型/填充库） | `setvar MEASUREMENT 1` |
| LIMITS | — | 图形界限（1:1 绘制时可不管） | — |
| OPTIONS | OP | 选项（含"允许其他应用访问"） | — |
| LAYER | LA | 图层管理器 | MCP `create_layer` / `cadcmd.py setup-gb` |
| LINETYPE | LT | 加载线型（acadiso.lin） | `setup-gb` 自动加载 |
| LTSCALE | LTS | 全局线型比例 = 比例分母 | `setvar LTSCALE 2` |
| LWEIGHT | LW | 线宽设置 | `setvar LWDISPLAY 1` |
| STYLE | ST | 文字样式 | `setup-gb` 建 `GB-长仿宋` |
| DIMSTYLE | D | 标注样式 | `setup-gb` 建 `GB-3.5` |
| PURGE | PU | 清理无用图层/块/样式 | `cmd "_.purge _all * _n"` |
| AUDIT | — | 检查并修复图形错误 | `cmd "_.audit _y"` |

## 2. 绘图

| 命令 | 快捷键 | 说明 | 自动化 |
|---|---|---|---|
| LINE | L | 直线段 | MCP `draw_line` |
| PLINE | PL | 多段线（连续、可闭合、可带宽度） | MCP `draw_polyline` / `cadcmd.py rect` |
| RECTANG | REC | 矩形（实际是闭合多段线） | `cadcmd.py rect x0,y0 x1,y1` |
| CIRCLE | C | 圆 | MCP `draw_circle` |
| ARC | A | 圆弧（逆时针） | MCP `draw_arc` |
| ELLIPSE | EL | 椭圆 | `cmd "_.ellipse ..."` |
| POLYGON | POL | 正多边形 | `cmd "_.polygon 6 0,0 _c 50"` |
| SPLINE | SPL | 样条曲线（波浪线、断裂线） | `cmd "_.spline ..."` |
| POINT | PO | 点（`PDMODE=3` 显示为 ×） | `setvar PDMODE 3` |
| XLINE | XL | 构造线（无限长辅助线） | — |
| HATCH | H | 剖面线 | `cadcmd.py hatch --boundary ... --pattern ANSI31` |
| BOUNDARY | BO | 由封闭区域生成多段线（打剖面线前清理边界） | `cmd "_.boundary ..."` |
| REGION | REG | 面域 | — |
| MTEXT | MT / T | 多行文字（技术要求） | MCP `draw_text`（单行） |
| TEXT | DT | 单行文字 | MCP `draw_text` |
| BLOCK | B | 定义块（粗糙度符号、序号球、图框） | — |
| INSERT | I | 插入块 | MCP `insert_block` |
| WBLOCK | W | 写块（导出图框模板） | — |
| TABLE | TB | 表格（明细栏） | `cadcmd.py table` |

## 3. 修改

| 命令 | 快捷键 | 说明 | 自动化 |
|---|---|---|---|
| ERASE | E / Del | 删除 | `cadcmd.py delete <handle>` |
| MOVE | M | 移动 | MCP `move_entity` |
| COPY | CO / CP | 复制 | MCP `copy_entity` / `cadcmd.py copy` |
| MIRROR | MI | 镜像（`MIRRTEXT=0` 文字不反转） | `cadcmd.py mirror <handle> p1 p2` |
| OFFSET | O | 偏移（壁厚、台阶） | `cadcmd.py offset <handle> <d>` |
| TRIM | TR | 修剪 | `cmd "_.trim ..."` |
| EXTEND | EX | 延伸 | `cmd "_.extend ..."` |
| FILLET | F | 圆角（半径 0 = 交角） | `cmd "_.fillet _r 5 ..."` |
| CHAMFER | CHA | 倒角 | `cmd "_.chamfer _d 2 2 ..."` |
| ROTATE | RO | 旋转 | `cadcmd.py rotate <handle> c a` |
| SCALE | SC | 缩放 | `cadcmd.py scale <handle> c f` |
| STRETCH | S | 拉伸（必须用交叉窗口选点） | `cmd "_.stretch ..."` |
| ARRAY | AR | 阵列（矩形/环形/路径） | `cadcmd.py array-rect` / `array-polar` |
| BREAK | BR | 打断 | — |
| JOIN | J | 合并为多段线 | `cmd "_.join ..."` |
| EXPLODE | X | 分解（少用，会破坏块关联） | — |
| MATCHPROP | MA | 特性匹配（统一到正确图层最快的办法） | `cmd "_.matchprop ..."` |
| LENGTHEN | LEN | 改变长度（中心线外伸 2~5mm 就用它） | `cmd "_.lengthen _de 3 ..."` |

## 4. 标注

| 命令 | 快捷键 | 说明 | 自动化 |
|---|---|---|---|
| DIMLINEAR | DLI | 线性（水平/竖直） | MCP `add_linear_dimension`（orientation） |
| DIMALIGNED | DAL | 对齐（斜边真实长度） | MCP `add_linear_dimension`（aligned） |
| DIMRADIUS | DRA | 半径 `R` | `cmd "_.dimradius ..."` |
| DIMDIAMETER | DDI | 直径 `Φ` | `cmd "_.dimdiameter ..."` |
| DIMANGULAR | DAN | 角度 | `cmd "_.dimangular ..."` |
| DIMBASELINE | DBA | 基线标注 | `cmd "_.dimbaseline ..."` |
| DIMCONTINUE | DCO | 连续标注 | `cmd "_.dimcontinue ..."` |
| DIMCENTER | DCE | 圆心标记 | `cmd "_.dimcenter ..."` |
| DIMORDINATE | DOR | 坐标标注（施工图常用） | `cmd "_.dimordinate ..."` |
| MLEADER | MLE | 多重引线（序号、注释） | `cmd "_.mleader ..."` |
| TOLERANCE | TOL | 形位公差框格 | `cmd "_.tolerance ..."` |
| DIMEDIT | DED | 编辑标注文字位置/倾斜 | — |
| -DIMSTYLE | — | 命令行改标注样式（脚本友好） | `setvar DIM*` |
| -DIMOVERRIDE | — | 单标注覆盖 | — |

## 5. 视图与布局

| 命令 | 快捷键 | 说明 | 自动化 |
|---|---|---|---|
| ZOOM | Z | `E` 全图 / `1/2XP` 视口比例 | MCP `zoom_extents` / `cmd "_.zoom _e"` |
| PAN | P | 平移 | — |
| REGEN | RE | 重生成（修虚线显示） | `cmd "_.regen"` |
| VPORTS | — | 视口管理 | `list_layouts` |
| MVIEW | MV | 在布局建视口 | `cmd "_.mview ..."` |
| VPCLIP | — | 异形视口裁剪 | `cmd "_.vpclip ..."` |
| VPLAYER | — | 视口内图层冻结 | `cmd "_.vplayer ..."` |
| LAYISO / LAYUNISO | — | 图层隔离/取消隔离 | — |
| LAYFRZ / LAYOFF | — | 冻结/关闭图层 | `set_layer_properties` |
| VIEW | V | 命名视图（存常用视图位） | — |
| SCALELISTEDIT | — | 编辑比例列表 | — |
| PAGESETUP | — | 页面设置（图幅/打印样式/比例） | — |
| PLOT | Ctrl+P | 打印 | `cadcmd.py pdf` |
| PUBLISH | — | 批量出图 | — |
| EXPORTPDF | — | 导出 PDF | `cadcmd.py pdf` |
| SCRIPT | SCR | 执行脚本文件 | `cadcmd.py run x.scr` |

## 6. 查询

| 命令 | 快捷键 | 说明 |
|---|---|---|
| DIST | DI | 两点距离（校验"是不是真 1:1"） |
| AREA | AA | 面积 |
| LIST | LI | 实体数据（看图层、线型、长度） |
| ID | — | 点坐标 |
| MASSPROP | — | 质量特性（面积、惯性矩） |
| PROPERTIES | Ctrl+1 | 特性面板（改 `DisplayLocked`、注释性比例） |
| QUICKSELECT | QSELECT | 按图层/类型批量选择（清理错层图元） |

## 7. 功能键与常用组合

| 键 | 作用 |
|---|---|
| F3 | 对象捕捉开/关（`OSMODE`） |
| F8 | 正交（画水平/垂直线必备） |
| F10 / F11 | 极轴追踪 / 对象追踪 |
| F12 | 动态输入 |
| F2 | 文本窗口（看命令历史，排错必用） |
| Ctrl+R | 在布局的多个视口间循环 |
| Ctrl+0 | 清屏（最大化绘图区） |
| 空格 / 回车 | 确认命令；空命令时重复上一条命令 |

**对象捕捉替代**：命令执行中输入 `MID`（中点）、`END`（端点）、`CEN`（圆心）、`INT`（交点）、`PER`（垂足）、`TAN`（切点）、`NEA`（最近点）、`PAR`（平行），临时覆盖当前捕捉设置。

## 8. COM 自动化写法（Python + pywin32）

```python
import win32com.client, pythoncom

acad = win32com.client.GetActiveObject("AutoCAD.Application")   # 只连不启
doc  = acad.ActiveDocument

# 点坐标必须包 VARIANT(VT_ARRAY|VT_R8)
def V(p):
    return win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8,
                                   [float(p[0]), float(p[1]), 0.0])

ms = doc.ModelSpace
ms.AddLine(V([0, 0]), V([300, 0]))
ms.AddCircle(V([30, 30]), 15)

# 标注：AddDimRotated(界线1, 界线2, 尺寸线位置, 文字位置, 角度)
ms.AddDimRotated(V([0, 0]), V([300, 0]), V([150, -30]), V([150, -30]), 0)

# 偏移 / 镜像 / 阵列（返回新对象或对象数组）
for obj in doc.ModelSpace:
    if obj.ObjectName == "AcDbCircle":
        doc.HandleToObject(obj.Handle).Offset(5)

# 剖面线：边界必须是闭合对象，用 AppendOuterLoop + Evaluate
pl = ms.AddLightWeightPolyline(win32com.client.VARIANT(
        pythoncom.VT_ARRAY | pythoncom.VT_R8, [0, 0, 100, 0, 100, 50, 0, 50]))
pl.Closed = True
h = ms.AddHatch(1, "ANSI31", True)          # 1=预定义图案
h.AppendOuterLoop(win32com.client.VARIANT(
        pythoncom.VT_ARRAY | pythoncom.VT_DISPATCH, [pl]))
h.PatternScale = 3; h.PatternAngle = 0.785  # 弧度
h.Evaluate(); pl.Delete()

# 系统变量与命令
doc.GetVariable("LTSCALE"); doc.SetVariable("LTSCALE", 2.0)
doc.SendCommand('_.zoom _e\n')

# 保存（25 = AutoCAD 2013 DXF，64 = 2018 DXF，61 = 2013 DWG 之类的码见官方枚举）
doc.SaveAs("C:/temp/out.dxf", 25)
```

**避坑**

- 2027 版 `ActiveDocument.SendCommand` 可能不存在 → 用 `acad.Documents.Item(name).SendCommand(...)`。
- `Application.Eval` 依赖 VBA 组件；未装 VBA 时报"加载 VBA 时出现问题"。
- AutoCAD 忙（有未完成命令/对话框）时所有调用抛 `RPC_E_CALL_REJECTED`，需重试；`cadcmd.py recover` 可急救。
- 单位是**图形单位**，与 `INSUNITS` 无关；脚本一律按 mm 传值。

## 9. 出图命令的风险等级（重要）

| 方式 | 可否脚本化 | 说明 |
|---|---|---|
| `Plot.PlotToFile(path)` | 不建议 | 常静默"成功"但不生成文件，无法判断真伪 |
| `-plot` 命令序列 | **禁止** | 提示项随版本变化，猜错会把 CAD 卡死在交互状态 |
| `PUBLISH`（命令或 UI） | 可，但需模板 | 最稳的批量方式：先给每个布局配好页面设置，再一次发布 PDF |
| `Ctrl+P` → 打印到文件 | 人工 | 单张、要求高时用 |
| `EXPORTPDF` | 可 | 比 `-plot` 稳，但仍会弹文件对话框，需 `FILEDIA=0` |
| DXF → 第三方渲染 | 可，最稳 | 只是**预览校验**用，不替代正式出图 |

结论：**正式 PDF 交给 PUBLISH/人工**；脚本只负责"画对图 + 自检预览"。
