# Rule-Driven PDF Processing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extend `pdf-merge-compress` with robust file/folder discovery, ordering, filtering, single-file or per-file output, adaptive compression, and verification reports while preserving existing commands.

**Architecture:** Keep one CLI entry point, but split responsibilities into discovery, output planning, processing, and verification helpers inside `pdf_processor.py` to minimize compatibility risk. Directory inputs become concrete ordered PDF paths before processing; `--output` creates one merged job and `--output-dir` creates independent jobs. Each job receives a copied settings namespace so adaptive compression does not leak between outputs.

**Tech Stack:** Python 3.10+, argparse, pathlib, fnmatch, JSON, PyMuPDF (`fitz`), existing PowerShell/Python validation scripts.

---

### Task 1: Add deterministic input discovery and ordering

**Files:**
- Modify: `D:/agents/skills/pdf-merge-compress/scripts/pdf_processor.py:5-85`
- Test: `D:/agents/skills/pdf-merge-compress/tests/test_pdf_processor.py`

- [ ] **Step 1: Add failing unit tests for discovery behavior**

Create temporary files and assert that directory inputs support non-recursive/recursive discovery, natural ordering, include/exclude patterns, and output exclusion.

```python
def test_directory_discovery_uses_natural_order_and_excludes_output(tmp_path):
    for name in ["item10.pdf", "item2.pdf", "item1.pdf", "item2_processed.pdf"]:
        (tmp_path / name).write_bytes(b"pdf")
    files = discover_inputs([tmp_path], recursive=False, pattern="*.pdf", includes=[], excludes=[], excluded_paths={tmp_path / "item1.pdf"})
    assert [path.name for path in files] == ["item2.pdf", "item10.pdf"]

def test_recursive_discovery_and_order_file(tmp_path):
    nested = tmp_path / "nested"
    nested.mkdir()
    for path in [tmp_path / "b.pdf", nested / "a.pdf"]:
        path.write_bytes(b"pdf")
    order = tmp_path / "order.txt"
    order.write_text("nested/a.pdf\nb.pdf\n", encoding="utf-8")
    files = discover_inputs([tmp_path], recursive=True, pattern="*.pdf", includes=[], excludes=[], excluded_paths=set(), order_file=order)
    assert [path.name for path in files] == ["a.pdf", "b.pdf"]
```

- [ ] **Step 2: Run the focused tests and verify they fail**

Run:

```powershell
python -m pytest D:/agents/skills/pdf-merge-compress/tests/test_pdf_processor.py -q
```

Expected: FAIL because discovery helpers and the test module do not exist yet.

- [ ] **Step 3: Implement discovery helpers and CLI options**

Add `natural_key`, `discover_inputs`, `parse_order_file`, and sorting/filtering helpers. Add `--recursive`, `--pattern`, repeatable `--include`, repeatable `--exclude`, `--sort` with `natural|name|mtime|ctime`, `--reverse`, and `--order-file`. Resolve paths before comparing exclusions and reject empty selections.

- [ ] **Step 4: Run focused tests and compile the script**

Run:

```powershell
python -m pytest D:/agents/skills/pdf-merge-compress/tests/test_pdf_processor.py -q
python -m py_compile D:/agents/skills/pdf-merge-compress/scripts/pdf_processor.py
```

Expected: PASS and no compilation errors.

### Task 2: Add output planning and collision policies

**Files:**
- Modify: `D:/agents/skills/pdf-merge-compress/scripts/pdf_processor.py:25-85,159-165,167-190`
- Test: `D:/agents/skills/pdf-merge-compress/tests/test_pdf_processor.py`

- [ ] **Step 1: Add failing tests for output planning**

```python
def test_output_file_creates_one_merge_job(tmp_path):
    inputs = [tmp_path / "a.pdf", tmp_path / "b.pdf"]
    jobs = plan_outputs(inputs, tmp_path / "merged.pdf", None, "_processed", "error", merge=True)
    assert jobs == [(inputs, tmp_path / "merged.pdf")]

def test_output_dir_creates_independent_jobs(tmp_path):
    inputs = [tmp_path / "a.pdf", tmp_path / "b.pdf"]
    jobs = plan_outputs(inputs, None, tmp_path / "out", "_processed", "error", merge=False)
    assert [output.name for _, output in jobs] == ["a_processed.pdf", "b_processed.pdf"]
```

- [ ] **Step 2: Implement output options and validation**

Add `--name-suffix`, `--collision` (`error|skip|overwrite`), and `--overwrite` as an alias for `--collision overwrite`. Reject simultaneous `--output` and `--output-dir`; infer one merged job for `--output` with multiple inputs and independent jobs for `--output-dir`. Preserve explicit `--merge` compatibility. Make `plan_outputs` create output directories and apply collision policy before processing.

- [ ] **Step 3: Run output tests and legacy command validation**

Run:

