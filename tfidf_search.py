#!/usr/bin/env python3
"""TF-IDF + Cosine Similarity search tool for NCERT Biology passages (Task 04)."""

from __future__ import annotations

import argparse
import json
import math
import re
from collections import Counter
from pathlib import Path

TOKEN_RE = re.compile(r"[a-z0-9]+")

# Lightweight English stopword list so common function words do not skew queries
STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "do", "does", "for",
        "from", "how", "in", "into", "is", "it", "its", "of", "on", "or",
        "that", "the", "their", "them", "these", "this", "to", "what", "when",
        "where", "which", "who", "why", "with",
    }
)


def tokenize(text: str) -> list[str]:
    """Lowercase alphanumeric tokenization with lightweight stopword removal."""
    tokens = TOKEN_RE.findall(text.lower())
    filtered = [t for t in tokens if len(t) > 1 and t not in STOPWORDS]
    return filtered if filtered else tokens


class TfidfIndex:
    """In-memory TF-IDF index using smooth IDF and L2-normalized cosine similarity."""

    def __init__(self, passages: list[dict]) -> None:
        self.passages = passages
        self.doc_count = len(passages)
        self.idf: dict[str, float] = {}
        self.doc_vectors: list[dict[str, float]] = []
        self._build()

    def _build(self) -> None:
        doc_freq: Counter[str] = Counter()
        tokenized_docs: list[list[str]] = []

        for record in self.passages:
            tokens = tokenize(record["text"])
            tokenized_docs.append(tokens)
            doc_freq.update(set(tokens))

        # Smooth IDF: log((N + 1) / (df + 1)) + 1.0
        self.idf = {
            term: math.log((self.doc_count + 1) / (df + 1)) + 1.0
            for term, df in doc_freq.items()
        }

        for tokens in tokenized_docs:
            counts = Counter(tokens)
            weights: dict[str, float] = {}
            for term, tf in counts.items():
                # Sublinear TF weighting dampens repeated terms inside long passages
                weights[term] = (1.0 + math.log(tf)) * self.idf[term]
            norm = math.sqrt(sum(w * w for w in weights.values()))
            if norm > 0.0:
                weights = {t: w / norm for t, w in weights.items()}
            self.doc_vectors.append(weights)

    def _query_vector(self, query_text: str) -> dict[str, float]:
        counts = Counter(tokenize(query_text))
        weights: dict[str, float] = {}
        for term, tf in counts.items():
            if term in self.idf:
                weights[term] = (1.0 + math.log(tf)) * self.idf[term]
        norm = math.sqrt(sum(w * w for w in weights.values()))
        if norm > 0.0:
            weights = {t: w / norm for t, w in weights.items()}
        return weights

    def search(self, query_text: str, top_k: int = 3) -> list[tuple[float, dict]]:
        """Return up to top_k (score, passage) hits sorted by (-score, passage_id)."""
        if top_k <= 0:
            return []
        q_vec = self._query_vector(query_text)
        if not q_vec:
            return []

        scored: list[tuple[float, str, dict]] = []
        for record, d_vec in zip(self.passages, self.doc_vectors):
            if not d_vec:
                continue
            score = sum(q_w * d_vec.get(term, 0.0) for term, q_w in q_vec.items())
            if score > 0.0:
                scored.append((score, record["passage_id"], record))

        # Deterministic tie-breaking: highest score first, then ascending passage_id
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [(s, rec) for s, _, rec in scored[:top_k]]


def load_jsonl(path: Path) -> list[dict]:
    records: list[dict] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            stripped = line.strip()
            if stripped:
                records.append(json.loads(stripped))
    return records


def preview_text(text: str, max_chars: int = 180) -> str:
    compact = " ".join(text.split())
    if len(compact) <= max_chars:
        return compact
    return compact[: max_chars - 3].rstrip() + "..."


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Search NCERT Biology JSONL passages using TF-IDF and cosine similarity."
    )
    parser.add_argument("--passages", required=True, type=Path, help="Input passages JSONL file")
    parser.add_argument("--queries", type=Path, help="Input queries JSONL file (question_id, question)")
    parser.add_argument("--query", type=str, help="Single ad-hoc question string")
    parser.add_argument("--question-id", type=str, default="adhoc-001", help="ID for --query mode")
    parser.add_argument("--k", type=int, default=3, help="Maximum number of results per question")
    parser.add_argument("--output", type=Path, help="Optional output rankings JSONL file")
    args = parser.parse_args()

    if not args.queries and not args.query:
        parser.error("Provide either --queries <file.jsonl> or --query <text>.")

    passages = load_jsonl(args.passages)
    index = TfidfIndex(passages)
    print(f"Indexed {index.doc_count} passages ({len(index.idf)} unique terms) from {args.passages}")

    queries: list[dict] = []
    if args.queries:
        queries.extend(load_jsonl(args.queries))
    if args.query:
        queries.append({"question_id": args.question_id, "question": args.query})

    rankings: list[dict] = []
    for q in queries:
        qid = q["question_id"]
        qtext = q["question"]
        hits = index.search(qtext, top_k=args.k)
        rankings.append(
            {
                "question_id": qid,
                "passage_ids": [rec["passage_id"] for _, rec in hits],
            }
        )

        print(f"\n[{qid}] {qtext}")
        if not hits:
            print("  No matching passages (returned []).")
            continue
        for rank, (score, rec) in enumerate(hits, start=1):
            pages = ", ".join(rec["source_page_ids"])
            print(
                f"  #{rank} | score={score:.4f} | {rec['passage_id']} | "
                f"doc={rec['document_id']} | pages={pages}"
            )
            print(f"       preview: {preview_text(rec['text'])}")

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", encoding="utf-8") as fh:
            for row in rankings:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"\nSaved {len(rankings)} ranked result(s) to {args.output}")


if __name__ == "__main__":
    main()
