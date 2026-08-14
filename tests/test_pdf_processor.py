import argparse
from pathlib import Path

import fitz
import pytest

from scripts.pdf_processor import discover_inputs, plan_outputs, retry_settings, verify_output


def make_pdf(path: Path, pages: int = 1) -> Path:
    document = fitz.open()
    for index in range(pages):
        page = document.new_page()
        page.insert_text((72, 72), f"page {index + 1}")
    document.save(path)
    document.close()
    return path


def test_directory_discovery_uses_natural_order_and_excludes_generated_files(tmp_path):
    for name in ["item10.pdf", "item2.pdf", "item1.pdf", "item2_processed.pdf"]:
        make_pdf(tmp_path / name)
    files = discover_inputs([tmp_path], False, "*.pdf", [], [], set())
    assert [path.name for path in files] == ["item1.pdf", "item2.pdf", "item10.pdf"]


def test_recursive_discovery_and_order_file(tmp_path):
    nested = tmp_path / "nested"
    nested.mkdir()
    make_pdf(tmp_path / "b.pdf")
    make_pdf(nested / "a.pdf")
    order = tmp_path / "order.txt"
    order.write_text("nested/a.pdf\nb.pdf\n", encoding="utf-8")
    files = discover_inputs([tmp_path], True, "*.pdf", [], [], set(), order_file=order)
    assert [path.name for path in files] == ["a.pdf", "b.pdf"]


def test_output_file_and_output_dir_plans(tmp_path):
    inputs = [tmp_path / "a.pdf", tmp_path / "b.pdf"]
    for path in inputs:
        make_pdf(path)
    assert plan_outputs(inputs, tmp_path / "merged.pdf", None, "_processed", "error", True)[0][1].name == "merged.pdf"
    jobs = plan_outputs(inputs, None, tmp_path / "out", "_processed", "error", False)
    assert [output.name for _, output in jobs] == ["a_processed.pdf", "b_processed.pdf"]


def test_collision_policy(tmp_path):
    source = make_pdf(tmp_path / "a.pdf")
    target = tmp_path / "out.pdf"
    target.write_bytes(b"existing")
    with pytest.raises(FileExistsError):
        plan_outputs([source], target, None, "_processed", "error", True)
    assert plan_outputs([source], target, None, "_processed", "skip", True) == []


def test_retry_reduces_the_active_render_dimension():
    visual = argparse.Namespace(width_rule="visual", target_width=1654, dpi=200, quality=80)
    retry_settings(visual)
    assert visual.target_width < 1654
    assert visual.dpi == 200

    dpi = argparse.Namespace(width_rule="none", target_width=1654, dpi=200, quality=80)
    retry_settings(dpi)
    assert dpi.dpi < 200
    assert dpi.target_width == 1654


def test_verify_output_reports_bounds_and_page_count(tmp_path):
    output = make_pdf(tmp_path / "out.pdf", pages=2)
    report = verify_output(output, 2, None, "none", 1654)
    assert report["page_count_match"] is True
    assert report["content_inside_bounds"] is True
    assert report["size_limit_met"] is True
