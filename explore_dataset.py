#!/usr/bin/env python3
"""
Explore and verify the NCERT Biology dataset (ncert-bio-v1) for RAG Under Pressure — Task 02.

Checks:
1. Counts PDFs and physical pages per class (Class 11, Class 12) and overall using PyMuPDF.
2. Compares each PDF's actual physical page count against data/manifest.json.
3. Verifies data/pages.jsonl has every physical page 1..N for each document, with no missing
   positions, duplicate positions, or duplicate Page IDs.
4. Gracefully reports missing PDF files (including empty-folder tests).
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import pymupdf


def load_manifest(manifest_path: Path) -> dict:
    with manifest_path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_pages_registry(pages_path: Path) -> list[dict]:
    records: list[dict] = []
    with pages_path.open("r", encoding="utf-8") as fh:
        for line_no, raw in enumerate(fh, start=1):
            line = raw.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_no} of {pages_path}: {exc}") from exc
    return records


def resolve_pdf_path(base_dir: Path, relative_path: str, pdf_root: Path | None) -> Path:
    if pdf_root is not None:
        rel = Path(relative_path)
        parts = rel.parts
        if parts and parts[0] == "NCERT_RAG_DATA":
            rel = Path(*parts[1:])
        return pdf_root / rel
    return base_dir / relative_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Explore and verify the NCERT Biology PDF dataset and page registry."
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("data/manifest.json"),
        help="Path to public data/manifest.json",
    )
    parser.add_argument(
        "--pages",
        type=Path,
        default=Path("data/pages.jsonl"),
        help="Path to public data/pages.jsonl",
    )
    parser.add_argument(
        "--base-dir",
        type=Path,
        default=Path("."),
        help="Directory containing NCERT_RAG_DATA/ (used when --pdf-dir is not set)",
    )
    parser.add_argument(
        "--pdf-dir",
        type=Path,
        default=None,
        help="Optional override path directly to the NCERT_RAG_DATA folder (or an empty folder for testing)",
    )
    parser.add_argument(
        "--inspect",
        nargs="*",
        default=[],
        help="Optional Page IDs to inspect (prints document ID, PDF path, physical page, and opening lines)",
    )
    args = parser.parse_args()

    manifest = load_manifest(args.manifest)
    pages = load_pages_registry(args.pages)

    corpus_version = manifest.get("corpus_version", "unknown")
    documents = manifest.get("documents", [])

    print(f"Dataset version: {corpus_version}")
    print(f"Manifest chapters listed: {len(documents)}")
    print("-" * 70)

    class_pdfs: dict[int, int] = defaultdict(int)
    class_pages: dict[int, int] = defaultdict(int)
    missing_pdfs: list[str] = []
    count_mismatches: list[str] = []

    docs_by_id: dict[str, dict] = {}
    for doc in documents:
        doc_id = doc["document_id"]
        docs_by_id[doc_id] = doc
        cls = int(doc["class"])
        expected_pages = int(doc["physical_page_count"])
        pdf_path = resolve_pdf_path(args.base_dir, doc["relative_path"], args.pdf_dir)

        if not pdf_path.is_file():
            missing_pdfs.append(f"{doc_id} ({doc['chapter_title']}): missing file at {pdf_path}")
            continue

        with pymupdf.open(pdf_path) as pdf:
            actual_pages = pdf.page_count

        class_pdfs[cls] += 1
        class_pages[cls] += actual_pages

        if actual_pages != expected_pages:
            count_mismatches.append(
                f"{doc_id} ({doc['chapter_title']}): expected {expected_pages} pages, found {actual_pages}"
            )

    # Verify Page IDs & physical page positions in pages.jsonl
    page_id_counts: dict[str, int] = defaultdict(int)
    doc_positions: dict[str, list[int]] = defaultdict(list)
    pages_by_id: dict[str, dict] = {}

    for rec in pages:
        pid = rec["page_id"]
        doc_id = rec["document_id"]
        pos = int(rec["physical_page_number"])
        page_id_counts[pid] += 1
        doc_positions[doc_id].append(pos)
        pages_by_id[pid] = rec

    duplicate_page_ids = [pid for pid, c in page_id_counts.items() if c > 1]
    missing_positions: list[str] = []
    duplicate_positions: list[str] = []
    extra_positions: list[str] = []

    for doc in documents:
        doc_id = doc["document_id"]
        expected = int(doc["physical_page_count"])
        seen = doc_positions.get(doc_id, [])
        pos_counts: dict[int, int] = defaultdict(int)
        for p in seen:
            pos_counts[p] += 1
        for p, c in sorted(pos_counts.items()):
            if c > 1:
                duplicate_positions.append(f"{doc_id} page {p} appears {c} times")
        expected_set = set(range(1, expected + 1))
        seen_set = set(seen)
        for p in sorted(expected_set - seen_set):
            missing_positions.append(f"{doc_id} missing physical page {p}")
        for p in sorted(seen_set - expected_set):
            extra_positions.append(f"{doc_id} unexpected physical page {p}")

    # Summary Table
    c11_pdfs, c11_pages = class_pdfs[11], class_pages[11]
    c12_pdfs, c12_pages = class_pdfs[12], class_pages[12]
    tot_pdfs, tot_pages = c11_pdfs + c12_pdfs, c11_pages + c12_pages

    print(f"{'Collection':<12} | {'PDFs opened':>11} | {'Pages counted':>13}")
    print("-" * 44)
    print(f"{'Class 11':<12} | {c11_pdfs:>11} | {c11_pages:>13}")
    print(f"{'Class 12':<12} | {c12_pdfs:>11} | {c12_pages:>13}")
    print(f"{'Total':<12} | {tot_pdfs:>11} | {tot_pages:>13}")
    print("-" * 70)
    print(f"Total registry rows : {len(pages)}")
    print(f"Unique Page IDs     : {len(page_id_counts)}")
    print(f"Missing PDFs        : {len(missing_pdfs)}")
    if missing_pdfs:
        for msg in missing_pdfs[:5]:
            print(f"  - {msg}")
        if len(missing_pdfs) > 5:
            print(f"  ... and {len(missing_pdfs) - 5} more missing PDF(s)")
    print(f"Page count mismatches: {len(count_mismatches)}")
    for msg in count_mismatches:
        print(f"  - {msg}")
    print(f"Duplicate Page IDs  : {len(duplicate_page_ids)}")
    print(f"Missing positions   : {len(missing_positions)}")
    print(f"Duplicate positions : {len(duplicate_positions)}")
    print(f"Unexpected positions: {len(extra_positions)}")

    if args.inspect:
        print("\n=== SAMPLE PAGE INSPECTIONS ===")
        for pid in args.inspect:
            rec = pages_by_id.get(pid)
            if not rec:
                print(f"[NOT FOUND] Page ID {pid}")
                continue
            doc = docs_by_id[rec["document_id"]]
            pos = int(rec["physical_page_number"])
            pdf_path = resolve_pdf_path(args.base_dir, doc["relative_path"], args.pdf_dir)
            print(f"\nPage ID       : {pid}")
            print(f"Class         : {doc['class']} | Document ID: {doc['document_id']} | Chapter: {doc['chapter_title']}")
            print(f"Physical page : {pos} | File: {pdf_path}")
            if pdf_path.is_file():
                with pymupdf.open(pdf_path) as pdf:
                    text = pdf[pos - 1].get_text("text").strip()
                    snippet = "\n".join(line.strip() for line in text.splitlines()[:12] if line.strip())
                    print("Opening text snippet:")
                    print(snippet)
            else:
                print("  (PDF file not found)")

    has_errors = any(
        [missing_pdfs, count_mismatches, duplicate_page_ids, missing_positions, duplicate_positions, extra_positions]
    )
    return 1 if has_errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
