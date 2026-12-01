import re
from dataclasses import dataclass
from typing import Literal

import ollama
from pydantic import BaseModel

from src.config import load_config
from src.librarian.search import Hit

CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")      # [1]  [2, 3]
SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?!\[)")        # split after . ! ? unless a citation follows
DATABASE_CLAIM = re.compile(r"according to the database|the database (shows|says)|query result", re.IGNORECASE)
POINTS = {"supported": 1.0, "partial": 0.5, "unsupported": 0.0, "missing_passage": 0.0}

SYSTEM = """You check whether a claim is backed by source text.

- supported: every fact in the claim is stated in the source or follows directly from it.
- partial: some facts in the claim are in the source, others are not.
- unsupported: the source does not state the claim, or contradicts it.

Judge only against the source text, not your own knowledge. Give a one-sentence reason. Reply with JSON."""


class Verdict(BaseModel):
    verdict: Literal["supported", "partial", "unsupported"]
    reason: str


@dataclass
class ClaimCheck:
    claim: str
    cited: list[int]           # passage numbers the claim points to ([] = no citation)
    verdict: str               # "supported", "partial", "unsupported" or "missing_passage"
    reason: str


def split_claims(answer: str) -> list[str]:
    return [s.strip() for s in SENTENCE_END.split(answer) if s.strip()]


def _judge(claim: str, source: str) -> Verdict:
    response = ollama.chat(
        model=load_config()["llm"]["model"],
        format=Verdict.model_json_schema(),
        options={"temperature": 0, "num_predict": 200},
        messages=[
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Source:\n{source}\n\nClaim: {claim}"},
        ],
    )
    return Verdict.model_validate_json(response["message"]["content"])


def has_citations(answer: str) -> bool:
    return bool(CITATION.search(answer))


def check_citations(answer: str, passages: list[Hit], has_database: bool) -> list[ClaimCheck]:
    checks = []
    for sentence in split_claims(answer):
        cited = [int(n) for group in CITATION.findall(sentence) for n in group.split(",")]
        claim = CITATION.sub("", sentence).strip()
        if has_database and not cited and DATABASE_CLAIM.search(claim):
            continue                                      # database facts are checked by the SQL checks
        if not claim:
            continue

        missing = [n for n in cited if not 1 <= n <= len(passages)]
        if missing:
            checks.append(ClaimCheck(claim, cited, "missing_passage", f"Passage {missing[0]} does not exist."))
            continue

        # A cited claim is checked against its passages; an uncited one against all of them.
        sources = [passages[n - 1] for n in cited] if cited else passages
        if not sources:
            continue
        text = "\n\n".join(f"{h.chunk.section}\n{h.chunk.text}" for h in sources)
        try:
            verdict = _judge(claim, text)
            checks.append(ClaimCheck(claim, cited, verdict.verdict, verdict.reason))
        except Exception as error:
            checks.append(ClaimCheck(claim, cited, "unsupported", f"Check failed ({type(error).__name__})."))
    return checks


def citation_score(checks: list[ClaimCheck]) -> float | None:
    """Share of claims backed by their sources, 0 to 1 (None when there was nothing to check)."""
    if not checks:
        return None
    return sum(POINTS[c.verdict] for c in checks) / len(checks)
