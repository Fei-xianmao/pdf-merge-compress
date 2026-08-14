# PDF 合并与压缩参考文档

## 命令格式

```powershell
python scripts/pdf_processor.py INPUT [INPUT ...] [OPTIONS]
```

至少需要提供一个输入文件。指定 `--merge` 或单文件输出 `--output` 时合并多个输入；使用 `--output-dir` 或不指定单一输出文件时分别生成输出文件。

## 命令行选项

| 选项 | 可选值 | 说明 |
|---|---|---|
| `--merge` | 标志 | 按顺序合并输入文件 |
| `--compress` | 标志 | 将页面重新渲染为压缩图像 |
| `--normalize` | 标志 | 应用页面尺寸和宽度规则 |
| `--output`、`-o` | 路径 | 合并或单个输入时的输出 PDF 路径 |
| `--output-dir` | 路径 | 分别输出多个文件时的目录 |
| `--page-size` | `original`、`a4`、`mixed-a4-width`、`custom` | 页面尺寸策略 |
| `--custom-width` | mm | 自定义页面宽度 |
| `--custom-height` | mm | 自定义页面高度 |
| `--width-rule` | `none`、`visual`、`fixed` | 宽度统一规则 |
| `--target-width` | px | 目标视觉像素宽度，默认 1654 |
| `--fit` | `contain` | 按比例完整放入页面，不裁切 |
| `--preset` | `high`、`balanced`、`small` | 压缩预设 |
| `--dpi` | 整数 | 覆盖压缩 DPI |
| `--quality` | 1-100 | 覆盖 JPEG 质量 |
| `--max-bytes` | 整数 | 在达到指定字节上限前，以更低 DPI 和质量重试压缩 |
| `--color` | `color`、`gray`、`bw` | 颜色转换方式 |
| `--keep-metadata` | 标志 | 保留源文件元数据 |
| `--pages` | 页码范围 | 仅处理指定页面，例如 `1-2,5,7-9`；未选中页面原样保留 |
| `--recursive` | 标志 | 文件夹输入时递归查找子文件夹 |
| `--pattern` | glob | 文件夹匹配规则，默认 `*.pdf` |
| `--include` | glob，可重复 | 仅保留匹配的文件 |
| `--exclude` | glob，可重复 | 排除匹配的文件 |
| `--sort` | `natural`、`name`、`mtime`、`ctime` | 文件夹输入的排序方式，默认自然排序 |
| `--reverse` | 标志 | 反向排序 |
| `--order-file` | 路径 | 按清单文件中的相对路径或文件名顺序合并 |
| `--name-suffix` | 文本 | 分别输出时追加的文件名后缀，默认 `_processed` |
| `--collision` | `error`、`skip`、`overwrite` | 输出文件已存在时的处理方式 |
| `--overwrite` | 标志 | 等价于 `--collision overwrite` |
| `--report` | 路径 | 保存 JSON 处理和验证报告 |
| `--no-verify` | 标志 | 跳过输出验证，不建议使用 |

## 页面尺寸策略

- `original`：保留每个源页面的实际尺寸和方向。
- `a4`：根据源页面方向使用 A4 纵向或 A4 横向。
- `mixed-a4-width`：纵向页面使用 A4；横向页面长边设为 210 mm，高度按原比例计算。当第一个横向页面不应强制设为 A4 时使用此选项。
- `custom`：所有页面使用指定的宽度和高度，方向由指定尺寸决定。

## 宽度规则

`visual` 根据阅读方向解释页面宽度。横向页面使用长边，纵向页面使用短边。内容会在保持比例的前提下缩放到目标像素宽度。`fixed` 不区分页面方向，所有页面使用相同的目标图像宽度。如果启用了物理页面尺寸策略，图像会按比例完整放入页面并居中，四周可能产生白边。

技能使用页面边界，而不是非白色内容边界。这样可以避免扫描边距或空白区域改变用户要求的页面宽度。

## 使用示例

### 仅合并

```powershell
python scripts/pdf_processor.py a.pdf b.pdf --merge -o merged.pdf
```

文件夹输入时，`--merge` 必须配合 `--output`；如果使用 `--output-dir`，则分别生成文件：

```powershell
python scripts/pdf_processor.py "D:\资料" --recursive --merge --output "D:\输出\merged.pdf"
python scripts/pdf_processor.py "D:\资料" --recursive --compress --output-dir "D:\输出"
```

### 压缩单个 PDF

```powershell
python scripts/pdf_processor.py input.pdf --compress --preset balanced -o compressed.pdf
```

### 合并并压缩

```powershell
python scripts/pdf_processor.py a.pdf b.pdf --merge --compress --preset small -o result.pdf
```

### 保留混合方向并统一视觉宽度

```powershell
python scripts/pdf_processor.py a.pdf b.pdf --merge --normalize --page-size mixed-a4-width --width-rule visual --target-width 1654 -o result.pdf
```

### 不压缩，仅统一为 A4

```powershell
python scripts/pdf_processor.py input.pdf --normalize --page-size a4 --fit contain -o a4.pdf
```

## 安全性和验证

脚本会拒绝不存在的文件、无效的页面尺寸参数、不支持的颜色模式和无效的质量值。脚本不会裁切页面内容。写入完成后会重新打开 PDF，并报告页数、毫米单位的页面尺寸、内嵌图像像素尺寸以及输出字节数。

图像重新渲染属于有损处理。只有在接受栅格化输出时才使用 `--compress`。对于必须保留可搜索文字的文本型 PDF，应使用仅合并模式，或使用本技能之外的原生 PDF 优化工具。
