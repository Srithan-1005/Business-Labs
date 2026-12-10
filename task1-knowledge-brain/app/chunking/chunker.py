from dataclasses import dataclass
from typing import List, Optional


@dataclass
class TextChunk:
    chunk_index: int
    heading: Optional[str]
    content: str
    token_count: int
    has_image_context: bool = False


def chunk_markdown(
    content_markdown: str,
    title: str,
    max_chars: int = 1200,
    overlap_chars: int = 150,
) -> List[TextChunk]:
    """Split article markdown by headings first, then paragraph boundaries, preserving context."""
    sections: list[tuple[Optional[str], list[str]]] = []
    current_heading: Optional[str] = title
    current_lines: list[str] = []

    for line in content_markdown.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            if current_lines:
                sections.append((current_heading, current_lines))
                current_lines = []
            current_heading = stripped.lstrip("#").strip() or title
        else:
            if stripped:
                current_lines.append(stripped)

    if current_lines:
        sections.append((current_heading, current_lines))

    chunks: List[TextChunk] = []
    idx = 0

    for heading, lines in sections:
        buffer = ""
        for line in lines:
            candidate = f"{buffer}\n{line}".strip() if buffer else line
            if len(candidate) <= max_chars:
                buffer = candidate
            else:
                if buffer:
                    chunks.append(
                        TextChunk(
                            chunk_index=idx,
                            heading=heading,
                            content=buffer,
                            token_count=max(1, len(buffer.split())),
                            has_image_context="[Screenshot" in buffer,
                        )
                    )
                    idx += 1
                    overlap = buffer[-overlap_chars:] if len(buffer) > overlap_chars else ""
                    buffer = f"{overlap}\n{line}".strip() if overlap else line
                else:
                    # Single very long line
                    for start in range(0, len(line), max_chars):
                        part = line[start : start + max_chars]
                        chunks.append(
                            TextChunk(
                                chunk_index=idx,
                                heading=heading,
                                content=part,
                                token_count=max(1, len(part.split())),
                                has_image_context="[Screenshot" in part,
                            )
                        )
                        idx += 1
                    buffer = ""

        if buffer:
            chunks.append(
                TextChunk(
                    chunk_index=idx,
                    heading=heading,
                    content=buffer,
                    token_count=max(1, len(buffer.split())),
                    has_image_context="[Screenshot" in buffer,
                )
            )
            idx += 1

    return chunks
