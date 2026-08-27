"""Builds a searchable TF-IDF index over the crawled VSG pages."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
PAGES_DIR = DATA_DIR / "pages"
INDEX_DIR = DATA_DIR / "index"

CHUNK_SIZE = 900
CHUNK_OVERLAP = 150


@dataclass
class Chunk:
    url: str
    title: str
    text: str


def _split_into_chunks(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    chunks = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + size, n)
        chunks.append(text[start:end])
        if end == n:
            break
        start = end - overlap
    return chunks


def load_chunks() -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in sorted(PAGES_DIR.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        for piece in _split_into_chunks(data["text"]):
            if piece.strip():
                chunks.append(Chunk(url=data["url"], title=data["title"], text=piece))
    return chunks


def build_index() -> None:
    if not PAGES_DIR.exists() or not any(PAGES_DIR.glob("*.json")):
        raise RuntimeError(
            f"No crawled pages found in {PAGES_DIR}. Run the crawler first: "
            "python -m vsg_assistant.cli crawl"
        )

    chunks = load_chunks()
    num_pages = len(list(PAGES_DIR.glob("*.json")))
    print(f"Loaded {len(chunks)} text chunks from {num_pages} pages")

    # max_df<1.0 is only meaningful once there are enough documents for it to
    # exclude at least one; with a tiny corpus it can conflict with min_df.
    max_df = 0.9 if len(chunks) >= 5 else 1.0
    vectorizer = TfidfVectorizer(
        stop_words="english",
        ngram_range=(1, 2),
        max_df=max_df,
        min_df=1,
    )
    matrix = vectorizer.fit_transform([c.text for c in chunks])

    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(vectorizer, INDEX_DIR / "vectorizer.joblib")
    joblib.dump(matrix, INDEX_DIR / "matrix.joblib")
    joblib.dump(chunks, INDEX_DIR / "chunks.joblib")
    print(f"Saved index ({matrix.shape[0]} chunks, {matrix.shape[1]} terms) to {INDEX_DIR}")


if __name__ == "__main__":
    build_index()
