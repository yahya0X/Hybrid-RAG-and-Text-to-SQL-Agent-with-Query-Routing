import ollama

from src.accountant.accountant import AccountantResult
from src.config import load_config
from src.librarian.search import Hit

MAX_ROWS_SHOWN = 20   # rows the writer sees; the full result still goes to the user

SYSTEM = """You answer questions for Brightcart staff using only the material provided.

Rules:
- Use only facts from the passages and the query result. Never add outside knowledge.
- After each fact taken from a passage, cite it as [1], [2] using the passage numbers.
  Only use numbers of passages that were given. If no passages were given, use no numbers.
- Facts from the query result get no number. Say "according to the database" instead.
- If the material does not answer the question, say so plainly.
- Answer in at most four sentences."""


def _passages_text(passages: list[Hit]) -> str:
    return "\n\n".join(
        f"[{i}] {h.chunk.source} | {h.chunk.section}\n{h.chunk.text}" for i, h in enumerate(passages, start=1)
    )


def _result_text(result: AccountantResult) -> str:
    lines = [" | ".join(result.columns)]
    lines += [" | ".join(str(v) for v in row) for row in result.rows[:MAX_ROWS_SHOWN]]
    total = f"{len(result.rows)}+ (cut at the row limit)" if result.truncated else str(len(result.rows))
    if len(result.rows) > MAX_ROWS_SHOWN:
        lines.append(f"... showing {MAX_ROWS_SHOWN} of {total} rows")
    return f"SQL:\n{result.sql.strip()}\n\nResult ({total} rows):\n" + "\n".join(lines)


def write_answer(question: str, passages: list[Hit], result: AccountantResult | None) -> str:
    parts = [f"Question: {question}"]
    if passages:
        parts.append("PASSAGES\n" + _passages_text(passages))
    if result is not None:
        parts.append("QUERY RESULT\n" + _result_text(result))
    response = ollama.chat(
        model=load_config()["llm"]["model"],
        options={"temperature": 0, "num_predict": 400},
        messages=[
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": "\n\n".join(parts)},
        ],
    )
    return response["message"]["content"].strip()
