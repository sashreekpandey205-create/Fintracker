import faiss
import numpy as np
from langchain_huggingface import HuggingFaceEmbeddings
from .chunker import Chunk


class DenseVectorIndex:
    """Semantic vector index over filing page chunks using BGE embeddings + FAISS."""

    def __init__(
        self,
        chunks: list[Chunk],
        model_name: str = "BAAI/bge-small-en-v1.5",
        embeddings: HuggingFaceEmbeddings | None = None,
    ):
        self.chunks = chunks
        self.embeddings = embeddings or HuggingFaceEmbeddings(
            model_name=model_name,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True},
        )
        self.index: faiss.IndexFlatIP | None = None

        if self.chunks:
            texts = [f"Page {c.page_number}:\n{c.text[:4000]}" for c in self.chunks]
            vectors = np.asarray(self.embeddings.embed_documents(texts), dtype=np.float32)
            faiss.normalize_L2(vectors)
            dim = vectors.shape[1]
            self.index = faiss.IndexFlatIP(dim)
            self.index.add(vectors)

    def search(self, query: str, top_k: int = 4) -> list[tuple[Chunk, float]]:
        if not self.chunks or self.index is None:
            return []

        q_vec = np.asarray([self.embeddings.embed_query(query)], dtype=np.float32)
        faiss.normalize_L2(q_vec)
        k = min(top_k, len(self.chunks))
        scores, indices = self.index.search(q_vec, k)

        results: list[tuple[Chunk, float]] = []
        for idx, score in zip(indices[0], scores[0]):
            if idx >= 0:
                results.append((self.chunks[int(idx)], float(score)))
        return results