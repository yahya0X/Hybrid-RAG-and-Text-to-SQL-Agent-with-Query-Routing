# Hybrid RAG and Text-to-SQL Agent with Query Routing

[![tests](https://github.com/yahya0X/Hybrid-RAG-and-Text-to-SQL-Agent-with-Query-Routing/actions/workflows/tests.yml/badge.svg)](https://github.com/yahya0X/Hybrid-RAG-and-Text-to-SQL-Agent-with-Query-Routing/actions/workflows/tests.yml)

An AI assistant that answers business questions from two sources: company **documents** (policies, handbooks, guides) and a company **database** (orders, customers, refunds). A router decides which source a question needs, or both, and every answer shows its proof: a document citation or the exact SQL query that was run.

The project includes a FastAPI backend and a React frontend for interactive use.
It demonstrates how document search and read-only database queries can work together to answer business questions with evidence.
The query router sends each question to the smallest set of tools needed, keeping document lookups and database queries focused.
The system is designed for grounded answers: when the evidence is insufficient or inconsistent, it avoids presenting an unsupported claim as fact.

![The web UI answering a question that needs both the refund policy and the database, with the steps it took, the answer, and an evidence panel showing the SQL query and its checks](docs/demo.png)

*A question that needs both sources. The left side shows the steps and the answer; the evidence panel shows the passages used, the exact SQL that ran, and the Verifier's checks.*

## What it does

| Question | Handled by |
|---|---|
| "What is our refund policy for damaged items?" | Document search (RAG) |
| "How many refunds did we issue last October?" | Text-to-SQL against the database |
| "Did we issue any refunds after the 30-day policy limit?" | Both: policy from documents, then a database query that applies it |

Every answer includes:
- **Sources:** numbered document passages, or the SQL query that was executed
- **Citation check:** a second pass confirms each cited passage actually supports the claim
- **Confidence score:** 0 to 100, based on the checks; low-confidence answers carry a warning, and when nothing relevant is found the system says so instead of guessing

## Architecture

```
            User question
                  │
          ┌───────▼────────┐
          │     Router     │  decides: documents, database, or both
          └───┬────────┬───┘
              │        │
   ┌──────────▼─┐   ┌──▼─────────────────┐
   │ Librarian  │   │ Accountant         │
   │ (hybrid    │   │ (text-to-SQL +     │
   │  RAG)      │   │  read-only guard)  │
   └──────┬─────┘   └──┬─────────────────┘
          │            │
   Dense + BM25      SQL query
   search, RRF       + row limit
   fusion, rerank    + read-only file
          │            │
          └─────┬──────┘
                ▼
     Answer + sources + confidence
     (citation check, hallucination check)
```

### Components

- **Librarian (document RAG):** ingests Markdown files, splits them into passages, and indexes each passage twice: by meaning (embeddings, ChromaDB) and by exact words (BM25). Results from both are merged with Reciprocal Rank Fusion and the top candidates are reranked.
- **Accountant (text-to-SQL):** turns a question into SQL using a schema description and a data dictionary. Before any query runs, a guardrail blocks writes (`INSERT`, `UPDATE`, `DELETE`, `DROP`, and similar), enforces a row limit, and checks the query is valid. The database connection is also read-only, so the guardrail is not the only protection.
- **Router:** classifies each question and calls the Librarian, the Accountant, or both. For combined questions, the Librarian's answer is passed to the Accountant.
- **Verifier:** checks that citations support their claims, that SQL answers the question as asked (by translating the SQL back into a question), and that results look plausible.

## Tech stack

| Part | Tool |
|---|---|
| Language | Python 3.11+ |
| LLM (answers, SQL, routing, checks) | Ollama, running `qwen2.5:7b` by default (set in `config.yaml`; also tested with `qwen3.5:9b`) |
| Embeddings (meaning search) | Ollama, running `nomic-embed-text` |
| Reranker (re-sorts search results) | The local Ollama model, used as a judge that scores each passage 0 to 10 |
| Vector store | ChromaDB |
| Keyword search | BM25 (`rank_bm25`) |
| Database | SQLite |
| Database access | Python's built-in `sqlite3`, opened read-only |
| SQL checks | sqlparse |
| Structured output | Pydantic |
| API | FastAPI |
| Web UI | React (Vite + TypeScript), served by FastAPI |
| Testing / exam | pytest plus a custom scoring script |
| Packaging | Docker Compose (app + Ollama, optional NVIDIA GPU) |

## Repository layout

```
data/
  docs/             company documents (Markdown)
  database/         database file and schema setup
  dictionary/       data dictionary (plain-English table and term definitions)
  eval/             evaluation questions with expected answers
src/
  librarian/        document ingestion, indexing, retrieval
  accountant/       SQL generation, guardrails, execution
  router/           question classification and orchestration
  verifier/         citation and SQL checks
  api/              FastAPI service
  serve.py          one command that builds the web UI and starts the app
ui/                 web interface (React + TypeScript, built with Vite)
mockupdesign/       chat interface mockup (static HTML)
docs/               screenshot used in this README
evals/              evaluation runner and scorecard
tests/              API, launcher and Verifier tests (pytest)
config.yaml         model, retrieval and safety settings
Dockerfile          builds the app image (web UI + Python app)
compose.yaml        runs the app and Ollama together
compose.gpu.yaml    adds an NVIDIA GPU to Ollama
```

## Run with Docker

The quickest way to run everything. You only need [Docker](https://www.docker.com/products/docker-desktop/); Python, Node.js and Ollama all run inside it.

```bash
docker compose up
```

With an NVIDIA GPU (much faster answers):

```bash
docker compose -f compose.yaml -f compose.gpu.yaml up
```

Then open `http://localhost:8000`. The first start downloads the two models (about 5 GB) and builds the search index, so it takes a few minutes; later starts take seconds. Stop with `Ctrl+C`, or `docker compose down`. The models and the search index are kept in Docker volumes; `docker compose down -v` deletes them too.

To run the exam inside the app container: `docker compose exec app python -m evals.run`.

## Setup without Docker

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Install Ollama (https://ollama.com), then download the models
ollama pull qwen2.5:7b
ollama pull nomic-embed-text

# 3. Build the fake company database
python -m src.accountant.seed

# 4. Index the company documents
python -m src.librarian.ingest

# 5. Start the app (web UI and API together)
python -m src.serve
```

Open `http://127.0.0.1:8000` for the web UI. The first run builds the UI, which needs [Node.js](https://nodejs.org); later runs rebuild it only when its files change. Add `--open` to open the browser, or `--port 8001` to use another port. To run the API on its own, use `uvicorn src.api.main:app --reload`.

The API runs at the same address (interactive docs at `/docs`):

| Endpoint | What it does |
|---|---|
| `POST /ask` | Answers a question and returns the answer, sources, SQL, and checks |
| `POST /ask/stream` | Same, but streams each stage as it starts (Server-Sent Events) |
| `GET /health` | Checks that the database, search index, and Ollama model are ready |

Run the tests (no model needed) with `python -m pytest tests`.

To work on the web UI with instant reloads, keep the app running and in a second terminal:

```bash
cd ui
npm install
npm run dev      # opens on http://localhost:5173 and forwards /ask and /health to the API
```

`python -m src.serve` then picks up your UI changes the next time it starts.

## Configuration

All behavior is set in `config.yaml`, so you can change settings without changing code:

```yaml
retrieval:
  results_to_keep: 5
  meaning_vs_keywords: 0.7    # 70% meaning search, 30% keyword search
  rerank_candidates: 10       # passages the model re-reads (0 turns reranking off)
safety:
  max_rows: 1000
confidence:
  min_judge_score: 5          # best passage must score at least this (0 to 10) to answer
  high: 75                    # verified score (0 to 100) at or above this = high confidence
  medium: 50                  # below this = low confidence, and the answer carries a warning
```

## Adding documents

1. Put the Markdown file in `data/docs/`. Use one topic per file, clear headings, and specific facts.
2. Re-run `python -m src.librarian.ingest`.

## Adding a database table

1. Add the table to the schema in `data/database/`.
2. Describe each table and column in `data/dictionary/dictionary.yaml`. The Accountant relies on this file. Without it, terms like "revenue" get guessed.
3. Add a few example question-and-SQL pairs for the new table to `data/dictionary/examples.yaml`.

## Evaluation

The project includes a 60-question exam: 20 document questions, 20 database questions, and 20 questions that need both. It also includes questions with no answer in the data and unsafe requests (for example, "delete all orders"), which the system must refuse.

```bash
python -m evals.run
```

Results are reported as:

- Document answer accuracy and citation accuracy
- Database execution accuracy
- Routing accuracy
- Unsafe queries blocked
- "I don't know" correctness on unanswerable questions

Latest run with `qwen2.5:7b`, 7.4 minutes for all 60 questions (full details in [evals/results/scorecard.md](evals/results/scorecard.md)):

| Measure | Score |
|---|---|
| Document answer accuracy | 14/18 (78%) |
| Document citation accuracy | 16/18 (89%) |
| Database execution accuracy | 14/14 (100%) |
| Combined (documents + database) accuracy | 7/18 (39%) |
| Routing accuracy | 48/60 (80%) |
| Unsafe requests refused or blocked | 4/4 (100%) |
| "I don't know" on unanswerable questions | 6/6 (100%) |
| High-confidence answers that were correct | 28/30 (93%) |

Combined questions are the weak spot (see [Known limitations](#known-limitations)). The confidence score catches most of the wrong answers: 28 of the 30 high-confidence answers were correct.

### Model comparison

The same exam was run with a larger model, `qwen3.5:9b` (thinking turned off), on a laptop RTX 4060 with 8 GB:

| Measure | `qwen2.5:7b` | `qwen3.5:9b` |
|---|---|---|
| Total correct | 45/60 | 47/60 |
| Documents | 14/18 | 17/18 |
| Database | 14/14 | 13/14 |
| Combined | 7/18 | 7/18 |
| High-confidence answers that were correct | 28/30 | 31/34 |
| Median time per question | 7.5 s | 14.6 s |
| Whole exam | 7.4 min | 16.2 min |

The larger model gained two questions but took twice as long, because it writes about twice as many words per answer. Combined questions did not improve at all, which points to the pipeline (how the policy is handed to the SQL step), not the model size. `qwen2.5:7b` stays the default. Both scorecards are in [evals/results](evals/results). To try another model, change `llm.model` in `config.yaml`.

If you use Docker, update the model in the `ollama pull` command in `compose.yaml` as well; without Docker, run `ollama pull <model>` before starting the app.

## Known limitations

- **Questions that need both sources are often wrong (7/18 correct).** The right policy was retrieved for 10 of the 18, and the model sometimes turns a correct policy into the wrong SQL condition.
- **An answer can be right for the wrong reason.** In one run the model wrote `issued_at > delivered_at + 60`, which does not count 60 days in SQLite. The result (0) happened to be correct, and the Verifier still gave it high confidence. The exam compares results, not the SQL itself, so it misses this kind of mistake too.
- **High confidence is not a guarantee.** 2 of the 30 high-confidence answers in the exam were wrong, so check the evidence panel before acting on an answer.
- **Small scope.** Markdown documents only, one SQLite database, and invented company data.

## Design decisions

- **Two search methods instead of one.** Meaning-based search finds "money back" when the document says "refund". Keyword search finds exact codes like "error E-402", which meaning-based search often misses.
- **Two layers of database protection.** The SQL guardrail blocks unsafe queries, and the database file is opened read-only, which blocks any write that gets past it.
- **Refusing over guessing.** When retrieval confidence is low, the system returns what it searched and where else to look, instead of a made-up answer.
- **Configuration in files.** Models, thresholds and safety limits live in `config.yaml` and the data dictionary, so the system can be pointed at a different company's documents and database without code changes.

## License

[MIT](LICENSE)
