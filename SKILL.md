---
name: cad-engineering-drawing
display_name: 'CAD 工程图绘制'
display_name_en: 'CAD Engineering Drawing'
version: '1.0.0'
description: 在 AutoCAD 中绘制工程图（机械零件图/装配图/建筑与结构施工图）的完整作业方法：环境与单位设定、国标图层线型、几何绘制与修改、视图与剖视表达、尺寸与公差标注、明细栏标题栏、布局视口出图与 PDF 导出、成图自检。适用于"画工程图/画零件图/画装配图/CAD 怎么画/出图/补标注/改成国标/帮我检查这张图"等请求，也适用于批量化程序出图与既有图纸的规范化整改。触发词：CAD 画图、工程图、三视图、剖视图、工程制图、AutoCAD 出图、图层线型、尺寸标注、图纸空间、布局视口、GB 制图、出图比例。
description_en: 'Methodology for producing engineering drawings in AutoCAD: units, layer/linetype standards, geometry and edit workflows, orthographic and section views, dimensioning, BOM/title blocks, layouts and plotting, and drawing QA. Includes COM automation scripts.'
agent_created: true
---

# CAD 工程图绘制

## 用途

把「要表达的零件/部件 + 出图要求」变成一张**可加工、可校审、可打印**的工程图。核心不是记住命令，而是按固定顺序推进：**先定环境 → 再画几何 → 后补标注 → 最后出图**。顺序错了必然返工。

## 何时使用

- 要画机械零件图 / 装配图 / 三视图 / 剖视图 / 局部放大图
- 要把草图、设计计算书、Excel 参数表落成规范图纸
- 已有 DWG/DXF 需要整改（图层混乱、标注跑位、线型不对、出图比例错）
- 要把图纸导成 PDF、批量出图、做图框标题栏模板

不适用：纯效果图、无尺寸要求的示意图；工程量计算走 `cad-quantity-takeoff`；国标减速器整机出图走 `gb-mech-drawings`（本技能提供通用方法与自动化通道，那个技能提供特定部件的几何清单）。

与已有技能的分工：

| 技能 | 负责 |
|---|---|
| **cad-engineering-drawing**（本技能） | 通用方法 + 国标规范 + AutoCAD COM 自动化 + 自检渲染 |
| `gb-mech-drawings` | 减速器等具体部件的几何清单、装配图专属画法 |
| `cad-quantity-takeoff` | 从已有图纸反算工程量（读图，不是画图） |

## 铁律（先记住这五条，能避开 80% 的坑）

1. **模型空间永远 1:1 绘制**，1 图形单位 = 1 mm。比例只属于视口和打印，不属于几何。
2. **先设单位再动手**：`INSUNITS=4`（毫米）、`MEASUREMENT=1`（公制线型/填充库）、`LUNITS=2`、`LUPREC=4`。改晚了不会自动缩放已有几何。
3. **所有图元必须归层**，不留在 0 层。图层 = 颜色 + 线型 + 线宽的唯一来源，不要逐对象改。
4. **尺寸标注不重复、不矛盾、不手动改字**。`DIMLFAC` 必须是 1，`TextOverride` 不要填死数字（要填只能填 `<>`）。
5. **视口设好比例立刻锁死**，并放到不打印图层。否则滚一下滚轮，出图比例就废了。

## 核心流程

### 第 0 步：确认意图（缺一个都不要开始画）

先问清 / 自行确认四件事，答不上就按最保守的默认走并在交付说明里写明：

| 要素 | 需要确认 | 默认 |
|---|---|---|
| 投影制 | 第一角（中国 GB）还是第三角（ISO/ASME 部分） | 第一角，标题栏放投影符号 |
| 图幅与比例 | A0~A4，比例 1:1 / 1:2 / 2:1 | 先估外形再定，A3 + 1:1 起步 |
| 图纸类型 | 零件图 / 装配图 / 施工图 | 按用户描述判断，不确定就问 |
| 基准 | 主要配合面、安装面、基准轴线 | 以最大安装面 + 中心轴线为基准 |

### 第 1 步：建环境（一条命令搞定）

```bash
# 前提：AutoCAD 已启动（脚本只连接不启动）
PY="$HOME/.workbuddy/binaries/python/envs/cad/Scripts/python.exe"
SK="$HOME/.workbuddy/skills/cad-engineering-drawing/scripts"
"$PY" "$SK/cadcmd.py" status          # 先确认连上、当前是哪张图
"$PY" "$SK/cadcmd.py" setup-gb --scale 2   # 1:2 出图就填 2
```

