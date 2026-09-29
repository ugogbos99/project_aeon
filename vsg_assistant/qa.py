"""Answers questions about the VSG docs by reading the site live.

For each question, a handful of candidate pages are picked by matching the
question's keywords against the site's URL structure (from sitemap.xml),
fetched live over HTTP, and ranked with an in-memory TF-IDF index — no full
site download and no local persistence. If an OPENAI_API_KEY environment
variable is set, the retrieved passages are also sent to an LLM to
synthesize a natural-language answer with citations; otherwise the top
matching excerpts are returned directly.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from urllib.parse import urlparse

import requests
from sklearn.metrics.pairwise import cosine_similarity

from vsg_assistant.crawler import discover_urls, fetch_pages
from vsg_assistant.indexer import Chunk, build_tfidf_index, chunks_from_pages

TOP_K = 6
MAX_CANDIDATE_URLS = 20
STOPWORDS = frozenset({
    "the", "and", "for", "are", "how", "what", "does", "with", "that", "this",
    "into", "from", "your", "you", "can", "will", "should", "guide", "vsg",
})


@dataclass
class Result:
    score: float
    url: str
    title: str
    text: str


def _tokenize(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower())
            if len(t) > 2 and t not in STOPWORDS}


def _score_url(url: str, query_tokens: set[str]) -> int:
    path = urlparse(url).path.replace("-", " ").replace("_", " ").replace("/", " ")
    return len(_tokenize(path) & query_tokens)


def select_candidate_urls(urls: list[str], query: str, limit: int = MAX_CANDIDATE_URLS) -> list[str]:
    """Picks the URLs most likely to be relevant to `query` without fetching
    any page content, by matching query keywords against the URL path."""
    query_tokens = _tokenize(query)
    scored = sorted(urls, key=lambda u: _score_url(u, query_tokens), reverse=True)
    matched = [u for u in scored if _score_url(u, query_tokens) > 0][:limit]
    if len(matched) < limit:
        # Pad with other pages so there's still some context for vague questions.
        matched += [u for u in scored if u not in matched][: limit - len(matched)]
    return matched


class OnlineVSGIndex:
    """Discovers page URLs once (cheap: URLs only, no content) and fetches
    only the pages relevant to each question, on demand."""

    def __init__(self) -> None:
        self.session = requests.Session()
        self.urls = discover_urls(self.session)
        print(f"Discovered {len(self.urls)} VSG page URLs")

    def search(self, query: str, top_k: int = TOP_K) -> list[Result]:
        candidate_urls = select_candidate_urls(self.urls, query)
        pages = fetch_pages(self.session, candidate_urls)
        chunks: list[Chunk] = chunks_from_pages(pages)
        if not chunks:
            return []

        vectorizer, matrix = build_tfidf_index(chunks)
        query_vec = vectorizer.transform([query])
        scores = cosine_similarity(query_vec, matrix)[0]
        ranked = scores.argsort()[::-1][:top_k]
        return [
            Result(score=float(scores[i]), url=chunks[i].url,
                   title=chunks[i].title, text=chunks[i].text)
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


def answer_extractive(query: str, index: OnlineVSGIndex) -> str:
    results = _dedupe_by_url(index.search(query))
    if not results:
        return "I couldn't find anything relevant in the VSG docs for that question."

    lines = [f'Top matches for: "{query}"\n']
    for r in results:
        snippet = " ".join(r.text.split())[:400]
        lines.append(f"- {r.title} ({r.url})\n  {snippet}...")
    return "\n".join(lines)


def answer_with_llm(query: str, index: OnlineVSGIndex) -> str:
    """Synthesizes an answer from retrieved context using an LLM, if
    OPENAI_API_KEY is configured. Falls back to an extractive answer otherwise.
    """
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return answer_extractive(query, index)

    try:
        from openai import OpenAI  # type: ignore[import-not-found]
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


def ask(query: str, index: OnlineVSGIndex | None = None) -> str:
    index = index or OnlineVSGIndex()
    return answer_with_llm(query, index)
