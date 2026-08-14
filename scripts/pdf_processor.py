"""Merge, normalize, and compress PDFs without cropping page content."""

from __future__ import annotations

import argparse
import copy
import fnmatch
import json
import re
import sys
from pathlib import Path

import fitz


MM_TO_PT = 72 / 25.4
A4_W = 210 * MM_TO_PT
A4_H = 297 * MM_TO_PT
PRESETS = {"high": (300, 90), "balanced": (200, 80), "small": (150, 60)}
GENERATED_SUFFIXES = ("_processed.pdf", "_compressed.pdf", "_normalized.pdf")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path)
    parser.add_argument("--merge", action="store_true")
    parser.add_argument("--compress", action="store_true")
    parser.add_argument("--normalize", action="store_true")
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--name-suffix", default="_processed")
    parser.add_argument("--collision", choices=["error", "skip", "overwrite"], default="error")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--recursive", action="store_true")
    parser.add_argument("--pattern", default="*.pdf")
    parser.add_argument("--include", action="append", default=[])
    parser.add_argument("--exclude", action="append", default=[])
    parser.add_argument("--sort", choices=["natural", "name", "mtime", "ctime"], default="natural")
    parser.add_argument("--reverse", action="store_true")
    parser.add_argument("--order-file", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--no-verify", action="store_true")
    parser.add_argument("--page-size", choices=["original", "a4", "mixed-a4-width", "custom"], default="original")
    parser.add_argument("--custom-width", type=float)
    parser.add_argument("--custom-height", type=float)
    parser.add_argument("--width-rule", choices=["none", "visual", "fixed"], default="none")
    parser.add_argument("--target-width", type=int, default=1654)
    parser.add_argument("--fit", choices=["contain"], default="contain")
    parser.add_argument("--preset", choices=list(PRESETS), default="balanced")
    parser.add_argument("--dpi", type=int)
    parser.add_argument("--quality", type=int)
    parser.add_argument("--max-bytes", type=int)
    parser.add_argument("--color", choices=["color", "gray", "bw"], default="color")
    parser.add_argument("--keep-metadata", action="store_true")
    parser.add_argument("--pages", help="Only process selected 1-based pages, e.g. 1-2,4,7-9")
    return parser.parse_args()


def natural_key(path: Path) -> list[object]:
    return [int(part) if part.isdigit() else part.casefold() for part in re.split(r"(\d+)", path.name)]


def parse_order_file(path: Path) -> list[str]:
    if not path.is_file():
        raise FileNotFoundError(f"Order file does not exist: {path}")
    return [line.strip() for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip() and not line.lstrip().startswith("#")]


def _matches(path: Path, patterns: list[str]) -> bool:
    return not patterns or any(fnmatch.fnmatch(path.name, pattern) or fnmatch.fnmatch(str(path), pattern) for pattern in patterns)


def discover_inputs(inputs: list[Path], recursive: bool, pattern: str, includes: list[str], excludes: list[str], excluded_paths: set[Path], sort_rule: str = "natural", reverse: bool = False, order_file: Path | None = None) -> list[Path]:
    files: list[Path] = []
    has_directory_input = False
    for raw in inputs:
        path = raw.expanduser().resolve()
        if path.is_file():
            candidates = [path]
        elif path.is_dir():
            has_directory_input = True
            candidates = list(path.rglob(pattern) if recursive else path.glob(pattern))
        else:
            raise FileNotFoundError(f"Input does not exist: {path}")
        for candidate in candidates:
            candidate = candidate.resolve()
            if candidate.suffix.casefold() != ".pdf" or any(candidate == excluded or excluded in candidate.parents for excluded in excluded_paths):
                continue
            if any(candidate.name.casefold().endswith(suffix) for suffix in GENERATED_SUFFIXES):
                continue
            if not _matches(candidate, includes) or (excludes and _matches(candidate, excludes)):
                continue
            if candidate not in files:
                files.append(candidate)
    if not files:
        raise ValueError("No PDF files matched the input and filtering rules.")
    if order_file:
        base = order_file.expanduser().resolve().parent
        ordered_names = parse_order_file(order_file.expanduser().resolve())
        by_relative = {str(path.relative_to(base)).replace("\\", "/"): path for path in files if path.is_relative_to(base)}
        by_name = {path.name: path for path in files}
        ordered: list[Path] = []
        for name in ordered_names:
            key = name.replace("\\", "/")
            match = by_relative.get(key) or by_name.get(Path(name).name)
            if match and match not in ordered:
                ordered.append(match)
        matched_relative = {str(path.relative_to(base)).replace("\\", "/") for path in ordered if path.is_relative_to(base)}
        matched_names = {path.name for path in ordered}
        missing = [name for name in ordered_names if name.replace("\\", "/") not in matched_relative and Path(name).name not in matched_names]
        if missing:
            raise ValueError("Order file references files not found: " + ", ".join(missing))
        files = ordered
    elif sort_rule == "natural" and has_directory_input:
        files.sort(key=natural_key, reverse=reverse)
    elif sort_rule == "natural" and reverse:
        files.sort(key=natural_key, reverse=True)
    elif sort_rule == "name":
        files.sort(key=lambda path: path.name.casefold(), reverse=reverse)
    elif sort_rule == "mtime":
        files.sort(key=lambda path: path.stat().st_mtime, reverse=reverse)
    elif sort_rule == "ctime":
        files.sort(key=lambda path: path.stat().st_ctime, reverse=reverse)
    return files


def parse_pages(value: str | None) -> set[int] | None:
    if not value:
        return None
    pages: set[int] = set()
    for part in value.split(","):
        bounds = part.strip().split("-")
        if len(bounds) == 1:
            start = end = int(bounds[0])
        elif len(bounds) == 2:
            start, end = int(bounds[0]), int(bounds[1])
        else:
            raise ValueError(f"Invalid page range: {part}")
        if start < 1 or end < start:
            raise ValueError(f"Invalid page range: {part}")
        pages.update(range(start, end + 1))
    return pages


def validate(args: argparse.Namespace) -> None:
    if args.output and args.output_dir:
        raise ValueError("Use either --output or --output-dir, not both")
    if args.output_dir and args.merge:
        raise ValueError("--merge requires --output, not --output-dir")
    if args.merge and not args.output:
        raise ValueError("--output is required when --merge is used")
    if args.target_width <= 0:
        raise ValueError("--target-width must be positive")
    if args.page_size == "custom" and (not args.custom_width or not args.custom_height):
        raise ValueError("--custom-width and --custom-height are required with --page-size custom")
    if args.quality is not None and not 1 <= args.quality <= 100:
        raise ValueError("--quality must be between 1 and 100")
    if args.dpi is not None and args.dpi <= 0:
        raise ValueError("--dpi must be positive")
    if args.max_bytes is not None and args.max_bytes <= 0:
        raise ValueError("--max-bytes must be positive")
    if args.max_bytes is not None and not args.compress:
        raise ValueError("--max-bytes requires --compress")
    parse_pages(args.pages)


def plan_outputs(inputs: list[Path], output: Path | None, output_dir: Path | None, suffix: str, collision: str, merge: bool) -> list[tuple[list[Path], Path]]:
    if output:
        target = output.expanduser().resolve()
        if target.exists() and collision == "error":
            raise FileExistsError(f"Output already exists: {target}")
        if target.exists() and collision == "skip":
            return []
        if target.exists() and collision == "overwrite":
            target.unlink()
        target.parent.mkdir(parents=True, exist_ok=True)
        return [(inputs, target)]
    directory = (output_dir or inputs[0].parent).expanduser().resolve()
    directory.mkdir(parents=True, exist_ok=True)
    jobs: list[tuple[list[Path], Path]] = []
    for path in inputs:
        target = directory / f"{path.stem}{suffix}.pdf"
        if target.exists() and collision == "error":
            raise FileExistsError(f"Output already exists: {target}")
        if target.exists() and collision == "skip":
            continue
        if target.exists() and collision == "overwrite":
            target.unlink()
        jobs.append(([path], target))
    return jobs


def physical_size(page: fitz.Page, args: argparse.Namespace) -> tuple[float, float]:
    landscape = page.rect.width >= page.rect.height
    if args.page_size == "original":
        return page.rect.width, page.rect.height
    if args.page_size == "custom":
        width, height = args.custom_width * MM_TO_PT, args.custom_height * MM_TO_PT
        return (max(width, height), min(width, height)) if landscape else (min(width, height), max(width, height))
    if args.page_size == "mixed-a4-width" and landscape:
        return A4_W, A4_W * page.rect.height / page.rect.width
    return (A4_H, A4_W) if landscape else (A4_W, A4_H)


def render_page(page: fitz.Page, args: argparse.Namespace) -> fitz.Pixmap:
    if args.width_rule in {"visual", "fixed"}:
        width = args.target_width
    else:
        dpi = args.dpi or (PRESETS[args.preset][0] if args.compress else 200)
        width = max(1, round(page.rect.width / 72 * dpi))
    height = max(1, round(width * page.rect.height / page.rect.width))
    pixmap = page.get_pixmap(matrix=fitz.Matrix(width / page.rect.width, height / page.rect.height), alpha=False)
    if args.color in {"gray", "bw"}:
        pixmap = fitz.Pixmap(fitz.csGRAY, pixmap)
    return pixmap


def encode_image(pixmap: fitz.Pixmap, args: argparse.Namespace) -> bytes:
    if args.compress:
        return pixmap.tobytes("jpg", jpg_quality=args.quality or PRESETS[args.preset][1])
    return pixmap.tobytes("png")


def contain_rect(page_rect: fitz.Rect, image: fitz.Pixmap) -> fitz.Rect:
    scale = min(page_rect.width / image.width, page_rect.height / image.height)
    width, height = image.width * scale, image.height * scale
    x = page_rect.x0 + (page_rect.width - width) / 2
    y = page_rect.y0 + (page_rect.height - height) / 2
    return fitz.Rect(x, y, x + width, y + height)


def process(inputs: list[Path], output: Path, args: argparse.Namespace) -> dict:
    result = fitz.open()
    pages: list[tuple[float, float, tuple[int, int] | None]] = []
    global_page_number = 0
    selected_pages = parse_pages(args.pages)
    source_metadata = None
    for input_path in inputs:
        source = fitz.open(input_path)
        if source_metadata is None:
            source_metadata = source.metadata
        for page in source:
            global_page_number += 1
            selected = selected_pages is None or global_page_number in selected_pages
            needs_rebuild = selected and (args.compress or args.normalize or args.width_rule != "none")
            if not needs_rebuild:
                result.insert_pdf(source, from_page=page.number, to_page=page.number)
                pages.append((page.rect.width, page.rect.height, None))
                continue
            pixmap = render_page(page, args)
            width_pt, height_pt = physical_size(page, args)
            target = result.new_page(width=width_pt, height=height_pt)
            target.insert_image(contain_rect(target.rect, pixmap), stream=encode_image(pixmap, args))
            pages.append((width_pt, height_pt, (pixmap.width, pixmap.height)))
        source.close()
    if args.keep_metadata and source_metadata:
        result.set_metadata(source_metadata)
    result.save(output, garbage=4, deflate=True)
    result.close()
    return {"output": str(output), "pages": len(pages), "bytes": output.stat().st_size, "page_info": pages}


def retry_settings(args: argparse.Namespace) -> None:
    if args.width_rule in {"visual", "fixed"}:
        args.target_width = max(300, round(args.target_width * 0.85))
    else:
        args.dpi = max(40, round(args.dpi * 0.85))
    args.quality = max(35, args.quality - 5)


def verify_output(output: Path, expected_pages: int, max_bytes: int | None, width_rule: str, target_width: int) -> dict:
    document = fitz.open(output)
    image_widths: list[int] = []
    page_sizes: list[list[float]] = []
    orientations = {"portrait": 0, "landscape": 0, "square": 0}
    content_inside_bounds = True
    for page in document:
        page_sizes.append([round(page.rect.width, 2), round(page.rect.height, 2)])
        orientation = "landscape" if page.rect.width > page.rect.height else "portrait" if page.rect.height > page.rect.width else "square"
        orientations[orientation] += 1
        for image in page.get_images(full=True):
            image_widths.append(image[2])
        for image in page.get_image_info():
            bbox = fitz.Rect(image["bbox"])
            expanded_page = fitz.Rect(page.rect.x0 - 0.5, page.rect.y0 - 0.5, page.rect.x1 + 0.5, page.rect.y1 + 0.5)
            if not expanded_page.contains(bbox):
                content_inside_bounds = False
    document.close()
    visual_widths_match = True
    if width_rule in {"visual", "fixed"} and image_widths:
        visual_widths_match = max(image_widths) - min(image_widths) <= 1
    return {
        "page_count_match": len(page_sizes) == expected_pages,
        "content_inside_bounds": content_inside_bounds,
        "visual_widths_match": visual_widths_match,
        "page_sizes": page_sizes,
        "orientations": orientations,
        "image_widths": sorted(set(image_widths)),
        "size_limit_met": max_bytes is None or output.stat().st_size <= max_bytes,
    }


def main() -> int:
    try:
        args = parse_args()
        if args.overwrite:
            args.collision = "overwrite"
        validate(args)
        preliminary_exclusions = {args.output.expanduser().resolve()} if args.output else set()
        if args.output_dir:
            preliminary_exclusions.add(args.output_dir.expanduser().resolve())
        inputs = discover_inputs(args.inputs, args.recursive, args.pattern, args.include, args.exclude, preliminary_exclusions, args.sort, args.reverse, args.order_file)
        merge = args.merge or bool(args.output)
        if args.output_dir and args.merge:
            raise ValueError("--merge cannot be combined with --output-dir")
        jobs = plan_outputs(inputs, args.output, args.output_dir, args.name_suffix, args.collision, merge)
        results = []
        for job_inputs, output in jobs:
            job_args = copy.copy(args)
            if job_args.compress:
                job_args.dpi = job_args.dpi or PRESETS[job_args.preset][0]
                job_args.quality = job_args.quality or PRESETS[job_args.preset][1]
            result = process(job_inputs, output, job_args)
            attempts = 0
            while job_args.max_bytes and result["bytes"] > job_args.max_bytes and attempts < 12 and (job_args.dpi > 40 if job_args.width_rule == "none" else job_args.target_width > 300):
                retry_settings(job_args)
                result = process(job_inputs, output, job_args)
                attempts += 1
            if job_args.max_bytes and result["bytes"] > job_args.max_bytes:
                raise ValueError(f"Could not meet --max-bytes={job_args.max_bytes}; final size={result['bytes']}")
            result["input_files"] = [str(path) for path in job_inputs]
            result["attempts"] = attempts
            result["settings"] = {"dpi": job_args.dpi, "quality": job_args.quality, "target_width": job_args.target_width}
            result["validation"] = {"skipped": args.no_verify} if args.no_verify else verify_output(output, result["pages"], args.max_bytes, args.width_rule, args.target_width)
            results.append(result)
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