`setup-gb` 一次性完成：加载线型（HIDDEN/CENTER/PHANTOM）→ 建 10 个国标图层 → 建长仿宋文字样式（自动找 `gbeitc.shx`+`gbcbig.shx`，找不到退回 `simfang.ttf`）→ 建 `GB-3.5` 标注样式（箭头 2.5、字高 3.5、界线超出 2）→ 写系统变量。**幂等**，重复执行不会重置已有图元。

### 第 2 步：布图与画视图骨架

先决定视图怎么摆，再画线。第一角投影：**主视图左上、俯视图在其正下方、左视图在主视图右侧**。

用 MCP 工具直接画（推荐，返回值带 handle，便于后续改动）：

- 直线/多段线/圆/弧/文字：`mcp__autocad__draw_line`、`draw_polyline`、`draw_circle`、`draw_arc`、`draw_text`
- 线性/对齐/竖直标注：`mcp__autocad__add_linear_dimension`
- 查询与前置：`get_active_drawing_info`、`query_entities`、`zoom_extents`、`capture_screenshot`

MCP 没有的能力走 COM 脚本（**这是本技能的主要增量**）：

```bash
"$PY" "$SK/cadcmd.py" rect 0,0 300,200                          # 矩形（闭合多段线）
"$PY" "$SK/cadcmd.py" hatch --boundary "0,0;300,0;300,60;0,60" \
    --pattern ANSI31 --scale 3 --angle 45                       # 真 HATCH 剖面线
"$PY" "$SK/cadcmd.py" mirror 8F 0,0 0,1                         # 镜像
"$PY" "$SK/cadcmd.py" offset 8F 10                              # 偏移
"$PY" "$SK/cadcmd.py" array-rect 8F 2 3 50 40                   # 矩形阵列
"$PY" "$SK/cadcmd.py" array-polar 8F 6 360 0,0                  # 环形阵列
"$PY" "$SK/cadcmd.py" rotate 8F 0,0 90
"$PY" "$SK/cadcmd.py" scale 8F 0,0 2
"$PY" "$SK/cadcmd.py" table 0,0 5 7 8 30 --cell "0,0,序号"      # 明细栏
"$PY" "$SK/cadcmd.py" cmd "_.zoom _e" "_.regen"                 # 任意命令
"$PY" "$SK/cadcmd.py" lisp "(+ 1 2)"                            # AutoLISP 求值
```

绘图顺序（不要跳）：

1. **基准线**：中心线、基准面（细点画线层）
2. **外轮廓**：粗实线，只画可见外形
3. **内部结构**：孔、槽、台阶；不可见轮廓用细虚线
4. **剖切后的实体区域**：几何定型**之后**再打剖面线，否则会被后续图元压住
5. **标准件**：轴承、螺栓、键、销按简化画法
6. **圆角/倒角**：最后统一收拾

### 第 3 步：视图表达（决定图纸好不好读）

- **剖视图**：剖面线用 `ANSI31`，与主轮廓或对称线成 45°，同一零件在所有视图中方向、间隔一致；相邻零件的剖面线**方向相反或间隔不同**。
- **不剖**：轴、螺栓、键、销、球、手柄等实心件沿纵向（通过轴线）剖切时按不剖画；需要表达键槽/销孔时用局部剖。
- **半剖/局部剖**：对称件用半剖；局部剖的波浪线不要与轮廓线重合。
- **局部放大图**：圈出范围，放大后单独标比例（如 `2:1`），标注仍写真实值。
- **装配图视图选择**：主视图取能反映**工作原理与主要装配关系**的方向，多用剖视；其余视图用局部剖、拆卸画法、断面图补足。

详见 `references/gb-drawing-conventions.md`。

### 第 4 步：尺寸标注（最容易翻车的一步）

- 尺寸线终端用**实心闭合箭头**，同一张图只用一种终端形式。
- 尺寸数字字高 3.5 mm（A0/A1 可 5 mm），长仿宋；机械图整数尺寸不写小数。
- 尺寸界线超出尺寸线约 2 mm，起点偏移 0.6 mm 左右。
- **同一尺寸只标一次**；总体尺寸与分段尺寸不能形成闭环后再重复标注。
- 每个孔在**显示为圆的视图**上标直径（`Φ`），弧标半径（`R`）。
- 配合尺寸写公差带代号（`Φ40H7/f6`）或上下偏差；未注公差在图样右上角统一写。
- 装配图只标四类：规格性能尺寸、装配（配合）尺寸、安装尺寸、外形尺寸。

