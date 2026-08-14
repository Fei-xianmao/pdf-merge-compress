# pdf-merge-compress：PDF 合并与压缩

用于合并、压缩、调整页面尺寸以及统一 PDF 页面布局的技能。

## 安装

```powershell
pip install -r scripts/requirements.txt
```

## 快速示例

```powershell
python scripts/pdf_processor.py one.pdf two.pdf --merge --normalize --compress --page-size mixed-a4-width --width-rule visual --output result.pdf
```

合并文件夹内的 PDF（默认按自然文件名排序）：

```powershell
python scripts/pdf_processor.py "D:\资料" --recursive --merge --output "D:\输出\merged.pdf"
```

分别处理文件夹内的 PDF：

```powershell
python scripts/pdf_processor.py "D:\资料" --recursive --compress --output-dir "D:\输出"
```

脚本支持单独合并、单独压缩、合并并压缩，以及合并时统一横向页和纵向页的视觉宽度。页面内容默认保持比例完整放入页面，不裁切、不拉伸。

## 支持的功能

- 仅合并多个 PDF。
- 仅压缩一个或多个 PDF。
- 合并并压缩 PDF。
- 将页面统一为原始尺寸、A4 或自定义尺寸。
- 保留页面横向或纵向方向。
- 统一横向页长边与纵向页短边的视觉宽度。
- 通过 `--max-bytes` 自动控制输出文件大小上限。
- 支持文件夹、递归搜索、文件名筛选和排除规则。
- 支持自然排序、修改时间排序、创建时间排序和自定义顺序清单。
- 支持输出单个合并文件或输出文件夹中的多个独立文件。
- 支持输出冲突策略和 JSON 验证报告。

## 文件发现与输出

```powershell
--pattern "*.pdf" --include "研发*.pdf" --exclude "*_processed.pdf"
--sort natural|name|mtime|ctime --reverse
--order-file order.txt
--collision error|skip|overwrite
--name-suffix "_处理后" --report report.json
```

`--output result.pdf` 表示所有输入合并为一个文件；`--output-dir out` 表示每个输入分别输出到目录。两者不能同时使用。默认不覆盖已有文件，使用 `--overwrite` 或 `--collision overwrite` 才允许覆盖。

## 重要说明

压缩模式会将页面重新渲染为图像，适合扫描件和图片型 PDF。对于需要保留可搜索文字、矢量内容或表单交互的 PDF，请只使用合并模式。

完整参数和页面尺寸规则请阅读 `SKILL.md` 与 `REFERENCE.md`。
