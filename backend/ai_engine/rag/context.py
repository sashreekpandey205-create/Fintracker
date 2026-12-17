import re

from .chunker import Chunk

MAX_TOTAL_CONTEXT_CHARS = 10_000
MAX_CHUNK_CHARS = 2_500

_BOILERPLATE_LINE = re.compile(
    r"digitally\s+signed\s+by|chief executive officer|company secretary|\bdin\s*:|\.{3,}\s*\d+\s*$",
    re.IGNORECASE,
)


def is_boilerplate_chunk(chunk: Chunk) -> bool:
    lines = [line.strip() for line in chunk.text.splitlines() if line.strip()]
    if not lines:
        return True
    boilerplate_lines = sum(bool(_BOILERPLATE_LINE.search(line)) for line in lines)
    return boilerplate_lines / len(lines) > 0.5


def format_context(
    chunks: list[Chunk],
    max_total: int = MAX_TOTAL_CONTEXT_CHARS,
) -> str:
    parts: list[str] = []
    used = 0
    for chunk in chunks:
        text = chunk.text.strip()[:MAX_CHUNK_CHARS]
        if not text:
            continue
        block = f"--- PAGE {chunk.page_number} ---\n{text}"
        separator = "\n\n" if parts else ""
        if used + len(separator) + len(block) > max_total:
            break
        parts.append(block)
        used += len(separator) + len(block)
    return "\n\n".join(parts)