### 第 5 步：标题栏、明细栏、技术要求

- 标题栏（GB/T 10609.1）固定右下角，纸面 180×56，粗实线外框、细实线内格；填写图名、图号、材料、比例、日期、设计/审核。
- 明细栏（GB/T 10609.2）紧贴标题栏上方，**自下而上**编号，第 1 项贴着标题栏；列：序号 / 代号 / 名称 / 数量 / 材料 / 单重 / 备注。
- 装配图所有零件都要编序号，序号与明细栏一一对应；指引线从可见轮廓引出，末端画圆点（不宜画圆点时用箭头），只允许折一次。
- 技术要求放表格区左侧空白，按"1. 2. 3."逐条写，只写图上表达不了的：材料与热处理、未注圆角/倒角、未注公差、表面处理、装配与试验要求。

### 第 6 步：出图（布局 + 视口）

```bash
"$PY" "$SK/cadcmd.py" cmd "_.zoom _e"
```

1. 切到布局（`list_layouts` 看有哪些），页面设置选 A3/A2 图幅、`monochrome.ctb`、1:1 打印。
2. 在 `VIEWPORTS` 层建视口（`MVIEW`），视口框落在这层 → 该层设 `Plottable=False`，出图不带框。
3. 双击进入视口，设比例：1:2 输入 `1/2XP`，2:1 输入 `2XP`，然后**锁定视口**（`DisplayLocked`）。
4. 尺寸/文字如果在模型空间写，必须让 `LTSCALE = 比例分母`、`DIMSCALE = 比例分母`；更稳的做法是标注放图纸空间，或用注释性（Annotative）对象。
5. `PSLTSCALE=1` 保证线型在多视口下显示一致。
6. 导 PDF：`cadcmd.py pdf 图.pdf --layout 布局1`，或 `_.plot` / `PUBLISH` 批量。

### 第 7 步：成图自检（必做，别省）

```bash
# 导出 DXF 后本地渲染，不用截屏，不受窗口遮挡影响
"$PY" -c "import win32com.client;d=win32com.client.GetActiveObject('AutoCAD.Application').ActiveDocument;d.SaveAs('C:/temp/chk.dxf',25)"
"$HOME/.workbuddy/binaries/python/envs/default/Scripts/python.exe" \
  "$SK/render_dxf.py" C:/temp/chk.dxf 预览.png
# 局部放大：--bbox x0,y0,x1,y1   浅底：--white   高清：--dpi 200
```

渲染默认**黑底**（7 号白线在白底上看不见，会被误判成"没画出来"）。逐项对照 `references/qa-checklist.md`，其中必查：

- 视图数量与投影关系是否自洽（端面/中心距是否出现在对的视图里）
- 剖面线是否只落在被剖切的实体上（轴/螺栓/键/销不剖）
- 尺寸是否齐全、无重复、无手动改字
- 图层是否全部归位（`query_entities --layer 0` 应为空）
- `DIMLFAC=1`、`DIMSCALE` = 比例分母、`LTSCALE` 匹配
- 视口是否锁定、比例是否与标题栏一致

## 关键约束（实测踩过的坑）

- **AutoCAD 2027 的 `ActiveDocument.SendCommand` 不可用**，必须经 `Application.Documents.Item(name).SendCommand` 调；`Application.Eval` 需要 VBA 组件，未装 VBA 时会报"加载 VBA 时出现问题"，此时改用 `SendCommand` + 临时文件回传结果（`cadcmd.py lisp` 已自动降级）。
- **AutoCAD 忙碌时会拒绝所有调用**：命令行里有未完成的命令、或屏幕上有对话框，全部报 `被呼叫方拒绝接收呼叫 (-2147418111)`，此时连 `mcp__autocad__*` 都会返回空文档名。**先急救再干活**：
  ```bash
  "$PY" "$SK/cadcmd.py" recover     # 前置窗口 + 焦点进绘图区 + 连按 5 次 ESC
  "$PY" "$SK/cadcmd.py" status      # 复检
  ```
  `recover` 只对「命令行卡着」有效；如果是**对话框**（如 `-plot` 失败弹出的"自定义用户界面"），枚举 `#32770` 窗口找"取消"按钮点掉，别乱按键盘——乱按会触发快捷键，越救越乱。
