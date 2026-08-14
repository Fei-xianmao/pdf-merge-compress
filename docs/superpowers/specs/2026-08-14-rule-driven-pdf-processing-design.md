# Rule-Driven PDF Processing Design

## Goal

Extend `pdf-merge-compress` from file-oriented PDF processing to a robust rule-driven tool that accepts individual files, multiple files, or folders; discovers and orders inputs predictably; supports either one merged output file or separate outputs in a folder; and verifies generated PDFs.

## Scope

### Input discovery

- Accept PDF files and directories as positional inputs.
- Support recursive directory discovery with `--recursive`.
- Filter discovered files with `--pattern`, repeated `--include`, and repeated `--exclude`.
- Exclude the requested output and generated processing suffixes by default.
- Sort discovered files by natural filename order, regular name order, modification time, or creation time, with optional reverse order.
- Support an explicit `--order-file` whose non-empty, non-comment lines identify files in merge order.
- Preserve explicit positional file order unless a directory/order rule is explicitly used.

### Output selection

- `--output FILE` produces one output PDF. Multiple inputs are merged into that file.
- `--output-dir DIR` produces one processed PDF per input.
- Reject simultaneous `--output` and `--output-dir`.
- Add configurable output suffix and collision behavior (`error`, `skip`, `overwrite`).
- Preserve the existing `--merge` command and validate contradictory output choices rather than silently changing intent.

### Processing

- Preserve current merge, compression, normalization, page-size, width-rule, color, page-range, and size-limit options.
- When a size limit is active, lower DPI for DPI-driven rendering and target width for fixed/visual rendering; lower JPEG quality within a safe floor.
- Keep retry state independent for each separately generated output.
- Keep `contain` behavior and never crop, stretch, or rotate content implicitly.

### Verification and reporting

- Verify output can be reopened.
- Verify output page count, page boundaries, image placement, orientation, requested size limit, and requested visual width policy.
- Report input files, page counts, output dimensions, image dimensions, compression settings, retries, and validation results.
- Print JSON results and optionally save them with `--report`.
- Fail strictly by default for invalid inputs, output collisions, or unmet size limits; provide `--collision skip` for batch workflows.

## Data Flow

```text
positional files/directories
        |
        v
input discovery -> filtering -> ordering -> output plan
        |
        v
per-output processing configuration
        |
        v
PDF merge / page render / image encode
        |
        v
output verification -> JSON report
```

The implementation will separate discovery, output planning, processing, and verification so each stage can be tested without invoking the others.

## CLI Semantics

Examples:

```powershell
python scripts/pdf_processor.py "D:\资料" --recursive --sort natural --merge --output "D:\输出\merged.pdf"
python scripts/pdf_processor.py "D:\资料" --recursive --exclude "*_processed.pdf" --compress --output-dir "D:\输出"
python scripts/pdf_processor.py a.pdf b.pdf --merge --compress --max-bytes 8000000 --report report.json --output merged.pdf
```

Defaults:

- Directory discovery is non-recursive unless `--recursive` is supplied.
- Directory PDF files use natural filename ordering by default.
- Explicit files retain listed order unless `--sort` or `--order-file` is supplied.
- Output files are never overwritten unless `--collision overwrite` or `--overwrite` is supplied.
- Verification is enabled by default.

## Error Handling

- Missing or non-PDF inputs produce actionable errors.
- Empty directory selections produce an error rather than an empty PDF.
- Invalid order-file entries produce an error in strict mode.
- Existing outputs use the selected collision policy.
- A failed size-limit retry raises an error and marks the result as unmet; it must not be reported as successful.
- Batch separate-output processing does not reuse adaptive DPI/quality state from another input.

## Compatibility

Existing invocations remain valid:

```powershell
python scripts/pdf_processor.py a.pdf b.pdf --merge -o merged.pdf
python scripts/pdf_processor.py input.pdf --compress -o compressed.pdf
```

No manifest format is introduced in this iteration. Per-file page ranges and per-file settings remain future extensions.

## Testing

- Unit-test natural sorting, directory discovery, filtering, order-file parsing, output collision checks, page-range parsing, and retry parameter selection.
- Test one-file, multi-file, directory, recursive directory, merged output, separate output directory, and collision modes.
- Test compression with `--max-bytes` in both DPI-driven and visual-width-driven modes.
- Verify generated PDFs with PyMuPDF and assert page counts, page rectangles, image bounds, output sizes, and JSON report fields.
- Run existing skill validation and Python compilation checks.
