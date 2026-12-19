from dataclasses import dataclass
import re


@dataclass(frozen=True)
class TextChunk:
    text: str
    chunk_index: int
    start_char: int
    end_char: int
    start_line: int
    end_line: int


def _token_spans(text: str) -> list[tuple[int, int]]:
    """Return approximate token spans without requiring a tokenizer download.

    The regex keeps words and punctuation as separate units. For production, use
    the embedding model's tokenizer (e.g. tiktoken) and keep this fallback only
    for deterministic local fixtures.
    """
    return [(m.start(), m.end()) for m in re.finditer(r"\w+|[^\w\s]", text, re.UNICODE)]


def chunk_text(text: str, chunk_size: int = 650, overlap: int = 100) -> list[TextChunk]:
    if chunk_size <= 0 or overlap < 0 or overlap >= chunk_size:
        raise ValueError('Require chunk_size > 0 and 0 <= overlap < chunk_size')
    spans = _token_spans(text)
    if not spans:
        return []
    chunks: list[TextChunk] = []
    start_token = 0
    while start_token < len(spans):
        end_token = min(start_token + chunk_size, len(spans))
        start_char, end_char = spans[start_token][0], spans[end_token - 1][1]
        content = text[start_char:end_char].strip()
        # Calculate source line positions from the original text offsets.
        start_line = text.count('\n', 0, start_char) + 1
        end_line = text.count('\n', 0, end_char) + 1
        chunks.append(TextChunk(content, len(chunks), start_char, end_char, start_line, end_line))
        if end_token == len(spans):
            break
        start_token = end_token - overlap
    return chunks
