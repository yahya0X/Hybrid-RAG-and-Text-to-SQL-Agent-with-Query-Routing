"""Fast API tests. The real pipeline is replaced by a fake, so these need no model and run in seconds."""
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import src.api.main as api
from src.accountant.accountant import AccountantResult
from src.librarian.chunker import Chunk
from src.librarian.search import Hit
from src.progress import listening, report
from src.router.router import RouterResult
from src.verifier.citations import ClaimCheck
from src.verifier.sql_checks import BackTranslation, SecondOpinion
from src.verifier.verify import Verification

PASSAGE = Hit(Chunk("refund-policy:3", "refund-policy.md", "Refund Policy > 2.4 Exceptions",
                    "Support may approve a refund up to 60 days after delivery when the item arrived damaged."),
              score=0.02, similarity=0.81, judge_score=9)
SQL = AccountantResult("q", "ok", sql="SELECT refund_id FROM refunds", explanation="Late refunds.",
                       columns=["refund_id"], rows=[("R-3517",), ("R-3402",)], truncated=False, elapsed_ms=3)


def fake_answer(question: str) -> RouterResult:
    report("routing")
    report("searching_documents")
    report("querying_database")
    report("writing_answer")
    return RouterResult(question, "both", "Needs the policy and the records.", "answered",
                        "R-3517 and R-3402 broke the policy [1].", [PASSAGE], SQL)


def fake_verify(r: RouterResult) -> Verification:
    report("verifying")
    return Verification(82, "high", "", {"evidence": 0.9, "citations": 1.0},
                        [ClaimCheck("R-3517 and R-3402 broke the policy.", [1], "supported", "Stated.")],
                        BackTranslation("Which refunds were late?", "match", "Same question."),
                        SecondOpinion("SELECT ...", "agree", "Same answer."), [])


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(api, "answer", fake_answer)
    monkeypatch.setattr(api, "verify", fake_verify)
    return TestClient(api.app)


def test_ask_returns_answer_sources_sql_and_checks(client):
    response = client.post("/ask", json={"question": "Which refunds broke the policy?"})
    assert response.status_code == 200
    body = response.json()
    assert body["route"] == "both" and body["status"] == "answered"
    assert body["sources"][0] == {"number": 1, "file": "refund-policy.md", "section": "Refund Policy > 2.4 Exceptions",
                                  "text": PASSAGE.chunk.text, "judge_score": 9}
    assert body["sql"]["rows"] == [["R-3517"], ["R-3402"]] and body["sql"]["row_count"] == 2
    assert body["verification"]["level"] == "high" and body["verification"]["second_query"] == "agree"
    assert body["verification"]["claims"][0]["verdict"] == "supported"
    assert body["verification"]["missing_from_answer"] == []


def test_verification_can_be_skipped(client):
    body = client.post("/ask", json={"question": "Which refunds broke the policy?", "verify": False}).json()
    assert body["verification"] is None


@pytest.mark.parametrize("question", ["", "   ", "x" * 501])
def test_bad_questions_are_rejected(client, question):
    assert client.post("/ask", json={"question": question}).status_code == 422


def test_pipeline_failure_is_a_503_not_a_crash(client, monkeypatch):
    def broken(question):
        raise ConnectionError("Ollama is not running")
    monkeypatch.setattr(api, "answer", broken)
    response = client.post("/ask", json={"question": "Anything?"})
    assert response.status_code == 503
    assert "ConnectionError" in response.json()["detail"]


def _events(text: str) -> list[tuple[str, dict]]:
    events = []
    for block in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


def test_stream_sends_each_stage_then_the_answer(client):
    with client.stream("POST", "/ask/stream", json={"question": "Which refunds broke the policy?"}) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        events = _events(response.read().decode())
    stages = [data["stage"] for kind, data in events if kind == "stage"]
    assert stages == ["routing", "searching_documents", "querying_database", "writing_answer", "verifying"]
    assert events[-1][0] == "answer" and events[-1][1]["status"] == "answered"


def test_stream_reports_a_failure_as_an_error_event(client, monkeypatch):
    def broken(question):
        raise ConnectionError("Ollama is not running")
    monkeypatch.setattr(api, "answer", broken)
    with client.stream("POST", "/ask/stream", json={"question": "Anything?"}) as response:
        events = _events(response.read().decode())
    assert events == [("error", {"message": "The answering pipeline failed (ConnectionError)."})]


def test_health_says_degraded_when_ollama_is_down(client, monkeypatch):
    def down():
        raise ConnectionError
    monkeypatch.setattr(api.ollama, "list", down)
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json()["checks"]["ollama"] is False


def test_progress_does_nothing_without_a_listener():
    report("routing")   # must not fail
    heard = []
    with listening(heard.append):
        report("routing")
    report("verifying")  # after the block: not heard
    assert heard == ["routing"]


def _app_with_ui(dist):
    """A small app with one route plus the UI, so the tests can use a made-up build folder."""
    app = FastAPI()

    @app.get("/health")
    def health():
        return {"status": "ok"}

    api.add_ui(app, dist)
    return TestClient(app)


def test_built_ui_is_served_with_cache_rules(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text('<div id="root"></div>')
    (tmp_path / "assets" / "index-abc123.js").write_text("console.log(1)")
    client = _app_with_ui(tmp_path)

    page = client.get("/")
    assert page.status_code == 200 and 'id="root"' in page.text
    assert page.headers["cache-control"] == "no-cache"
    assert "immutable" in client.get("/assets/index-abc123.js").headers["cache-control"]
    assert client.get("/health").json() == {"status": "ok"}   # API routes still come first


def test_missing_ui_says_how_to_build_it(tmp_path):
    page = _app_with_ui(tmp_path).get("/")
    assert page.status_code == 503
    assert "python -m src.serve" in page.text
