# Pen Notes

用 Python 将结构化内容渲染为带有笔画变化的可打印 PDF。全部在本地处理，无需账号、网络服务或 API 密钥。

![演示页面](docs/demo.png)

## 功能

- 基于单线轨迹绘制文字，支持笔压、字形、字距和基线变化。
- 支持标题、段落、公式、表格、按原始测点绘制的数据曲线和折线示意图。
- 生成 A4 PDF，可叠加用户自行提供的 PDF 模板。
- 可生成包含 50 mm 校准线的试印页。
- 用随机种子复现排版效果，独立设置字号、墨色与笔画粗细。

这是矢量笔迹风格渲染工具。随机扰动用于视觉表现，测点数值不会因此改变；不承诺与真实书写无法区分。当前通过 JSON 和命令行使用，不包含图形界面或写字机硬件控制。

## 安装与运行

需要 Python 3.10 或以上。在项目目录中运行：

```sh
python -m venv .venv
```

Windows PowerShell：

```powershell
.venv\Scripts\Activate.ps1
```

macOS / Linux：

```sh
. .venv/bin/activate
```

安装并生成演示：

```sh
python -m pip install -e .
pen-notes --input examples/demo.json --output output/demo.pdf --proof output/proof.pdf
```

也可使用 `python -m pen_notes`。示例中所有数据都是虚构的绘图演示，不来自任何人的测量记录。内置字形是本项目自行定义的简单拉丁字母、数字和符号笔画，不含外部商业字库。

## 中文字形与自定义模板

内置演示字体只覆盖常用拉丁字母、数字和少量符号。使用中文时，用户需提供具有相应使用权限且覆盖目标字符的 `.gfont` 或本项目 JSON 格式的笔画字形：

```sh
pen-notes --input private/document.json --output output/document.pdf --font fonts/custom.gfont
```

需要可搜索、可复制的中文文字层时，可额外提供支持对应字符的 TrueType 字体。缺少该字体时，有笔画字形的中文仍可绘制，但不生成对应的隐藏文字层：

```sh
pen-notes --input private/document.json --output output/document.pdf --font fonts/custom.gfont --text-font fonts/search.ttf
```

叠加 A4 PDF 模板（只重复使用所选的一页，页码从 1 起）：

```sh
pen-notes --input examples/demo.json --output output/template-demo.pdf --template templates/page.pdf --template-page 1
```

模板叠加不会自动识别空白区或表单字段；用输入文件的页边距为模板留出空间。模板原有文字、图像、注释及元数据可能包含信息，请自行检查，避免公开私人模板。

字体、模板、真实输入文件和生成结果目录默认被 `.gitignore` 排除。字体文件可以包含作者信息；使用权限由提供者自行确认。MIT 许可证只涵盖本仓库代码及原创演示资源。

## 配置与数据格式

查看 [输入格式说明](docs/format.md)。核心设置示例：

```json
{
  "title": "Pen Notes Demo",
  "settings": {"font_size": 13, "ink_black": 0.95, "stroke_width": 1.3, "variation": 1.0, "seed": 42},
  "blocks": [{"type": "paragraph", "text": "A local vector document."}]
}
```

不支持的字符、无效数值和超出页面的块会明确报错；不自动编造缺失字形或数据。长段落可换页，表格和图形整体移动到下一页，超大表格需由用户分段。

## 隐私与发布

发布包不包含个人实验资料、成品报告、聊天附件、系统字体、学校模板或 Git 历史。参见 [隐私说明](PRIVACY.md) 和 [发布检查](docs/release.md)。

```sh
python scripts/check_public_tree.py .
```

扫描是辅助检查，不能识别所有隐私或图像中的文字。发布前还应人工检查要提交的每个文件，以及 Git 提交作者与邮箱。

## 验证

```sh
python -m unittest discover -s tests
```

## 许可证

[MIT](LICENSE)。演示字形是项目内的简单几何笔画，并非从其他字库提取。项目不附带第三方字体与教程资料。
