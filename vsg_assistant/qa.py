"""Answers questions about the VSG docs using the TF-IDF index.

Retrieval is purely local (TF-IDF + cosine similarity), so this works with
no external API. If an OPENAI_API_KEY environment variable is set, retrieved
passages are also sent to an LLM to synthesize a natural-language answer with
citations; otherwise the top matching excerpts are returned directly.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

import joblib
from sklearn.metrics.pairwise import cosine_similarity

from vsg_assistant.indexer import INDEX_DIR, Chunk, build_index

TOP_K = 6


@dataclass
class Result:
    score: float
    url: str
    title: str
    text: str


class VSGIndex:
    def __init__(self) -> None:
        if not (INDEX_DIR / "vectorizer.joblib").exists():
            print("No index found, building one now...")
            build_index()
        self.vectorizer = joblib.load(INDEX_DIR / "vectorizer.joblib")
        self.matrix = joblib.load(INDEX_DIR / "matrix.joblib")
        self.chunks: list[Chunk] = joblib.load(INDEX_DIR / "chunks.joblib")

    def search(self, query: str, top_k: int = TOP_K) -> list[Result]:
        query_vec = self.vectorizer.transform([query])
        scores = cosine_similarity(query_vec, self.matrix)[0]
        ranked = scores.argsort()[::-1][:top_k]
        return [
            Result(score=float(scores[i]), url=self.chunks[i].url,
                   title=self.chunks[i].title, text=self.chunks[i].text)
            for i in ranked if scores[i] > 0
        ]


def _dedupe_by_url(results: list[Result]) -> list[Result]:
    seen = set()
    deduped = []
    for r in results:
        if r.url in seen:
            continue
        seen.add(r.url)
        deduped.append(r)
    return deduped


def answer_extractive(query: str, index: VSGIndex) -> str:
    results = _dedupe_by_url(index.search(query))
    if not results:
        return "I couldn't find anything relevant in the VSG docs for that question."

    lines = [f'Top matches for: "{query}"\n']
    for r in results:
        snippet = " ".join(r.text.split())[:400]
        lines.append(f"- {r.title} ({r.url})\n  {snippet}...")
    return "\n".join(lines)


def answer_with_llm(query: str, index: VSGIndex) -> str:
    """Synthesizes an answer from retrieved context using an LLM, if
    OPENAI_API_KEY is configured. Falls back to an extractive answer otherwise.
    """
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return answer_extractive(query, index)

    try:
        from openai import OpenAI
    except ImportError:
        return answer_extractive(query, index)

    results = _dedupe_by_url(index.search(query, top_k=8))
    if not results:
        return "I couldn't find anything relevant in the VSG docs for that question."

    context = "\n\n".join(f"Source: {r.title} ({r.url})\n{r.text}" for r in results)
    prompt = (
        "You are an assistant answering questions about the HPE Aruba "
        "Networking Validated Solution Guide (VSG). Use only the context "
        "below to answer the question. Cite source URLs. If the answer "
        "isn't in the context, say so.\n\n"
        f"Context:\n{context}\n\nQuestion: {query}\nAnswer:"
    )

    client = OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model=os.environ.get("VSG_LLM_MODEL", "gpt-4o-mini"),
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
    )
    return response.choices[0].message.content.strip()


def ask(query: str) -> str:
    index = VSGIndex()
    return answer_with_llm(query, index)
