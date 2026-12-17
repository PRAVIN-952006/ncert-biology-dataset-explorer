"""Clean and segment NCERT Biology baseline passages for Task 03.

Fixes applied while preserving official document_id and source_page_ids:
1. Remove repeated NCERT reprint footers and running page headers/numbers.
2. Collapse consecutive duplicate lines caused by PDF faux-bold overprinting.
3. Repair broken line-wrap hyphenation and unwrap mid-sentence hard line breaks.
4. Split multi-section pages at numbered headings into distinct passages.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

REPRINT_FOOTER_RE = re.compile(r"(?i)^(?:reprint|rationalised)\s+20\d{2}-\d{2}\s*$")
LEADING_PAGE_NUM_RE = re.compile(r"^\d{1,3}$")
ALL_CAPS_HEADER_RE = re.compile(r"^[A-Z][A-Z0-9\s:&,.'-]{2,}$")
SECTION_HEADING_RE = re.compile(r"^\d+\.\d+(?:\.\d+)?\s+[A-Z]")
MIN_SPLIT_CHARS = 120


def strip_headers_and_footers(lines: list[str]) -> list[str]:
    """Remove trailing NCERT reprint notices and top running headers/page numbers."""
    cleaned = [line.strip() for line in lines]

    while cleaned and not cleaned[-1]:
        cleaned.pop()
    while cleaned and REPRINT_FOOTER_RE.match(cleaned[-1]):
        cleaned.pop()
        while cleaned and not cleaned[-1]:
            cleaned.pop()

    # Strip leading running header pairs such as "6\nBIOLOGY" or "BIOLOGICAL CLASSIFICATION\n11"
    # (including repeated page numbers from faux-bold overprinting).
    idx = 0
    while idx < len(cleaned) and not cleaned[idx]:
        idx += 1

    if idx < len(cleaned) and LEADING_PAGE_NUM_RE.match(cleaned[idx]):
        j = idx
        while j < len(cleaned) and LEADING_PAGE_NUM_RE.match(cleaned[j]):
            j += 1
        if j < len(cleaned) and cleaned[j].upper() == "BIOLOGY":
            idx = j + 1
    elif idx < len(cleaned) and ALL_CAPS_HEADER_RE.match(cleaned[idx]):
        j = idx + 1
        while j < len(cleaned) and LEADING_PAGE_NUM_RE.match(cleaned[j]):
            j += 1
        if j > idx + 1:
            idx = j

    return cleaned[idx:]


def deduplicate_overprinted_lines(lines: list[str]) -> list[str]:
    """Collapse consecutive identical or suffix-repeated lines from PDF faux-bold rendering."""
    out: list[str] = []
    for line in lines:
        if not line:
            if out and out[-1] != "":
                out.append("")
            continue
        if out:
            prev = out[-1]
            # Exact consecutive duplicate (e.g. "Characteristics of the Five Kingdoms" x5)
            if line == prev:
                continue
            # Overprinted bold tail of previous line (e.g. "... Five Kingdom Classification." followed by "Five Kingdom Classification.")
            if len(line) >= 4 and prev.endswith(line):
                continue
        out.append(line)
    return out


def unwrap_lines(lines: list[str]) -> str:
    """Repair broken hyphenation across line wraps and join mid-sentence line breaks."""
    paragraphs: list[str] = []
    current = ""

    def flush() -> None:
        nonlocal current
        if current:
            paragraphs.append(re.sub(r"[ \t]{2,}", " ", current).strip())
            current = ""

    for line in lines:
        if not line:
            flush()
            continue

        # Start a fresh paragraph on numbered headings or figure captions.
        if SECTION_HEADING_RE.match(line) or re.match(r"^(?:Figure|Table|Box)\s+\d", line):
            flush()
            current = line
            continue

        if not current:
            current = line
            continue

        # Join intra-word hyphenation across line wrap (e.g. "organ-\nisms" -> "organisms").
        if re.search(r"[A-Za-z]{2,}-$", current) and re.match(r"^[a-z]{2,}", line):
            current = current[:-1] + line
        # Keep paragraph break if previous line ends a sentence and next line looks like a new heading/block.
        elif re.search(r"[.?!:]$", current) and ALL_CAPS_HEADER_RE.match(line):
            flush()
            current = line
        else:
            current = f"{current} {line}"

    flush()
    return "\n\n".join(paragraphs).strip()


def split_by_section_headings(text: str) -> list[str]:
    """Split a cleaned page into smaller passages when multiple numbered headings appear."""
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    if len(paragraphs) < 2:
        return [text] if text else []

    chunks: list[list[str]] = []
    current: list[str] = []

    for para in paragraphs:
        if SECTION_HEADING_RE.match(para) and current:
            current_text = "\n\n".join(current)
            if len(current_text) >= MIN_SPLIT_CHARS:
                chunks.append(current)
                current = [para]
                continue
        current.append(para)

    if current:
        if chunks and len("\n\n".join(current)) < MIN_SPLIT_CHARS:
            chunks[-1].extend(current)
        else:
            chunks.append(current)

    return ["\n\n".join(chunk).strip() for chunk in chunks if chunk]


def process_baseline(baseline_path: Path, output_path: Path) -> tuple[int, int, int]:
    """Read baseline JSONL, apply all 4 fixes, and write improved JSONL."""
    docs: set[str] = set()
    baseline_count = 0
    improved_records: list[dict] = []

    with baseline_path.open("r", encoding="utf-8") as src:
        for raw_line in src:
            raw_line = raw_line.strip()
            if not raw_line:
                continue
            record = json.loads(raw_line)
            baseline_count += 1
            docs.add(record["document_id"])

            lines = record["text"].splitlines()
            lines = strip_headers_and_footers(lines)
            lines = deduplicate_overprinted_lines(lines)
            cleaned_text = unwrap_lines(lines)

            # Fallback to original trimmed text if cleaning ever empties a page.
            if not cleaned_text:
                cleaned_text = record["text"].strip()

            segments = split_by_section_headings(cleaned_text)
            if not segments:
                segments = [cleaned_text]

            base_id = record["passage_id"]
            if base_id.endswith("-001"):
                id_prefix = base_id[:-4]
            else:
                id_prefix = base_id

            for idx, seg_text in enumerate(segments, start=1):
                new_record = dict(record)
                new_record["passage_id"] = f"{id_prefix}-{idx:03d}"
                new_record["text"] = seg_text
                # Preserve exact official document_id and source_page_ids unchanged.
                improved_records.append(new_record)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as dst:
        for rec in improved_records:
            dst.write(json.dumps(rec, ensure_ascii=False) + "\n")

    return len(docs), baseline_count, len(improved_records)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="Path to baseline JSONL generated by starter extract_pages.py",
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Path to write improved passages JSONL",
    )
    args = parser.parse_args()

    doc_count, baseline_count, improved_count = process_baseline(args.input, args.output)
    print(f"Documents processed: {doc_count}")
    print(f"Baseline passages read: {baseline_count}")
    print(f"Improved passages written: {improved_count}")
    print(f"Output: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
