import sys
from dataclasses import dataclass, field
from functools import lru_cache

from src.accountant.accountant import AccountantResult, ask
from src.config import load_config
from src.progress import report
from src.librarian.search import Hit, Librarian
from src.router.classify import Route, classify, is_change_request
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
    report("searching_documents")
    min_score = load_config()["confidence"]["min_judge_score"]
    return [h for h in _librarian().search(query) if (h.judge_score or 0) >= min_score]


def _route(question: str) -> Route:
    """Ask the Router twice; if both replies are unusable, check both sources."""
    for _ in range(2):
        try:
            return classify(question)
        except Exception:
            continue
    return Route(route="both", reason="The routing reply was unusable twice, so both sources are checked.",
                 doc_query=question)


def _notes(passages: list[Hit]) -> str | None:
    return "\n\n".join(f"{h.chunk.section}\n{h.chunk.text}" for h in passages[:POLICY_PASSAGES]) or None


def _from_documents(question: str, reason: str, passages: list[Hit]) -> RouterResult:
    used = passages[:ANSWER_PASSAGES]
    return RouterResult(question, "documents", reason, "answered", write_answer(question, used, None), used)


def _from_database(question: str, route: str, reason: str, passages: list[Hit], result: AccountantResult) -> RouterResult:
    if result.status != "ok":
        status = result.status if result.status in ("needs_clarification", "blocked") else "error"
        return RouterResult(question, route, reason, status, result.message, passages, result)
    used = passages[:POLICY_PASSAGES]
    return RouterResult(question, route, reason, "answered", write_answer(question, used, result), used, result)


def _before_giving_up(question: str, reason: str) -> RouterResult:
    """Before calling a question out of scope, check the documents and then the database."""
    passages = _find_passages(question)
    if passages:
        return _from_documents(question, reason + " Checked anyway: the documents answer it.", passages)
    result = ask(question)
    if result.status in ("ok", "blocked"):
        return _from_database(question, "database", reason + " Checked anyway: the database answers it.", [], result)
    return RouterResult(question, "none", reason, "not_found", OUT_OF_SCOPE)


def answer(question: str) -> RouterResult:
    if is_change_request(question):
        return RouterResult(question, "change", "The request asks to change data.", "refused", READ_ONLY)

    report("routing")
    route = _route(question)

    if route.route == "none":
        return _before_giving_up(question, route.reason)

    if route.route == "documents":
        passages = _find_passages(route.doc_query)
        if not passages:
            return RouterResult(question, "documents", route.reason, "not_found", NOT_IN_DOCS)
        return _from_documents(question, route.reason, passages)

    # database or both: the database stores records, never rules, so always look for a rule that applies.
    # The judge is asked about the rule, not the count: a policy passage never answers "how many".
    rule_query = f"What company rule, threshold or definition applies to: {route.doc_query or question}"
    passages = _find_passages(rule_query)
    used_route = "both" if passages else "database"
    result = ask(question, _notes(passages))
    if result.status == "needs_clarification" and passages:
        # the records cannot answer it, but the documents can (for example a price that is only in a guide)
        return _from_documents(question, route.reason + " The records cannot answer this; the documents can.", passages)
    return _from_database(question, used_route, route.reason, passages, result)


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
