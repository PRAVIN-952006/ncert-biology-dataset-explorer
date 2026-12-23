# NCERT Biology Dataset Explorer, Passage Cleaner & TF-IDF Search

Python utilities for OpenCode '26 **RAGUnderPressure** (Tasks 02, 03 & 04).

## Requirements

- Python 3.12+ (tested on Python 3.13 / 3.14)
- Task 02 (`explore_dataset.py`): `pymupdf`
- Task 03 (`clean_passages.py`): Python standard library only (zero external dependencies)
- Task 04 (`tfidf_search.py`): Python standard library only (zero external dependencies)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install pymupdf
```

## Task 02 — Explore the NCERT Biology Dataset

```bash
python3 explore_dataset.py \
  --manifest /path/to/RAGUnderPressure/data/manifest.json \
  --pages /path/to/RAGUnderPressure/data/pages.jsonl \
  --pdf-dir /path/to/NCERT_RAG_DATA
```

## Task 03 — Clean and Segment Baseline Passages

1. Generate and validate the unchanged baseline from the `RAGUnderPressure` repository:

```bash
cd /path/to/RAGUnderPressure
python scripts/extract_pages.py --dataset-root /path/to/NCERT_RAG_DATA --output generated/task03-baseline.jsonl
python scripts/validate_retrieval.py --passages generated/task03-baseline.jsonl
```

2. Run `clean_passages.py` to remove repeated reprint footers and running headers, collapse consecutive duplicate faux-bold lines, repair broken hyphenation and mid-sentence line wraps, and split multi-section pages at numbered headings while preserving official `document_id` and `source_page_ids`:

```bash
python /path/to/ncert-biology-dataset-explorer/clean_passages.py \
  --input generated/task03-baseline.jsonl \
  --output generated/task03-improved.jsonl
```

3. Validate the improved passages:

```bash
python scripts/validate_retrieval.py --passages generated/task03-improved.jsonl
```

## Task 04 — Build the Librarian (TF-IDF + Cosine Similarity Search)

1. Verify on the practice collection (`K = 1`):

```bash
cd /path/to/RAGUnderPressure
python3 /path/to/ncert-biology-dataset-explorer/tfidf_search.py \
  --passages examples/retrieval/passages-valid.jsonl \
  --queries examples/retrieval/queries.jsonl \
  --k 1 \
  --output generated/task04-practice-results.jsonl
python3 scripts/validate_retrieval.py \
  --passages examples/retrieval/passages-valid.jsonl \
  --results generated/task04-practice-results.jsonl
```

2. Run on the full NCERT Biology passage collection (`generated/task03-improved.jsonl`, `K = 3`) and validate:

```bash
cd /path/to/RAGUnderPressure
python3 /path/to/ncert-biology-dataset-explorer/tfidf_search.py \
  --passages generated/task03-improved.jsonl \
  --queries generated/task04-queries.jsonl \
  --k 3 \
  --output generated/task04-results.jsonl
python3 scripts/validate_retrieval.py \
  --passages generated/task03-improved.jsonl \
  --results generated/task04-results.jsonl
```

3. Ad-hoc single query mode:

```bash
python3 /path/to/ncert-biology-dataset-explorer/tfidf_search.py \
  --passages generated/task03-improved.jsonl \
  --query "What is the function of mitochondria in eukaryotic cells?" \
  --k 3
```

Keep PDFs, screenshots, indexes, and generated JSONL files out of Git.
