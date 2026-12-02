import ollama

from src.accountant.accountant import AccountantResult
from src.config import load_config
from src.progress import report
from src.librarian.search import Hit

MAX_ROWS_SHOWN = 20   # rows the writer sees; the full result still goes to the user

BASE = """You answer questions for Brightcart staff using only the material provided.

Rules:
- Never add outside knowledge.
- If the material does not answer the question, say so plainly.
- Answer in at most four sentences."""

PASSAGE_RULE = "- After each fact taken from a passage, cite it as [1], [2] using the passage numbers given."
NO_PASSAGE_RULE = "- No passages were given, so write no [numbers]."
RESULT_RULE = "- Facts from the query result get no number. Say \"according to the database\" instead."
NO_RESULT_RULE = "- There is no database result, so never mention the database."


def _system(has_passages: bool, has_result: bool) -> str:
    rules = [PASSAGE_RULE if has_passages else NO_PASSAGE_RULE,
             RESULT_RULE if has_result else NO_RESULT_RULE]
    return BASE + "\n" + "\n".join(rules)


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
    report("writing_answer")
    parts = [f"Question: {question}"]
    if passages:
        parts.append("PASSAGES\n" + _passages_text(passages))
    if result is not None:
        parts.append("QUERY RESULT\n" + _result_text(result))
    response = ollama.chat(
        model=load_config()["llm"]["model"],
        options={"temperature": 0, "num_predict": 400},
        messages=[
            {"role": "system", "content": _system(bool(passages), result is not None)},
            {"role": "user", "content": "\n\n".join(parts)},
        ],
    )
    return response["message"]["content"].strip()
