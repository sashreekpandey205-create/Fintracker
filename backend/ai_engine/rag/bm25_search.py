import re
from rank_bm25 import BM25Okapi
from .chunker import Chunk


def tokenize(text: str) -> list[str]:
    text = text.lower()
    text = re.sub(r"(?<=\d),(?=\d)", "", text)  # "4,210" -> "4210"
    return re.findall(r"[a-z0-9.]+", text)


class BM25Index:
    def __init__(self, chunks: list[Chunk]):
        self.chunks = chunks
        self.bm25 = BM25Okapi([tokenize(c.text) for c in chunks])

    def search(self, query: str, top_k: int = 3) -> list[tuple[Chunk, float]]:
        scores = self.bm25.get_scores(tokenize(query))
        ranked = sorted(zip(self.chunks, scores), key=lambda x: x[1], reverse=True)
        return ranked[:top_k]