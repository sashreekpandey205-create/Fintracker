from collections import defaultdict
from typing import Protocol
from .bm25_search import BM25Index
from .chunker import Chunk


class DenseSearcher(Protocol):
    def search(self, query: str, top_k: int = 5) -> list[tuple[Chunk, float]]: ...


class HybridRetriever:
    """Combines BM25 keyword search and optional dense search via Reciprocal Rank Fusion."""

    def __init__(self, chunks: list[Chunk], dense_index: DenseSearcher | None = None):
        self.chunks = chunks
        self.bm25_index = BM25Index(chunks)
        self.dense_index = dense_index

    def search(self, query: str, top_k: int = 4, rrf_k: int = 60) -> list[Chunk]:
        if not self.chunks:
            return []

        pool_size = min(len(self.chunks), max(top_k * 2, 6))
        bm25_hits = self.bm25_index.search(query, top_k=pool_size)

        if self.dense_index is None:
            return [chunk for chunk, _ in bm25_hits[:top_k]]

        dense_hits = self.dense_index.search(query, top_k=pool_size)
        scores: dict[int, float] = defaultdict(float)
        by_page: dict[int, Chunk] = {}

        for rank, (chunk, _) in enumerate(bm25_hits, start=1):
            scores[chunk.page_number] += 1.0 / (rrf_k + rank)
            by_page[chunk.page_number] = chunk

        for rank, (chunk, _) in enumerate(dense_hits, start=1):
            scores[chunk.page_number] += 1.0 / (rrf_k + rank)
            by_page[chunk.page_number] = chunk

        ranked_pages = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        return [by_page[page] for page, _ in ranked_pages[:top_k]]