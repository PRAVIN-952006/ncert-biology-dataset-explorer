# NCERT Biology Dataset Explorer (`ncert-bio-v1`)

Python verification and exploration script for **RAG Under Pressure — Task 02**.

## What It Checks

1. Counts PDFs and physical pages for **Class 11**, **Class 12**, and the full corpus using **PyMuPDF** (`pymupdf`).
2. Compares each PDF's physical page count against `data/manifest.json`.
3. Validates `data/pages.jsonl` to confirm every document has continuous physical pages `1..N`, with zero duplicate Page IDs, zero missing positions, zero duplicate positions, and zero unexpected positions.
4. Gracefully handles and reports missing PDFs (including empty-folder tests) without crashing.
5. Optionally inspects specific Page IDs (`--inspect`) to trace a Page ID directly back to its PDF file, chapter, physical page number, and opening text lines.

## Setup

Requires Python 3.12+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install pymupdf
```

## Usage

Pass your local paths to the public metadata files (`manifest.json`, `pages.jsonl`) and your local `NCERT_RAG_DATA` folder:

```bash
python3 explore_dataset.py \
  --manifest /path/to/RAGUnderPressure/data/manifest.json \
  --pages /path/to/RAGUnderPressure/data/pages.jsonl \
  --pdf-dir /path/to/NCERT_RAG_DATA
```

### Inspecting Specific Page IDs

```bash
python3 explore_dataset.py \
  --manifest /path/to/RAGUnderPressure/data/manifest.json \
  --pages /path/to/RAGUnderPressure/data/pages.jsonl \
  --pdf-dir /path/to/NCERT_RAG_DATA \
  --inspect ncert-bio-v1-C11-BIO-CH06-kebo106-P0002 ncert-bio-v1-C12-BIO-CH13-lebo113-P0002
```

### Testing Missing-File Handling (Empty Folder)

```bash
mkdir -p /tmp/empty_ncert_test
python3 explore_dataset.py \
  --manifest /path/to/RAGUnderPressure/data/manifest.json \
  --pages /path/to/RAGUnderPressure/data/pages.jsonl \
  --pdf-dir /tmp/empty_ncert_test
```

## Note on Dataset Files

In accordance with the repository guidelines, no NCERT PDFs or full textbook contents are committed to this repository.
