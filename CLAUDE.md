# CLAUDE.md — paper-trail

This file documents conventions for AI coding assistants working in this repo.
Read it before making any changes.

## What this repo is

`paper-trail` is a production-grade RAG system that ingests AI research papers
from ArXiv and answers questions about them with cited sources. It is built with
the same operational discipline you'd apply to any production service: tracing,
eval gates, CI quality gating, and versioned config from the start.

Language: Python 3.11+. No LangChain — direct OpenAI SDK, ChromaDB client,
and Ollama REST calls. See `docs/paper-trail-rag/spec.md` for all locked
decisions.

## Common commands

```bash
# Start the full local stack (ChromaDB + Ollama + Langfuse v3)
docker compose up

# Install the package and dev tools
pip install -e ".[dev]"

# Lint
ruff check .

# Type check
mypy papertrail/

# Run tests with coverage
pytest tests/ --cov=papertrail --cov-fail-under=70

# Ingest papers (runs against live Docker services)
papertrail ingest --categories cs.AI cs.LG --limit 50

# Query
papertrail query "What is retrieval augmented generation?"

# Run evaluation against golden dataset
papertrail eval --dataset data/golden_eval.json --output eval-report.json
```

## Code style

- Comments explain **WHY**, not what. If a comment just restates the code, delete it.
- Every new library introduced in the codebase gets a one-paragraph explanation
  comment at its first use — what it is, why it was chosen over alternatives.
- All public functions have type annotations. `mypy papertrail/` must pass.
- All errors are logged as structured JSON to stdout:
  `{"level": "error", "event": "...", "ts": "..."}`. Use `structlog`.

## Config and secrets

- All configuration comes from environment variables loaded by `pydantic-settings`
  in `papertrail/config.py`.
- Never hardcode API keys, passwords, or credentials anywhere in the codebase.
- Copy `.env.example` to `.env` for local dev. `.env` is gitignored.

## Locked decisions (do not change without updating the spec)

- **No LangChain** — direct Python for educational clarity.
- **BM25 library: `bm25s`** — `rank-bm25` is unmaintained.
- **Langfuse v3** — v2 is end-of-life.
- **Chunking tokenizer: `tiktoken` with `cl100k_base`** — matches GPT-4o for accurate token counts.
- **RRF (k=60)** for hybrid search fusion — no tuning required.

Full rationale for each decision is in `docs/paper-trail-rag/spec.md § Decisions`.

## Task plan

Implementation tasks are tracked in `docs/paper-trail-rag/plan.md`.
Each task is self-contained: an agent starting fresh can read a single task
and execute it without needing conversation history.
