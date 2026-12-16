import re
from dataclasses import dataclass

PAGE_MARKER = re.compile(r"---\s*PAGE\s+(\d+)\s*---", re.IGNORECASE)


@dataclass
class Chunk:
    page_number: int
    text: str


def split_into_pages(filing_text: str) -> list[Chunk]:
    """Turn '--- PAGE 3 --- text ...' into one Chunk per page."""
    parts = PAGE_MARKER.split(filing_text)
    # parts looks like: [before, "1", text1, "2", text2, ...]
    chunks = []
    for i in range(1, len(parts) - 1, 2):
        text = parts[i + 1].strip()
        if text:
            chunks.append(Chunk(page_number=int(parts[i]), text=text))
    return chunks