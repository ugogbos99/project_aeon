"""Chunks page text and builds an in-memory TF-IDF index.

The index is built on the fly from whatever pages were just fetched live
for a question (see qa.py) — nothing is persisted to disk.
"""
from __future__ import annotations

from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer

from vsg_assistant.crawler import Page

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


def chunks_from_pages(pages: list[Page]) -> list[Chunk]:
    chunks: list[Chunk] = []
    for page in pages:
        for piece in _split_into_chunks(page.text):
            if piece.strip():
                chunks.append(Chunk(url=page.url, title=page.title, text=piece))
    return chunks


def build_tfidf_index(chunks: list[Chunk]):
    """Vectorizes chunks in memory. Returns (vectorizer, matrix)."""
    max_df = 0.9 if len(chunks) >= 5 else 1.0
    vectorizer = TfidfVectorizer(
        stop_words="english",
        ngram_range=(1, 2),
        max_df=max_df,
        min_df=1,
    )
    matrix = vectorizer.fit_transform([c.text for c in chunks])
    return vectorizer, matrix
