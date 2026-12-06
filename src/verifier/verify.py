import sys
from dataclasses import dataclass, field

from src.config import load_config
from src.progress import report
from src.router.router import RouterResult, answer
from src.verifier.citations import ClaimCheck, check_citations, citation_score, has_citations
from src.verifier.rows_check import check_rows
from src.verifier.sql_checks import BackTranslation, SecondOpinion, back_translate, sanity_issues, second_opinion

MATCH_POINTS = {"match": 1.0, "partial": 0.5, "mismatch": 0.0, "failed": 0.5}
AGREE_POINTS = {"agree": 1.0, "disagree": 0.0, "failed": 0.5}
SANITY_PENALTY = 0.2   # taken off the database score for each sanity issue

LOW_WARNING = "Low confidence: the checks below found problems, so treat this answer as unverified."


@dataclass
class Verification:
    score: int | None                 # 0 to 100, None when there was nothing to verify
    level: str                        # "high", "medium", "low" or "n/a"
    warning: str = ""
    breakdown: dict[str, float] = field(default_factory=dict)
    claims: list[ClaimCheck] = field(default_factory=list)
    back_translation: BackTranslation | None = None
    second: SecondOpinion | None = None
    sanity: list[str] = field(default_factory=list)
    missing_from_answer: list[str] = field(default_factory=list)   # query values the answer left out


def _document_score(r: RouterResult, claims: list[ClaimCheck], breakdown: dict) -> float:
    evidence = max((h.judge_score or 0) for h in r.passages) / 10
    cited = citation_score(claims)
    breakdown["evidence"] = evidence
    if cited is None:
        return evidence
    breakdown["citations"] = cited
    return 0.4 * evidence + 0.6 * cited


def _database_score(bt: BackTranslation, second: SecondOpinion, sanity: list[str], breakdown: dict) -> float:
    breakdown["sql_matches_question"] = MATCH_POINTS[bt.verdict]
    breakdown["second_query_agrees"] = AGREE_POINTS[second.verdict]
    breakdown["sanity_issues"] = len(sanity)
    score = 0.5 * MATCH_POINTS[bt.verdict] + 0.5 * AGREE_POINTS[second.verdict]
    return max(0.0, score - SANITY_PENALTY * len(sanity))


def verify(r: RouterResult) -> Verification:
    if r.status != "answered":
        return Verification(None, "n/a")   # refusals and "not found" make no claims to check
    report("verifying")

    breakdown: dict[str, float] = {}
    parts: list[float] = []
    claims, bt, second, sanity, rows = [], None, None, [], None

    has_database = r.sql_result is not None
    if r.passages:
        claims = check_citations(r.answer, r.passages, has_database)
        parts.append(_document_score(r, claims, breakdown))
    elif has_citations(r.answer):
        # citation numbers with no passages behind them: every one is a made-up source
        claims = check_citations(r.answer, [], has_database)
        breakdown["citations"] = citation_score(claims)
        parts.append(breakdown["citations"])

    if r.sql_result is not None:
        notes = "\n\n".join(f"{h.chunk.section}\n{h.chunk.text}" for h in r.passages) or None
        bt = back_translate(r.question, r.sql_result.sql)
        second = second_opinion(r.question, r.sql_result, notes)
        sanity = sanity_issues(r.sql_result)
        parts.append(_database_score(bt, second, sanity, breakdown))
        s = r.sql_result
        rows = check_rows(r.answer, s.rows, s.truncated)
        if rows.coverage is not None:
            breakdown["answer_matches_rows"] = round(rows.coverage, 2)

    score = round(100 * sum(parts) / len(parts))
    cfg = load_config()["confidence"]
    if second and second.verdict == "disagree":
        score = min(score, cfg["medium"] - 1)   # two queries, two answers: the number itself is in doubt
    if rows and rows.missing:
        # the answer left part of the result out: never "high". Left all of it out: "low".
        ceiling = cfg["medium"] - 1 if rows.coverage == 0 else cfg["high"] - 1
        score = min(score, ceiling)
    level = "high" if score >= cfg["high"] else "medium" if score >= cfg["medium"] else "low"
    missing = rows.missing if rows else []
    return Verification(score, level, LOW_WARNING if level == "low" else "", breakdown, claims, bt, second, sanity,
                        missing)


def _show(r: RouterResult, v: Verification) -> None:
    print(f"[{r.route} | {r.status} | confidence {v.level}" + (f" {v.score}/100]" if v.score is not None else "]"))
    print(r.question + "\n")
    if v.warning:
        print(v.warning + "\n")
    print(r.answer)
    for i, h in enumerate(r.passages, start=1):
        print(f"  [{i}] {h.chunk.source} | {h.chunk.section} (judge {h.judge_score}/10)")
    if r.sql_result and r.sql_result.sql:
        print("\nSQL:\n" + r.sql_result.sql.strip())
    if v.breakdown:
        print("\nChecks: " + ", ".join(f"{k}={v:g}" for k, v in v.breakdown.items()))
    for c in v.claims:
        print(f"  claim {c.cited or 'uncited'} {c.verdict}: {c.claim[:70]}")
    if v.back_translation:
        print(f"  SQL read back as: {v.back_translation.described_as}")
        print(f"    -> {v.back_translation.verdict}: {v.back_translation.reason}")
    if v.second:
        print(f"  Second query: {v.second.verdict}. {v.second.reason}")
    for issue in v.sanity:
        print(f"  Sanity: {issue}")
    if v.missing_from_answer:
        print(f"  In the query result but not in the answer: {', '.join(v.missing_from_answer)}")


if __name__ == "__main__":
    result = answer(" ".join(sys.argv[1:]))
    _show(result, verify(result))
