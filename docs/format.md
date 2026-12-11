# 输入格式

输入使用 UTF-8 JSON，顶层为对象：`title`、`settings`、`blocks`。

所有尺寸以 PDF 点为单位，72 点等于 1 英寸。默认基础边距为 54 点，正文上方另为页眉留出 38 点，下方留出 12 点。

## 设置

`font_size` 默认 13；`stroke_width` 默认 1.3，为笔画宽度的倍率；`ink_black` 默认 0.95，范围 0 到 1；`variation` 默认 1.0，范围 0 到 2；`seed` 为整数。`margin` 可以覆盖默认四边页边距。

## 文本块

```json
{"type": "heading", "text": "A heading"}
{"type": "paragraph", "text": "A paragraph that wraps automatically."}
{"type": "equation", "text": "y = 2x + 1"}
{"type": "page_break"}
```

公式目前是线性文本加手绘数学符号，不是 LaTeX 排版引擎。内置笔画数学符号支持部分希腊字母、平方根和求和符号。

## 表格

```json
{"type": "table", "headers": ["x", "y"], "rows": [[0, 1], [1, 3]], "widths": [1, 2]}
```

`widths` 是各列的相对宽度，长度需与列数一致。内容过宽或整表高于一页时会报错，不静默截断。

## 数据曲线

```json
{"type": "plot", "title": "Synthetic data", "x_label": "x", "y_label": "y", "series": [{"points": [[-1, -2], [0, 0], [1, 2]]}]}
```

可传多个 `series`，共用一个线性坐标系。可显式设置 `x_range`、`y_range`，每项为两个递增数值；未设置时从全部点自动计算。数据必须是有限数，测点超出显式范围时会报错。曲线按输入顺序连接，不作拟合或人为平滑。每个测点按真实坐标映射，笔画变化仅作用于连接线形态。

## 折线示意图

```json
{"type": "sketch", "height": 140, "title": "A sketch", "paths": [[[0.1, 0.2], [0.9, 0.2], [0.9, 0.8]]], "labels": [{"text": "A", "x": 0.1, "y": 0.4}]}
```

坐标为 0 到 1 的相对坐标，原点在绘图区左上角。示意图不自动判断电路正确性。文字仍需字体覆盖。

## 自定义 JSON 字形

```json
{"glyphs": {"A": [[[10, 90], [50, 10], [90, 90]], [[30, 55], [70, 55]]]}}
```

每个字符对应多条笔画，每条笔画包含至少一个 `[x, y]` 点。采用左上为原点、0 到 100 的坐标。内置 `src/pen_notes/demo_strokes.json` 是完整示例。

`.gfont` 支持按 Unicode 十进制编号保存轨迹的 ZIP 格式，具体校验与字段读取见 `font.py`；不同软件同名扩展的格式不保证兼容。
