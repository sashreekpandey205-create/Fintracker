from ai_engine.rag.chunker import split_into_pages
from ai_engine.rag.bm25_search import BM25Index

FAKE = """--- PAGE 1 ---
Company overview and directors report.
--- PAGE 2 ---
Total Revenue from operations 4,210 crore. Net profit 512 crore.
--- PAGE 3 ---
Trade receivables 880 crore. Borrowings 1,500 crore."""


def test_pages_split_correctly():
    chunks = split_into_pages(FAKE)
    assert [c.page_number for c in chunks] == [1, 2, 3]


def test_search_finds_right_page():
    index = BM25Index(split_into_pages(FAKE))
    best_chunk, _ = index.search("total revenue", top_k=1)[0]
    assert best_chunk.page_number == 2