- **千万不要用 `-plot` 命令序列自动出图**：提示项数量随版本/图纸配置变化，猜错就把 CAD 卡死在交互提示里，还会连带弹出乱七八糟的对话框。PDF 导出走手动 `PUBLISH` / `Ctrl+P` 最稳（`cadcmd.py pdf` 会先试一次并检查文件是否真的生成，失败就给人工步骤）。
- **先切标注样式，再写系统变量，最后 `CopyFrom`**。顺序反了，新建标注样式的默认值（DIMSCALE=1）会把刚设好的变量灌回去。
- **标注想显示整数**：`DIMDEC=0` 且 `DIMZIN=8`；有些版本仍按 DXF 存的值显示小数，此时把 `TextOverride` 设为 `<>`（表示"用测量值"）即可刷新。
- **DXF 被 AutoCAD 占用时不能覆盖**：换文件名（`_v2`/`_final`）或先关图。
- **`capture_screenshot` 只能截前台窗口**，被遮挡就看不到内容。验收优先用 DXF→PNG 渲染。
- **`Export` 出 PNG 经常报"类型不匹配"**，别在这上面耗时间，直接走 DXF 渲染。
- **剖面线必须用 `HATCH` 对象**，不要用几十条 `LINE` 拼；边界必须闭合无自交，打完记得删掉辅助边界。
- **中文在 DXF 里会变方块/乱码**：文字样式默认是 `txt`（单线体，无汉字字形）。建样式时指定 `simfang.ttf` / `gbeitc.shx`+`gbcbig.shx`；用 ezdxf 建文件时还要显式 `doc.encoding = "utf-8"` 并设 `$DWGCODEPAGE = ANSI_936`，否则中文被当 cp1252 解码。
- **明细栏总宽必须等于标题栏宽 180**：7 列宽加起来超了就会顶出图框右边界。
- **A3 是横放 420×297**，不要写成 297×420（那是竖放）。
- **`setvar` 改了 `DIMDEC` 但图上仍显示小数**：标注对象要刷新——把 `TextOverride` 设成 `<>` 或重新应用样式。
- **`ANSI31` 自带 45° 基准角**：`set_pattern_fill("ANSI31", angle=45)` 出来的是 90° 竖线。要 45° 剖面传 `angle=0`，要 135°（相邻件反向）传 `angle=90`。
- **`add_linear_dim(base=...)` 的 base 是"尺寸线通过点"**，不是可以随便填的原点。传 `(0,0)` 会让尺寸界线从测量点斜拉到原点，bbox 直接爆到图纸外。正确做法：base = (测量中点, 测量点 + 偏移)。
- **ezdxf 的 hatch 会盖住先画的轮廓线**：剖切区域画完记得在 hatch 之后重画一遍轮廓。
- **白底渲染不要改图层 rgb**（会让大量实体渲染失败、图面丢线）。要用 `Configuration(color_policy=ColorPolicy.MONOCHROME_LIGHT_BG)` 交给 ezdxf 处理。
- **`render_dxf.py --bbox` 的三个坑**：① `aspect=equal` 配 `adjustable="box"` 会翻转 y 轴（画面上下颠倒）；② figure 纵横比必须与裁剪窗口一致，否则 matplotlib 自行扩展范围、内容偏移；③ 修法：figsize 高 = 宽 ×(y1-y0)/(x1-x0)，再 `equal + box + 锁定 limits`。
- **布图前先按内框实算**：A0 竖放内框 806×1169、A0 横放 1154×821。减速器三视图（305×347 / 305×446 / 446×347）在横放幅面上**放不下**主视图+俯视图上下叠放（需 793+ 间隙 > 821），必须竖放或改比例。别凭感觉选幅面。

## 参考文件

- `references/gb-drawing-conventions.md` — 图幅/比例/线型线宽/字体/图层/剖视/标注/标题栏明细栏的完整国标速查。
- `references/cad-command-cheatsheet.md` — 绘图、修改、标注、图层、布局出图的命令与快捷键速查（含 COM 对应写法）。
- `references/qa-checklist.md` — 交付前逐项自检清单（按零件图/装配图/施工图分列）。
- `scripts/cadcmd.py` — AutoCAD COM 通道：国标环境初始化、剖面线、阵列、镜像、偏移、表格、PDF、LISP。
- `scripts/template_frame.py` — 生成 A0~A4 国标图框 + 标题栏 + 明细栏的 DXF（可当模板复用）。
- `scripts/render_dxf.py` — DXF → PNG 渲染校验（支持中文字体、局部裁剪、浅底）。