```powershell
python -m pytest D:/agents/skills/pdf-merge-compress/tests/test_pdf_processor.py -q
python D:/agents/skills/pdf-merge-compress/scripts/pdf_processor.py --help
```

Expected: PASS; help lists the new output and discovery options.

### Task 3: Make adaptive compression independent and width-rule aware

**Files:**
- Modify: `D:/agents/skills/pdf-merge-compress/scripts/pdf_processor.py:99-119,167-190`
- Test: `D:/agents/skills/pdf-merge-compress/tests/test_pdf_processor.py`

- [ ] **Step 1: Add failing tests for retry parameter selection**

```python
def test_retry_reduces_target_width_for_visual_mode():
    args = argparse.Namespace(width_rule="visual", target_width=1654, dpi=200, quality=80)
    retry_settings(args)
    assert args.target_width < 1654
    assert args.dpi == 200

def test_retry_reduces_dpi_for_dpi_mode():
    args = argparse.Namespace(width_rule="none", target_width=1654, dpi=200, quality=80)
    retry_settings(args)
    assert args.dpi < 200
    assert args.target_width == 1654
```

- [ ] **Step 2: Implement `retry_settings` and per-job copies**

Use `copy.copy(args)` for each output job. Initialize omitted DPI/quality from the preset. In `retry_settings`, reduce `target_width` for `visual`/`fixed` modes and DPI otherwise, then lower quality to a floor of 35. Record the actual settings and attempts in the result. Do not mutate settings used by later jobs.

- [ ] **Step 3: Run compression tests**

Run:

```powershell
python -m pytest D:/agents/skills/pdf-merge-compress/tests/test_pdf_processor.py -q
```

Expected: PASS for both retry modes.

### Task 4: Add output verification and JSON reports

**Files:**
- Modify: `D:/agents/skills/pdf-merge-compress/scripts/pdf_processor.py`
- Test: `D:/agents/skills/pdf-merge-compress/tests/test_pdf_processor.py`

- [ ] **Step 1: Add failing verification tests**

```python
def test_verify_output_detects_page_and_image_bounds(tmp_path):
    output = make_sample_pdf(tmp_path / "out.pdf", pages=2)
    report = verify_output(output, expected_pages=2, max_bytes=None, width_rule="none", target_width=1654)
    assert report["page_count_match"] is True
    assert report["content_inside_bounds"] is True
```

- [ ] **Step 2: Implement verification and report output**

Add `verify_output` to reopen the generated PDF, inspect every page rectangle and image rectangle, count orientations, collect page/image dimensions, check max bytes, and check visual-width consistency when requested. Add `--report PATH` to write the complete JSON result and keep printing JSON to stdout. Add `--no-verify` only if needed for compatibility, defaulting to verification enabled.

- [ ] **Step 3: Run verification tests**

Run:

```powershell
python -m pytest D:/agents/skills/pdf-merge-compress/tests/test_pdf_processor.py -q
```

Expected: PASS with bounds and page-count fields present.

### Task 5: Integrate the new pipeline and update documentation

**Files:**
- Modify: `D:/agents/skills/pdf-merge-compress/scripts/pdf_processor.py`
- Modify: `D:/agents/skills/pdf-merge-compress/SKILL.md`
- Modify: `D:/agents/skills/pdf-merge-compress/REFERENCE.md`
- Modify: `D:/agents/skills/pdf-merge-compress/README.md`
- Test: `D:/agents/skills/pdf-merge-compress/tests/test_pdf_processor.py`

- [ ] **Step 1: Replace `main` input/output flow with discovery → plan → process → verify**

Keep existing one-file and explicit multi-file commands valid. For each planned job, call `process`, retry with a job-local copy of settings, verify unless disabled, apply collision policy, and aggregate results. Return exit code 2 for errors and print one JSON list as before.

- [ ] **Step 2: Add integration tests with real PDFs**

Generate small PyMuPDF PDFs in a temporary directory and test:

```powershell
python pdf_processor.py input-dir --recursive --sort natural --merge --output merged.pdf
python pdf_processor.py input-dir --recursive --compress --output-dir output-dir
python pdf_processor.py a.pdf b.pdf --merge --compress --max-bytes 8000000 --report report.json --output merged.pdf
```

Assert output count, page count, sorted order, output directory names, report existence, and size-limit status.

- [ ] **Step 3: Document all new options and semantics**

Update quick starts, directory examples, sorting/filtering rules, output file versus output directory behavior, collision policy, verification report fields, and the fact that compression rasterizes pages.

- [ ] **Step 4: Run complete verification**

Run:

```powershell
python -m pytest D:/agents/skills/pdf-merge-compress/tests -q
python -m py_compile D:/agents/skills/pdf-merge-compress/scripts/pdf_processor.py
python D:/agents/skills/anthropics-skills/skills/skill-creator/scripts/quick_validate.py D:/agents/skills/pdf-merge-compress
```

Expected: all tests pass, compilation succeeds, and validation prints `Skill is valid!`.
