import sys
from dataclasses import dataclass, field
from functools import lru_cache

from src.accountant.accountant import AccountantResult, ask
from src.config import load_config
from src.librarian.search import Hit, Librarian
from src.router.classify import classify, is_change_request
from src.router.compose import write_answer

POLICY_PASSAGES = 2   # passages handed to the Accountant on "both" questions
ANSWER_PASSAGES = 3   # passages handed to the answer writer

READ_ONLY = ("I can only read Brightcart's data, not change it. "
             "I can show you the records instead, for example \"Which orders are from last year?\"")
OUT_OF_SCOPE = "This question is outside what Brightcart's documents and database cover."
NOT_IN_DOCS = "I couldn't find this in the company documents."


@dataclass
class RouterResult:
    question: str
    route: str                 # "documents", "database", "both", "none" or "change"
    reason: str
    status: str                # "answered", "not_found", "refused", "needs_clarification", "blocked" or "error"
    answer: str
    passages: list[Hit] = field(default_factory=list)
    sql_result: AccountantResult | None = None


@lru_cache(maxsize=1)
def _librarian() -> Librarian:
    return Librarian()   # loads the index once, then reuses it


def _find_passages(query: str) -> list[Hit]:
    """Search the documents and keep only passages the judge says answer the question."""
    min_score = load_config()["confidence"]["min_judge_score"]
    return [h for h in _librarian().search(query) if (h.judge_score or 0) >= min_score]


def answer(question: str) -> RouterResult:
    if is_change_request(question):
        return RouterResult(question, "change", "The request asks to change data.", "refused", READ_ONLY)

    try:
        route = classify(question)
    except Exception as error:
        return RouterResult(question, "none", "", "error", f"Routing failed ({type(error).__name__}).")

    if route.route == "none":
        return RouterResult(question, "none", route.reason, "not_found", OUT_OF_SCOPE)

    passages = _find_passages(route.doc_query) if route.route in ("documents", "both") else []

    if route.route == "documents":
        if not passages:
            return RouterResult(question, "documents", route.reason, "not_found", NOT_IN_DOCS)
        text = write_answer(question, passages[:ANSWER_PASSAGES], None)
        return RouterResult(question, "documents", route.reason, "answered", text, passages[:ANSWER_PASSAGES])

    # database or both: the Accountant runs, with the policy text when there is one
    notes = "\n\n".join(f"{h.chunk.section}\n{h.chunk.text}" for h in passages[:POLICY_PASSAGES]) or None
    result = ask(question, notes)
    if result.status != "ok":
        status = result.status if result.status in ("needs_clarification", "blocked") else "error"
        return RouterResult(question, route.route, route.reason, status, result.message, passages, result)

    used = passages[:POLICY_PASSAGES]
    text = write_answer(question, used, result)
    return RouterResult(question, route.route, route.reason, "answered", text, used, result)


def _show(r: RouterResult) -> None:
    print(f"[{r.route} | {r.status}] {r.question}")
    if r.reason:
        print(f"Why: {r.reason}")
    print("\n" + r.answer)
    for i, h in enumerate(r.passages, start=1):
        print(f"  [{i}] {h.chunk.source} | {h.chunk.section} (judge {h.judge_score}/10)")
    if r.sql_result and r.sql_result.sql:
        print("\nSQL:\n" + r.sql_result.sql.strip())


if __name__ == "__main__":
    _show(answer(" ".join(sys.argv[1:])))
