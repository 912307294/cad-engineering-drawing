# CAD Engineering Drawing · 工程图绘制 Skill

> 在 AutoCAD 里画工程图（零件图 / 装配图 / 建筑施工图）的完整作业方法：环境设定、国标图层线型、几何绘制、视图与剖视、标注、出图、成图自检。

这个技能解决的是"AI 会写代码但不会画图"的问题 —— 把 CAD 的操作序列、COM 自动化、国标约束拆成可执行的步骤，而不是让模型凭想象描述一张图。

## 覆盖范围

| 环节 | 内容 |
|---|---|
| 环境与单位 | 图形单位、精度、栅格、捕捉、注释比例 |
| 图层线型 | GB 图层划分（粗实线/细实线/虚线/点划线/双点划线/剖面线）、线宽、线型比例 |
| 几何绘制与修改 | 常用命令序列、对象捕捉、参数化约束 |
| 视图与剖视 | 三视图布局、全剖/半剖/局部剖、断面图、局部放大 |
| 尺寸与公差 | 线性/直径/半径/角度标注、公差配合、形位公差、表面粗糙度 |
| 明细栏与标题栏 | 装配图明细表自动编号、标题栏填写 |
| 出图 | 布局视口、比例设置、打印样式（CTB）、PDF 导出 |
| 成图自检 | 按下发清单逐项检查，避免漏标与重叠 |

## 安装

```
~/.workbuddy/skills/cad-engineering-drawing/
```

## 目录

```
SKILL.md                              技能定义与作业流程
scripts/cadcmd.py                     AutoCAD COM 通道：连接已运行的 AutoCAD，批量执行绘图命令
scripts/render_dxf.py                 DXF → PNG 本地渲染校验（免开 AutoCAD，不受窗口遮挡影响）
scripts/template_frame.py             生成国标图框 + 标题栏 + 明细栏的 DXF 模板（A0–A4，1:1 纸面尺寸）
references/gb-drawing-conventions.md  GB 制图规范速查
references/cad-command-cheatsheet.md  常用命令与 COM 接口备忘
references/qa-checklist.md            成图自检清单
```

## 前置条件

- `cadcmd.py` 需要 **AutoCAD 已运行**（脚本只连接现有实例，不负责启动）
- `render_dxf.py` 需要 `ezdxf` + `matplotlib`，用于本地校验，无需 AutoCAD
- Windows 环境（COM 接口限制）

## 配套

- `gb-mech-drawings` —— 专攻 GB 机械图与程序化出图
- `gb-reducer-cad` —— 完整的减速器装配图生成示例

## License

MIT
