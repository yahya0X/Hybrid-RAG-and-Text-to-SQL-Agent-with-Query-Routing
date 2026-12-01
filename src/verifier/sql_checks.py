import re
from dataclasses import dataclass
from typing import Literal

import ollama
from pydantic import BaseModel

from src.accountant.accountant import AccountantResult
from src.accountant.execute import run_query
from src.accountant.generate import generate_sql
from src.accountant.guardrails import check_sql
from src.config import load_config

DESCRIBE = """You explain SQL queries to business people. Write the one business question this
query answers, in one plain-English sentence. Include every filter, date range, condition and
grouping the query applies, and nothing it does not apply. Reply with JSON."""

COMPARE = """You compare two business questions. Question A is what a person asked.
Question B is what a database query actually answered.

- match: answering B fully answers A.
- partial: B overlaps A but adds, drops or changes a filter, date range or definition.
- mismatch: B answers a different question.

Give a one-sentence reason. Reply with JSON."""

SECOND_OPINION = ("Write this query from scratch, as if for the first time. Answer exactly what the "
                  "question asks: add no filter it does not ask for and drop none that it does.")
SUSPICIOUS_NAME = re.compile(r"count|total|amount|sum|revenue|price|qty|quantity", re.IGNORECASE)


class Description(BaseModel):
    question: str


class Comparison(BaseModel):
    verdict: Literal["match", "partial", "mismatch"]
    reason: str


@dataclass
class BackTranslation:
    described_as: str      # what the SQL actually asks, in plain English
    verdict: str           # "match", "partial", "mismatch" or "failed"
    reason: str


@dataclass
class SecondOpinion:
    sql: str
    verdict: str           # "agree", "disagree" or "failed"
    reason: str


def _chat(system: str, user: str, schema: type[BaseModel]) -> BaseModel:
    response = ollama.chat(
        model=load_config()["llm"]["model"],
        format=schema.model_json_schema(),
        options={"temperature": 0, "num_predict": 250},
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
    )
    return schema.model_validate_json(response["message"]["content"])


def back_translate(question: str, sql: str) -> BackTranslation:
    """Read the SQL back as a question (without seeing the original), then compare the two."""
    try:
        described = _chat(DESCRIBE, f"SQL:\n{sql}", Description).question
        result = _chat(COMPARE, f"Question A: {question}\nQuestion B: {described}", Comparison)
        return BackTranslation(described, result.verdict, result.reason)
    except Exception as error:
        return BackTranslation("", "failed", f"Check failed ({type(error).__name__}).")


def _normalise(rows: list[tuple]) -> list[tuple]:
    def value(v):
        return round(v, 2) if isinstance(v, float) else v
    return sorted((tuple(value(v) for v in row) for row in rows), key=repr)


def _same_answer(first: AccountantResult, columns: list[str], rows: list[tuple]) -> bool:
    if _normalise(first.rows) == _normalise(rows):
        return True
    # one query listed the rows, the other counted them: same answer in a different shape
    for listed, counted in ((first.rows, rows), (rows, first.rows)):
        if len(counted) == 1 and len(counted[0]) == 1 and counted[0][0] == len(listed):
            return True
    # the same rows with an extra or missing column: compare the columns both have
    shared = [c for c in first.columns if c in columns]
    if shared and len(first.rows) == len(rows):
        pick_a = [first.columns.index(c) for c in shared]
        pick_b = [columns.index(c) for c in shared]
        a = [tuple(r[i] for i in pick_a) for r in first.rows]
        b = [tuple(r[i] for i in pick_b) for r in rows]
        return _normalise(a) == _normalise(b)
    return False


def second_opinion(question: str, first: AccountantResult, notes: str | None) -> SecondOpinion:
    """Write the query again, separately, run it, and see if both give the same answer."""
    try:
        sql = generate_sql(question, notes=notes, hint=SECOND_OPINION).sql
        if not sql.strip():
            return SecondOpinion("", "failed", "The second attempt wrote no query.")
        guard = check_sql(sql)
        if not guard.ok:
            return SecondOpinion(sql, "failed", f"The second query was blocked: {guard.reason}")
        result = run_query(sql, load_config()["safety"]["max_rows"])
    except Exception as error:
        return SecondOpinion("", "failed", f"Second query failed ({type(error).__name__}).")

    if _same_answer(first, result.columns, result.rows):
        return SecondOpinion(sql, "agree", "An independently written query gave the same answer.")
    preview = result.rows[:3]
    return SecondOpinion(sql, "disagree", f"An independently written query gave a different answer: {preview}")


def sanity_issues(result: AccountantResult) -> list[str]:
    """Cheap checks that catch results that cannot be right."""
    issues = []
    if not result.rows:
        issues.append("The query returned no rows.")
    elif all(v is None for row in result.rows for v in row):
        issues.append("Every value in the result is empty (NULL).")
    if result.truncated:
        issues.append("The result was cut at the row limit, so totals over it would be incomplete.")
    for i, column in enumerate(result.columns):
        if SUSPICIOUS_NAME.search(column):
            if any(isinstance(row[i], (int, float)) and row[i] < 0 for row in result.rows):
                issues.append(f"Column {column} has negative values.")
    return issues
