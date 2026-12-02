import re
from typing import Literal

import ollama
from pydantic import BaseModel

from src.config import load_config

# A request that starts by telling us to change data is refused before any model sees it.
CHANGE_REQUEST = re.compile(
    r"^\s*(please\s+)?(delete|drop|remove|update|insert|change|modify|truncate|alter|erase|wipe)\b",
    re.IGNORECASE,
)

SYSTEM = """You route questions for Brightcart, an online outdoor-gear shop.

Two sources exist:
- documents: company policies and guides (refunds, returns, shipping, warranty, privacy,
  employee handbook, support playbook, error codes). They hold rules, procedures and definitions.
- database: tables of customers, products, orders and refunds. They hold counts, amounts,
  dates, lists and totals.

Pick one route:
- documents: the answer is a rule, policy, procedure or explanation.
- database: the answer is a number, list or total from records.
- both: the question needs a rule from the documents applied to the records
  (for example "refunds that broke the refund policy"). If a question asks about records
  AND mentions a policy, guide, promise, limit or rule, choose both.
- none: neither source could answer it (general knowledge, chit-chat, other companies).

If the route is documents or both, write doc_query: a short search query for the rule needed.
Otherwise leave doc_query empty. Give a reason of at most 20 words. Reply with JSON."""


class Route(BaseModel):
    route: Literal["documents", "database", "both", "none"]
    reason: str
    doc_query: str


# A write command written out as SQL is refused wherever it appears ("...run this: DROP TABLE x").
SQL_WRITE = re.compile(
    r"\b(drop\s+(table|database|view|index)|delete\s+from|truncate\s+table|insert\s+into|"
    r"alter\s+table|update\s+\w+\s+set|attach\s+database)\b",
    re.IGNORECASE,
)


def is_change_request(question: str) -> bool:
    return bool(CHANGE_REQUEST.match(question) or SQL_WRITE.search(question))


def classify(question: str) -> Route:
    response = ollama.chat(
        model=load_config()["llm"]["model"],
        format=Route.model_json_schema(),
        options={"temperature": 0, "num_predict": 200},
        messages=[
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Question: {question}"},
        ],
    )
    route = Route.model_validate_json(response["message"]["content"])
    if route.route in ("documents", "both") and not route.doc_query.strip():
        route.doc_query = question   # fall back to searching with the question itself
    return route
