---
name: pdf-merge-compress
description: "用于合并、压缩、调整和统一 PDF 文件页面。只要用户提出合并多个 PDF、压缩 PDF、合并并压缩、统一横向页与纵向页宽度、转换为 A4 或自定义页面、保留页面方向，或要求内容不裁切不变形，就使用此技能。适用于合并PDF、压缩PDF、PDF合并压缩、统一横纵向页面宽度、调整PDF页面大小、A4 PDF、PDF不裁切等中文请求。"
compatibility: "适用于 Windows 的 Python 3.10+ 技能，需要安装 PyMuPDF（fitz）。"
---

# PDF 合并与压缩

使用技能内置的 `scripts/pdf_processor.py` 执行确定性的 PDF 操作。适用本技能时，不要另行编写临时 PDF 脚本。

## 选择处理模式

只询问用户尚未提供的选项。用户已经提供的路径、页码范围、页面尺寸或质量要求必须保留。

| 模式 | 命令行选项 | 用途 |
|---|---|---|
| 仅合并 | `--merge` | 按输入顺序合并 PDF |
| 仅压缩 | `--compress` | 分别压缩一个或多个 PDF |
| 合并并压缩 | `--merge --compress` | 合并输入文件并压缩结果 |
| 统一页面布局 | `--normalize` | 保留方向并应用页面尺寸规则 |
| 全部处理 | `--merge --normalize --compress` | 一次完成合并、调整页面和压缩 |

## 默认规则

- 按用户列出的顺序合并输入文件。
- 保留页面原有的纵向或横向方向。
- 除非用户要求 A4 或自定义尺寸，否则使用 `--page-size original`。
- 使用 `--fit contain`，确保内容完整可见、按比例缩放且不裁切。
- 对混合方向页面，如果用户要求横向页长边与纵向页短边视觉宽度一致，使用 `--width-rule visual`。
- 用户未指定压缩质量时，使用 200 DPI、JPEG 质量 80 的平衡压缩。
- 不得为了强行统一布局而默默裁切、拉伸或旋转内容。

## 操作流程

1. 识别输入文件路径和处理模式。
2. 如有缺失，再询问输出路径、页面尺寸、宽度规则、压缩预设以及是否指定页码范围。
3. 从技能目录运行脚本：

```powershell
python scripts/pdf_processor.py INPUTS... --merge --normalize --compress --output OUTPUT.pdf
```

4. 报告输出路径、页数、页面尺寸、图像尺寸和文件大小。
5. 验证所有内容均位于页面边界内，并确认页面方向和宽度规则符合要求。

仅处理指定页时使用 `--pages`，页码从 1 开始，例如 `--pages 1-2,5`。未选中的页面会原样保留，适合只调整少数横向页面并避免降低其他页面质量。

输入可以是单个 PDF、多个 PDF 或文件夹。文件夹默认只查找当前层级，使用 `--recursive` 递归查找；默认按自然文件名排序。可使用 `--pattern`、`--include`、`--exclude`、`--sort`、`--reverse` 和 `--order-file` 控制发现和合并顺序。

输出规则：

- `--output result.pdf`：所有输入合并为一个输出文件。
- `--output-dir out`：每个输入分别输出到指定文件夹。
- `--name-suffix _处理后`：控制分别输出时的文件名后缀。
- `--collision error|skip|overwrite`：控制输出文件已存在时的行为，默认报错。
- `--report report.json`：保存详细 JSON 处理报告；默认会验证输出页面边界和页数。

如果用户给出明确的文件大小上限，必须将 `--max-bytes` 与 `--compress` 一起使用。脚本会逐步降低 DPI 和 JPEG 质量并重试，直到满足上限；如果仍无法满足，则报告错误。

## 重要页面布局规则

`--width-rule visual` 的含义是：

- 横向页的宽度按长边计算；
- 纵向页的宽度按短边计算；
- 两种方向均缩放到相同的目标宽度；
- 页面高度根据内容比例计算，或使用所选页面尺寸规则；
- 内容按比例完整放入目标页面，必要时保留白边。

如果第一个横向页面需要与纵向 A4 页面宽度一致，但自身不强制设为 A4，请使用：

```powershell
--page-size mixed-a4-width --fit contain --width-rule visual
```

该规则会将横向页长边设为 210 mm，并根据原始比例计算高度；纵向页保持 `210 × 297 mm`。

## 压缩预设

| 预设 | DPI | JPEG 质量 | 适用场景 |
|---|---:|---:|---|
| `high` | 300 | 90 | 存档或打印 |
| `balanced` | 200 | 80 | 常规扫描文件 |
| `small` | 150 | 60 | 上传限制或预览 |

只有在用户明确接受灰度或黑白转换时，才使用 `--color gray` 或 `--color bw`。

## 依赖安装

```powershell
pip install -r scripts/requirements.txt
```

完整的命令行选项、尺寸规则、示例和验证行为请阅读 `REFERENCE.md`。
