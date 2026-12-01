import re
from dataclasses import dataclass
from pathlib import Path

HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
MAX_CHARS = 1000   # longest passage allowed
MIN_CHARS = 30     # skip tiny fragments like "Last updated: March 2026"


@dataclass
class Chunk:
    chunk_id: str     # e.g. "refund-policy:3"
    source: str       # file name
    section: str      # "Refund Policy > 2. Refunds > 2.4 Exceptions"
    text: str         # the passage itself

    @property
    def search_text(self) -> str:
        # What we index: the heading path plus the text.
        return f"{self.section}\n{self.text}"


def _pack(text: str) -> list[str]:
    """Group paragraphs into pieces of at most MAX_CHARS."""
    pieces, current = [], ""
    for para in text.split("\n\n"):
        if current and len(current) + len(para) > MAX_CHARS:
            pieces.append(current.strip())
            current = ""
        current += para + "\n\n"
    if current.strip():
        pieces.append(current.strip())
    return pieces


def split_markdown(path: Path) -> list[Chunk]:
    stack: list[tuple[int, str]] = []   # headings we are currently inside
    body: list[str] = []
    chunks: list[Chunk] = []

    def flush() -> None:
        text = "\n".join(body).strip()
        body.clear()
        if len(text) < MIN_CHARS:
            return
        section = " > ".join(title for _, title in stack)
        for piece in _pack(text):
            chunks.append(Chunk(f"{path.stem}:{len(chunks)}", path.name, section, piece))

    for line in path.read_text(encoding="utf-8").splitlines():
        match = HEADING.match(line)
        if match:
            flush()                                   # close the previous section
            level, title = len(match.group(1)), match.group(2).strip()
            while stack and stack[-1][0] >= level:    # leave finished sections
                stack.pop()
            stack.append((level, title))
        else:
            body.append(line)
    flush()
    return chunks


def load_chunks(docs_dir: Path) -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in sorted(docs_dir.glob("*.md")):
        chunks.extend(split_markdown(path))
    return chunks
