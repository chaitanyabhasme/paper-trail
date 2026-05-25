# Plan: paper-trail — Agent-Ready Task List

**Spec:** `docs/paper-trail-rag/spec.md`
**Date:** 2026-05-25
**Status:** Approved for implementation

---

## Overview

15 tasks across 3 phases plus foundation work. Each task is self-contained: an agent starting fresh can read the task and execute it without needing the conversation history. Dependencies are noted explicitly.

**Execution order:**

```
Foundation: 01 → 02 → 03
Phase 1:    04 → 05 → 06 → 07 → 08
Phase 2:    09 → 10
Phase 3:    11 → 12 → 13 → 14
Docs:       15 (last)
```

Tasks within the same phase that share no inputs can run in parallel (noted per task).

---

## Shared Decisions (read before any task)

These decisions are locked and apply to every task in this plan. Do not deviate.

- **No LangChain.** Direct Python: OpenAI SDK + ChromaDB client + Ollama REST. Reason: educational clarity over framework convenience.
- **BM25 library: `bm25s`**, not `rank-bm25`. The latter is unmaintained.
- **Langfuse v3** (6-service stack). v2 is end-of-life.
- **Chunking tokenizer: `tiktoken` with `cl100k_base`** (GPT-4o's tokenizer). Reason: accurate token counts for cost tracking.
- **RRF (k=60)** for hybrid search fusion. No weight tuning required.
- **Every public function must have type annotations.** `mypy papertrail/` must pass.
- **All errors log structured JSON to stdout.** Format: `{"level": "...", "event": "...", "ts": "..."}`.
- **No hardcoded secrets.** All config from environment variables via pydantic-settings.
- **Code comments explain WHY, not what.** New libraries get a one-paragraph explanation comment before first use.

---

## Foundation

### Task 01 — Repo Scaffold

**Goal:** Create the complete directory structure, CLAUDE.md, LICENSE, .gitignore, and a README skeleton. No Python code yet.

**Context:** The repo currently contains only `REQUIREMENTS.md`, `subtitle_file.txt`, and `prompts/scaffold.md`. This task creates the skeleton every subsequent task will fill in.

**Relevant files:**
- Create: `CLAUDE.md`, `README.md`, `LICENSE`, `.gitignore`
- Create (empty placeholders): `papertrail/__init__.py`, `tests/__init__.py`, `data/golden_eval.json`, `infra/README.md`
- Create directories: `papertrail/`, `tests/`, `data/`, `infra/`, `.github/workflows/`

**Proposed approach:**

`CLAUDE.md` content — capture these conventions:
- Project: production RAG over ArXiv papers, Python 3.11+
- Run linting: `ruff check .`
- Run type checking: `mypy papertrail/`
- Run tests: `pytest tests/ --cov=papertrail --cov-fail-under=70`
- Start services: `docker compose up`
- Code comments explain WHY, not what; new libraries get a one-paragraph explanation before first use
- All config from env vars; never hardcode secrets
- All errors logged as structured JSON to stdout

`LICENSE`: MIT, year 2026, author Chaitanya Bhasme.

`.gitignore`: Python standard (`.env`, `__pycache__`, `*.pyc`, `.mypy_cache`, `.ruff_cache`, `dist/`, `.venv/`, `data/*.json` except `golden_eval.json`, `bm25_index/`).

`README.md`: skeleton only — headings for Overview, Architecture, Prerequisites, Quick Start, CLI Reference, Design Decisions, Project Structure. Fill content in Task 15.

`data/golden_eval.json`: empty JSON array `[]`.

`infra/README.md`: one-paragraph note that Terraform resources are scaffolded as TODOs, not deployed.

**Acceptance criteria:**
- All directories exist
- `CLAUDE.md` exists and covers linting, type checking, test, and Docker commands
- `LICENSE` is MIT
- `.gitignore` excludes `.env`, `__pycache__`, `.mypy_cache`, `bm25_index/`
- `README.md` exists with section headings (content is placeholder text)
- `data/golden_eval.json` contains `[]`

**Source:** NFR-10 (MIT license), NFR-04 (README), spec § Repository Layout

**Verify:**
```bash
ls papertrail/ tests/ data/ infra/ .github/workflows/
cat CLAUDE.md
cat LICENSE | grep MIT
cat data/golden_eval.json   # should output []
```

---

### Task 02 — Python Project Setup

**Goal:** Create `pyproject.toml` with all dependencies, dev tooling config (ruff, mypy, pytest), `.env.example`, and confirm the package is importable.

**Context:** This is the single source of truth for all Python dependencies and tool config. Every subsequent task adds code to the `papertrail/` package defined here. The package should be installable with `pip install -e .`.

**Dependencies:** Task 01 must be complete (directory structure must exist).

**Relevant files:**
- Create: `pyproject.toml`, `.env.example`
- Modify: `papertrail/__init__.py` (add version string)

**Proposed approach:**

`pyproject.toml` — use the `[project]` table with `requires-python = ">=3.11"`. Dependencies:

```
openai>=2.38.0
chromadb>=1.5.9
sentence-transformers>=5.3.0
ragas>=0.4.3
typer>=0.25.1
bm25s
tiktoken
arxiv
pydantic-settings
langfuse
structlog        # for structured JSON logging
httpx            # for Ollama REST calls
```

Dev dependencies (under `[project.optional-dependencies]` key `dev`):
```
ruff
mypy
pytest
pytest-cov
types-PyYAML
```

`[project.scripts]` entry point: `papertrail = "papertrail.cli:app"` so `papertrail` works as a CLI command after `pip install -e .`.

Tool config in `pyproject.toml`:
- `[tool.ruff]` — `line-length = 100`, `target-version = "py311"`, select `["E", "F", "I", "UP"]`
- `[tool.mypy]` — `python_version = "3.11"`, `strict = true`, `ignore_missing_imports = true`
- `[tool.pytest.ini_options]` — `testpaths = ["tests"]`, `addopts = "--cov=papertrail --cov-fail-under=70"`

`.env.example` — document every env var the system needs:
```
# Required
OPENAI_API_KEY=sk-...

# Required for Langfuse tracing
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...

# Optional — override defaults shown
OLLAMA_BASE_URL=http://localhost:11434
CHROMA_HOST=localhost
CHROMA_PORT=8000
CHROMA_COLLECTION=arxiv_papers
OPENAI_MODEL=gpt-4o
EMBEDDING_MODEL=nomic-embed-text
ARXIV_CATEGORIES=cs.AI,cs.LG
ARXIV_MAX_PAPERS=500
TOP_K=5
FAITHFULNESS_THRESHOLD=0.8
LANGFUSE_HOST=http://localhost:3000
```

Note: `OLLAMA_BASE_URL` defaults to `http://localhost:11434` in `.env.example` (for running the CLI outside Docker). Inside Docker Compose, it resolves to `http://ollama:11434`. The distinction is documented in `.env.example` with a comment.

**Acceptance criteria:**
- `pip install -e ".[dev]"` completes without errors
- `python -c "import papertrail"` exits 0
- `ruff check .` exits 0 on the empty package
- `mypy papertrail/` exits 0 on the empty package
- `.env.example` documents every env var used by the Settings class (defined in Task 04)

**Source:** NFR-08 (ruff + mypy), spec § Versions, § Configuration

**Verify:**
```bash
pip install -e ".[dev]"
python -c "import papertrail; print('ok')"
ruff check .
mypy papertrail/
```

---

### Task 03 — Docker Compose Stack

**Goal:** Write `docker-compose.yml` that starts ChromaDB, Ollama (with nomic-embed-text pulled on startup), and the full Langfuse v3 stack. Running `docker compose up` should bring all services to a healthy state.

**Context:** NFR-02 requires the full local stack to start with a single command. Langfuse v3 requires 6 services: `langfuse-web`, `langfuse-worker`, `postgres`, `redis`, `clickhouse`, `minio`. This is the heaviest part of the local setup — the README will warn users that the first pull takes 2–4 minutes.

**Dependencies:** Task 01 (directory structure).

**Relevant files:**
- Create: `docker-compose.yml`

**Proposed approach:**

Services and their roles:
- `chromadb` — vector store. Image: `chromadb/chroma:1.5.9`. Port `8000:8000`. Volume `chroma_data`.
- `ollama` — embedding model server. Image: `ollama/ollama:latest`. Port `11434:11434`. Volume `ollama_data`.
- `ollama-pull` — one-shot init container. Same image. Runs `ollama pull nomic-embed-text` then exits. Uses `OLLAMA_HOST=http://ollama:11434`. `restart: "no"`. `depends_on: ollama` with condition `service_healthy`.
- `ollama` needs a `healthcheck` so `ollama-pull` waits correctly: `test: ["CMD", "curl", "-f", "http://localhost:11434/api/version"]`.
- `postgres` — Langfuse metadata DB. Image: `postgres:17-alpine`. Env: `POSTGRES_DB=langfuse POSTGRES_USER=langfuse POSTGRES_PASSWORD=langfuse`. Volume `postgres_data`. Add healthcheck.
- `redis` — Langfuse queue. Image: `redis:7-alpine`. Volume `redis_data`.
- `clickhouse` — Langfuse OLAP analytics. Image: `clickhouse/clickhouse-server:24`. Volumes `clickhouse_data` and `clickhouse_logs`.
- `minio` — Langfuse object storage (S3-compatible). Image: `minio/minio:latest`. Command: `server /data --console-address ":9001"`. Env: `MINIO_ROOT_USER=minio MINIO_ROOT_PASSWORD=miniosecret`. Volume `minio_data`. Port `9090:9000`.
- `langfuse-web` — Langfuse UI + API. Image: `langfuse/langfuse:3`. Port `3000:3000`. Depends on postgres, redis, clickhouse, minio (all healthy). Env: `DATABASE_URL`, `REDIS_URL`, `CLICKHOUSE_URL`, `S3_ENDPOINT`, `NEXTAUTH_SECRET`, `SALT`. Read all Langfuse env vars from the `.env` file via `env_file: .env`.
- `langfuse-worker` — background jobs. Image: `langfuse/langfuse-worker:3`. Depends on `langfuse-web`.

All service credentials (Langfuse DB password, MinIO password, NextAuth secret) are set via environment variables in the compose file using non-secret defaults suitable for local dev. Add a prominent comment in `docker-compose.yml`: "These credentials are for local development only — never use these in production."

All volumes declared in the top-level `volumes:` block.

**Acceptance criteria:**
- `docker compose up -d` starts all services without errors
- `curl http://localhost:8000/api/v1/heartbeat` returns 200 (ChromaDB healthy)
- `curl http://localhost:11434/api/version` returns 200 (Ollama healthy)
- `curl http://localhost:3000` returns an HTTP response (Langfuse web UI reachable)
- `ollama-pull` container exits with code 0 after pulling the model
- No secrets are hardcoded beyond the documented local-dev defaults in the compose file

**Source:** NFR-02, spec § Docker Compose Services

**Verify:**
```bash
docker compose up -d
docker compose ps           # all services Running or Exited(0) for ollama-pull
curl -s http://localhost:8000/api/v1/heartbeat
curl -s http://localhost:11434/api/version
curl -s -o /dev/null -w "%{http_code}" http://localhost:3000
```

---

## Phase 1 — Core RAG Pipeline

### Task 04 — Config, Data Models & Structured Logging

**Goal:** Implement `papertrail/config.py` with all Pydantic data models, the `Settings` class loaded from env vars, the `load_prompt()` helper, and structured JSON logging setup.

**Context:** Every other module imports from `config.py`. Getting the types and config right here prevents refactors later. `structlog` is used for structured JSON logging so every log line is parseable by CloudWatch, Splunk, or any log aggregator (NFR-07).

**Dependencies:** Task 02 (package installable).

**Relevant files:**
- Create: `papertrail/config.py`

**Proposed approach:**

Imports: `pydantic`, `pydantic_settings`, `structlog`, `yaml`, `pathlib`, `datetime`.

**Structured logging setup** — configure `structlog` at module level to output JSON. Call `structlog.configure(...)` once here. Other modules call `structlog.get_logger()`. Add a one-paragraph comment explaining why structlog over Python's stdlib logging: structlog produces machine-parseable JSON by default with zero per-call boilerplate, which is what production log aggregators expect.

**Pydantic models** (exactly as defined in the spec):
```python
class Paper(BaseModel): ...
class Chunk(BaseModel): ...
class QueryResult(BaseModel): ...
class EvalSample(BaseModel): ...
class EvalReport(BaseModel): ...
```

**Settings class** (exactly as defined in the spec):
```python
class Settings(BaseSettings):
    openai_api_key: str
    openai_model: str = "gpt-4o"
    ollama_base_url: str = "http://ollama:11434"
    embedding_model: str = "nomic-embed-text"
    chroma_host: str = "chromadb"
    chroma_port: int = 8000
    chroma_collection: str = "arxiv_papers"
    top_k: int = 5
    bm25_weight: float = 0.5
    arxiv_categories: list[str] = ["cs.AI", "cs.LG"]
    arxiv_max_papers: int = 500
    langfuse_public_key: str
    langfuse_secret_key: str
    langfuse_host: str = "http://langfuse-web:3000"
    faithfulness_threshold: float = 0.8
    eval_dataset_path: str = "data/golden_eval.json"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")
```

**`load_prompt(name: str) -> dict`** — reads `prompts/{name}.yaml` relative to the project root, parses it with `PyYAML`, returns the dict. Raises `FileNotFoundError` with a clear message if the file is missing. Add a comment explaining why prompts are in YAML files rather than hardcoded strings.

**`get_settings() -> Settings`** — a module-level cached instance (using `functools.lru_cache`) so the `.env` file is only read once per process.

**Acceptance criteria:**
- `from papertrail.config import Settings, Paper, Chunk, QueryResult, EvalSample, EvalReport, load_prompt, get_settings` all import cleanly
- `Settings()` raises `ValidationError` if `OPENAI_API_KEY` is missing from env
- `load_prompt("answer")` returns a dict when `prompts/answer.yaml` exists
- `load_prompt("missing")` raises `FileNotFoundError`
- `mypy papertrail/config.py` exits 0

**Source:** FR-07, NFR-05, NFR-07, spec § Configuration, § Data Models

**Verify:**
```bash
python -c "from papertrail.config import get_settings; print('ok')"
mypy papertrail/config.py
ruff check papertrail/config.py
```

---

### Task 05 — Prompt File

**Goal:** Create `prompts/answer.yaml` with the versioned system + user prompt for answer generation.

**Context:** Prompts are versioned in Git alongside code (FR-07, FR-18). The prompt is the contract between the system and the LLM — it defines citation format, grounding requirements, and the decline behavior. The `version` field is logged with every Langfuse trace so prompt changes are auditable.

**Dependencies:** Task 04 (`load_prompt()` helper must exist to verify the file loads).

**Relevant files:**
- Create: `prompts/answer.yaml`

**Proposed approach:**

```yaml
version: "1.0"

system: |
  You are an AI research assistant. Answer questions using only the provided
  context passages from ArXiv papers. For every claim you make, cite the source
  using the format [ArXiv:XXXX.XXXXX]. If the context does not contain enough
  information to answer, respond with exactly:
  "I cannot answer this based on the available papers."
  Do not invent, infer, or guess beyond what the context states.

user: |
  Context passages:
  {context}

  Question: {question}

  Answer (with citations):
```

The `{context}` and `{question}` placeholders are filled at runtime by `generate.py` using `.format()` on the string value. Do not use f-strings in Python code for this — load the template and call `.format(context=..., question=...)`.

**Acceptance criteria:**
- `load_prompt("answer")` returns a dict with keys `version`, `system`, `user`
- `version` is `"1.0"`
- Both `system` and `user` are non-empty strings
- `user` contains `{context}` and `{question}` placeholders
- File is valid YAML (no parse errors)

**Source:** FR-07, FR-18, spec § Prompt File Format

**Verify:**
```bash
python -c "
from papertrail.config import load_prompt
p = load_prompt('answer')
assert 'version' in p
assert '{context}' in p['user']
assert '{question}' in p['user']
print('ok')
"
```

---

### Task 06 — Ingestion Pipeline

**Goal:** Implement `papertrail/ingest.py` — fetches papers from ArXiv, chunks them with tiktoken, embeds chunks via Ollama, and stores them in ChromaDB. Implement `tests/test_ingest.py` testing the chunking logic.

**Context:** This is the write path of the RAG system. It runs once (or periodically) and populates ChromaDB with searchable chunks. The ArXiv corpus is `cs.AI` + `cs.LG`, up to 500 papers (configurable). Chunk size is 500–800 tokens with 100-token overlap.

**Dependencies:** Tasks 02, 03, 04, 05.

**Relevant files:**
- Create: `papertrail/ingest.py`, `tests/test_ingest.py`

**Proposed approach:**

**`ingest.py` — three functions:**

`fetch_papers(categories: list[str], max_papers: int) -> list[Paper]`
- Use the `arxiv` Python package: `arxiv.Client().results(arxiv.Search(query=" OR ".join(f"cat:{c}" for c in categories), max_results=max_papers, sort_by=arxiv.SortCriterion.SubmittedDate))`
- Map each result to a `Paper` model
- Add a one-paragraph comment explaining the `arxiv` package and why it's used over direct HTTP calls to the ArXiv API

`chunk_paper(paper: Paper) -> list[Chunk]`
- Concatenate: `f"{paper.title}\n\n{paper.abstract}"` (abstract only; full-text extraction is out of scope)
- Use `tiktoken.get_encoding("cl100k_base")` to tokenize
- Sliding window: chunk_size=750 tokens (midpoint of 500–800), step=650 tokens (gives ~100 token overlap)
- For each window: decode tokens back to string, build a `Chunk` with `chunk_id=f"{paper.arxiv_id}-{index}"`
- Add a comment explaining why `cl100k_base` specifically (it's the GPT-4o tokenizer; using the same tokenizer ensures token counts for cost tracking are accurate)

`embed_and_store(chunks: list[Chunk], settings: Settings) -> None`
- For each chunk, call `POST {settings.ollama_base_url}/api/embeddings` with `httpx` (sync), body `{"model": settings.embedding_model, "prompt": chunk.text}`
- Connect to ChromaDB via `chromadb.HttpClient(host=settings.chroma_host, port=settings.chroma_port)`
- Get or create collection `settings.chroma_collection`
- Upsert chunks in batches of 50 (avoid overwhelming ChromaDB or Ollama)
- Metadata stored per chunk: `arxiv_id`, `title`, `authors` (joined as comma-separated string), `chunk_index`
- On `httpx.ConnectError` (Ollama unreachable): log structured error and raise `ConnectionError` — do not store partial results
- On `chromadb` connection failure: same pattern

**`test_ingest.py`:**
- `test_chunk_sizes`: given a paper with a long abstract, all chunks have token counts between 500 and 800
- `test_chunk_overlap`: consecutive chunks share ~100 tokens (verify by tokenizing both and checking overlap)
- `test_chunk_metadata`: each chunk has `chunk_id`, `arxiv_id`, `title`, `authors`, `chunk_index` populated
- `test_short_text`: a paper with fewer than 500 tokens produces exactly one chunk
- Mock `httpx.Client` and `chromadb.HttpClient` — do not hit real services in unit tests

**Acceptance criteria:**
- `papertrail ingest --categories cs.AI --limit 5` (with services running) completes without errors and stores chunks in ChromaDB
- All chunks have token counts in range 500–800
- Ollama unreachable → structured error logged, `ConnectionError` raised, no partial ChromaDB writes
- `pytest tests/test_ingest.py` passes
- `mypy papertrail/ingest.py` exits 0

**Source:** FR-01, FR-02, FR-03, NFR-07, spec § Ingestion

**Verify:**
```bash
pytest tests/test_ingest.py -v
mypy papertrail/ingest.py
ruff check papertrail/ingest.py
# With Docker Compose running:
papertrail ingest --categories cs.AI --limit 5
```

---

### Task 07 — Semantic Retrieval (Phase 1)

**Goal:** Implement `papertrail/retrieve.py` with semantic-only retrieval (Phase 1 baseline). Phase 2 will extend this same file with BM25 and reranking.

**Context:** Given a user query, embed it with Ollama and find the top-k most similar chunks in ChromaDB. This is the simplest correct retrieval — it will be upgraded to hybrid + reranking in Task 09, but the interface stays the same. This task focuses on getting the query path working end-to-end.

**Dependencies:** Tasks 02, 04. ChromaDB must be running (Task 03) for integration testing.

**Relevant files:**
- Create: `papertrail/retrieve.py`

**Proposed approach:**

`embed_query(query: str, settings: Settings) -> list[float]`
- Same Ollama REST call as in `ingest.py` but returns the embedding vector directly
- Separate function so it can be traced individually in Phase 3

`retrieve_semantic(query: str, top_k: int, settings: Settings) -> list[Chunk]`
- Embed the query
- Query ChromaDB collection for `n_results=top_k` by cosine distance
- Map each result back to a `Chunk` model using stored metadata
- Return list of `Chunk` ordered by relevance (closest first)

Keep the interface signature `retrieve(query: str, settings: Settings) -> list[Chunk]` as the public API. In Phase 1 it just calls `retrieve_semantic`. In Phase 2 it will call BM25 + semantic + RRF + reranker. This way `generate.py` and `cli.py` call `retrieve()` and are unchanged in Phase 2.

**Acceptance criteria:**
- `retrieve("What is attention mechanism?", settings)` returns a non-empty list of `Chunk` objects when ChromaDB is populated
- Results are ordered by relevance (verified by checking that a query about "attention" returns chunks mentioning "attention")
- `mypy papertrail/retrieve.py` exits 0

**Source:** FR-04, spec § Retrieval Phase 1

**Verify:**
```bash
mypy papertrail/retrieve.py
ruff check papertrail/retrieve.py
# With services running and data ingested:
python -c "
from papertrail.config import get_settings
from papertrail.retrieve import retrieve
results = retrieve('what is attention?', get_settings())
print(len(results), 'chunks retrieved')
print(results[0].arxiv_id)
"
```

---

### Task 08 — Answer Generation (Phase 1) + CLI Phase 1

**Goal:** Implement `papertrail/generate.py` (answer generation with citation enforcement), and `papertrail/cli.py` (typer app with `ingest` and `query` subcommands). End of this task: `papertrail query "..."` works end-to-end.

**Context:** `generate.py` takes retrieved chunks, formats the prompt, calls GPT-4o, and enforces that the answer cites only retrieved sources. `cli.py` wires `ingest.py`, `retrieve.py`, and `generate.py` together into the `papertrail` CLI. The full Phase 1 pipeline is testable after this task.

**Dependencies:** Tasks 04, 05, 06, 07.

**Relevant files:**
- Create: `papertrail/generate.py`, `papertrail/cli.py`

**Proposed approach:**

**`generate.py`:**

`format_context(chunks: list[Chunk]) -> str`
- For each chunk: `f"[ArXiv:{chunk.arxiv_id}] {chunk.title}\n{chunk.text}"`
- Join with `\n\n---\n\n` separator

`extract_citations(answer: str, chunks: list[Chunk]) -> list[str]`
- Regex: find all `[ArXiv:\d{4}\.\d{4,5}]` patterns in the answer
- For each match, look up the paper title from chunks and return `"ArXiv:XXXX.XXXXX — Title"`

`is_grounded(answer: str, chunks: list[Chunk]) -> bool`
- Returns True if every citation in the answer matches an arxiv_id from the retrieved chunks
- Returns False if the answer contains `[ArXiv:...]` patterns that don't match any retrieved chunk

`generate_answer(question: str, chunks: list[Chunk], settings: Settings) -> QueryResult`
- Load prompt via `load_prompt("answer")`
- Format `{context}` and `{question}` into the user template
- Call `openai.OpenAI(api_key=settings.openai_api_key).chat.completions.create(model=settings.openai_model, messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])`
- Check grounding with `is_grounded()`. If not grounded: log `{"event": "citation_grounding_failure"}` and return a declined `QueryResult` (Phase 2 adds retry here)
- Check if answer is the decline phrase — set `was_declined=True`
- Extract citations with `extract_citations()`
- Return `QueryResult` with latency and token counts populated
- On OpenAI 5xx: retry once after 2 seconds, then return declined on second failure

Add a one-paragraph comment explaining the GPT-4o call: why `chat.completions.create`, what the `messages` array structure means, and what `usage` in the response gives us for cost tracking.

**`cli.py`:**

```python
import typer
app = typer.Typer()

@app.command()
def ingest(categories: list[str] = ..., limit: int = ...): ...

@app.command()
def query(question: str, top_k: int = ...): ...
```

- `ingest`: call `fetch_papers()` → `chunk_paper()` per paper → `embed_and_store()`. Print progress with `typer.echo`. Handle `ConnectionError` with a user-friendly message.
- `query`: call `retrieve()` → `generate_answer()`. Print the answer with citations formatted for the terminal. Print `[DECLINED]` in red if `was_declined`.
- Add a one-paragraph comment on `typer`: it builds CLIs from Python type annotations, auto-generates `--help`, and integrates with the `papertrail` entry point defined in `pyproject.toml`.

**Acceptance criteria:**
- `papertrail ingest --categories cs.AI --limit 5` runs and stores chunks
- `papertrail query "What is attention mechanism in transformers?"` returns an answer containing at least one `[ArXiv:...]` citation
- If Ollama is unreachable, `papertrail query` prints a clear error and exits non-zero
- `papertrail --help` and `papertrail query --help` display usage
- `mypy papertrail/generate.py papertrail/cli.py` exits 0

**Source:** FR-05, FR-06, FR-07, NFR-01, NFR-05, spec § Answer Generation, § CLI

**Verify:**
```bash
papertrail --help
papertrail query --help
mypy papertrail/generate.py papertrail/cli.py
ruff check papertrail/generate.py papertrail/cli.py
# End-to-end with services running:
papertrail ingest --categories cs.AI --limit 5
papertrail query "What is a transformer?"
```

---

## Phase 2 — Hybrid Retrieval + Re-ranking

### Task 09 — Hybrid Retrieval + Cross-Encoder Reranking

**Goal:** Extend `papertrail/retrieve.py` with BM25 retrieval, RRF fusion, and cross-encoder reranking. Implement `tests/test_retrieve.py`. The `retrieve()` public API signature is unchanged — callers are unaffected.

**Context:** Phase 1 retrieval is semantic-only. This task upgrades it to: (1) BM25 keyword search via `bm25s`, (2) semantic search via ChromaDB, (3) Reciprocal Rank Fusion to combine them, (4) cross-encoder reranking (`cross-encoder/ms-marco-MiniLM-L-6-v2`) as a final scoring pass. The BM25 index is built at ingest time and persisted to disk at `bm25_index/` (gitignored).

**Dependencies:** Tasks 06, 07. Requires ingested data in ChromaDB.

**Relevant files:**
- Modify: `papertrail/ingest.py` (add BM25 index build step)
- Modify: `papertrail/retrieve.py` (replace Phase 1 implementation)
- Create: `tests/test_retrieve.py`

**Proposed approach:**

**`ingest.py` addition:** after storing chunks in ChromaDB, build a `bm25s` index over the chunk texts. Persist with `bm25s.save("bm25_index/")`. Also save a JSON mapping from BM25 corpus index → chunk_id so retrieval can look up the right chunk from a BM25 hit. Add a one-paragraph comment on `bm25s`: it's a BM25 implementation using NumPy vectorization; the "S" stands for "sparse" — it stores the term frequencies as sparse matrices, making it fast and memory-efficient.

**`retrieve.py` — new functions:**

`retrieve_bm25(query: str, top_n: int) -> list[tuple[str, int]]`
- Load persisted `bm25s` index from `bm25_index/`
- Tokenize query (simple whitespace split — BM25 is lexical, no neural tokenizer needed)
- Return list of `(chunk_id, rank)` for top N results

`reciprocal_rank_fusion(bm25_results: list[tuple[str, int]], semantic_results: list[tuple[str, int]], k: int = 60) -> list[str]`
- For each unique chunk_id across both lists, compute RRF score: `1/(k + bm25_rank) + 1/(k + semantic_rank)` (use rank=inf if not present in a list)
- Return chunk_ids sorted by descending RRF score
- Add a comment explaining RRF: why rank-based fusion beats score-based fusion when combining BM25 (unbounded scores) with cosine similarity (bounded [0,1])

`rerank(query: str, chunks: list[Chunk]) -> list[Chunk]`
- Load `CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")` (downloads on first call, cached by sentence-transformers)
- Score each `(query, chunk.text)` pair
- Return chunks sorted by descending cross-encoder score
- Add a one-paragraph comment explaining cross-encoders vs bi-encoders: bi-encoders (like nomic-embed-text) encode query and document independently and compare embeddings — fast but less accurate; cross-encoders see both texts together, giving more accurate relevance judgments at the cost of speed. This two-stage pattern is standard in production IR.

`retrieve(query: str, settings: Settings) -> list[Chunk]`
- Fetch top `settings.top_k * 2` from BM25 and semantic
- Fuse with RRF, take top `settings.top_k * 2`
- Fetch those chunks from ChromaDB by ID
- Rerank, return top `settings.top_k`

**`test_retrieve.py`:**
- `test_rrf_combines_rankings`: given two rank lists, verify RRF scores are computed correctly for items in both, one, and neither list
- `test_rrf_top_k_limit`: output is limited to requested count
- `test_reranking_changes_order`: given chunks where the BM25+semantic order differs from cross-encoder order, verify the output is reordered (use mocked cross-encoder scores)
- Mock `bm25s` index load and ChromaDB calls; do not hit real services in unit tests

**Acceptance criteria:**
- `papertrail query "attention mechanism"` (with services running) returns results and does not raise exceptions
- `test_rrf_combines_rankings` and `test_rrf_top_k_limit` pass without real services
- `mypy papertrail/retrieve.py` exits 0
- BM25 index is rebuilt on `papertrail ingest` and persisted to `bm25_index/`

**Source:** FR-08, FR-09, spec § Hybrid Retrieval, § Cross-Encoder Reranker

**Verify:**
```bash
pytest tests/test_retrieve.py -v
mypy papertrail/retrieve.py
ruff check papertrail/retrieve.py
```

---

### Task 10 — Citation Enforcement + Retry

**Goal:** Extend `papertrail/generate.py` to retry once when GPT-4o produces an answer that cites sources outside the retrieved chunks (FR-10, FR-11).

**Context:** Phase 1 `generate_answer()` detects grounding failures and declines. Phase 2 adds one retry: re-prompt GPT-4o with an explicit instruction before giving up. This reduces false declines caused by the model hallucinating a citation format rather than making up facts.

**Dependencies:** Task 08.

**Relevant files:**
- Modify: `papertrail/generate.py`

**Proposed approach:**

Modify `generate_answer()`:
1. First attempt: generate answer, check grounding.
2. If grounding check fails: log `{"event": "citation_grounding_failure", "attempt": 1}`. Build a retry prompt that prepends: `"Your previous answer cited sources not in the provided context. Answer only from the context below."` then includes the same context + question.
3. Second attempt: generate again, check grounding.
4. If still fails: log `{"event": "citation_grounding_failure", "attempt": 2, "final": true}`. Return declined `QueryResult`.
5. If either attempt succeeds: return the answer.

The retry uses the same GPT-4o call. Track attempt count in `QueryResult` metadata (add an `attempts: int` field if not already present).

**Acceptance criteria:**
- When GPT-4o returns an answer with no citations from retrieved chunks on attempt 1, `generate_answer` re-prompts once
- The second attempt result (pass or fail) is what's returned
- Two grounding failures → `was_declined=True`
- Both grounding failure events are logged as structured JSON
- `mypy papertrail/generate.py` exits 0

**Source:** FR-10, FR-11, spec § Citation Enforcement + Retry

**Verify:**
```bash
mypy papertrail/generate.py
ruff check papertrail/generate.py
# Manual test: query on a topic not in the corpus → should return declined, not hallucinated answer
papertrail query "What did Shakespeare say about neural networks?"
```

---

## Phase 3 — Evaluation, Observability & CI

### Task 11 — Langfuse Tracing

**Goal:** Implement `papertrail/tracing.py` with Langfuse span helpers, and instrument `retrieve.py` and `generate.py` so every pipeline step is traced end-to-end in Langfuse.

**Context:** FR-14 requires that every request captures: chunks retrieved (with scores), reranker input/output, exact prompt, response text, token counts, and latency per step. Langfuse v3 (self-hosted, running in Docker Compose) is the tracing backend. The Langfuse Python SDK wraps functions as spans using decorators or context managers.

**Dependencies:** Tasks 07, 08, 09, 10. Langfuse services must be running (Task 03).

**Relevant files:**
- Create: `papertrail/tracing.py`
- Modify: `papertrail/retrieve.py`, `papertrail/generate.py`

**Proposed approach:**

**`tracing.py`:**

Initialize the Langfuse client once:
```python
from langfuse import Langfuse
def get_langfuse(settings: Settings) -> Langfuse:
    return Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        host=settings.langfuse_host,
    )
```

Add a one-paragraph comment on Langfuse: it's an open-source LLM observability platform. A "trace" represents one end-to-end request; "spans" are the individual steps within it (retrieval, reranking, generation). Each span records inputs, outputs, tokens, latency, and arbitrary metadata. This is the AI equivalent of distributed tracing (OpenTelemetry) for traditional services.

Provide a context manager `pipeline_trace(question: str, settings: Settings)` that creates a root trace and yields a `langfuse.client.StatefulTraceClient` for adding child spans.

**`retrieve.py` modifications:**
- Accept an optional `trace` parameter in `retrieve()`, `retrieve_bm25()`, `retrieve_semantic()`, `rerank()`
- When `trace` is provided, create spans: record input (query, top_k), output (chunk IDs and scores), latency

**`generate.py` modifications:**
- Accept an optional `trace` parameter in `generate_answer()`
- Create a span for the GPT-4o call: record the exact prompt sent, response text, token counts (prompt_tokens, completion_tokens), prompt version from `answer.yaml`, latency

**`cli.py` modification:**
- Wrap the `query` command's execution in `pipeline_trace()`
- Pass the trace object through to `retrieve()` and `generate_answer()`

If `LANGFUSE_PUBLIC_KEY` is not set or Langfuse is unreachable, tracing should fail silently (log a warning but not crash the pipeline). Tracing is observability infrastructure — it must not be on the critical path.

**Acceptance criteria:**
- After running `papertrail query "..."`, a new trace appears in Langfuse at `http://localhost:3000`
- The trace shows spans for: BM25 retrieval, semantic retrieval, reranking, GPT-4o generation
- Each span shows input, output, and duration
- The generation span shows token counts and prompt version
- If Langfuse is unreachable, `papertrail query` still returns an answer (tracing fails silently with a log warning)

**Source:** FR-14, FR-15, spec § Tracing

**Verify:**
```bash
mypy papertrail/tracing.py papertrail/retrieve.py papertrail/generate.py
papertrail query "What is RLHF?"
# Open http://localhost:3000 → Traces → verify new trace with spans
```

---

### Task 12 — Eval Pipeline + generate-eval Command

**Goal:** Implement `papertrail/eval.py` (ragas faithfulness + relevance, JSON report), `tests/test_eval.py`, and the `generate-eval` CLI subcommand.

**Context:** FR-12 requires a golden dataset of 50–100 verified Q&A pairs. FR-13 requires an offline eval script. FR-16/17 require the eval to run in CI and fail on quality regression. `generate-eval` is the tool for building the golden dataset without purely manual effort: GPT-4o proposes Q&A pairs, the user approves them via CLI prompt.

**Dependencies:** Tasks 04, 08, 09 (retrieve and generate must work to run eval end-to-end). Task 05 (prompt file).

**Relevant files:**
- Create: `papertrail/eval.py`, `tests/test_eval.py`
- Modify: `papertrail/cli.py` (add `eval` and `generate-eval` commands)

**Proposed approach:**

**`eval.py`:**

`run_eval(dataset_path: str, settings: Settings, output_path: str) -> EvalReport`
- Load `EvalSample` list from JSON at `dataset_path`
- If fewer than 10 samples: log warning `{"event": "eval_skipped", "reason": "insufficient_samples"}`, return early with `passed=True` (don't block CI on an empty dataset)
- For each sample: run `retrieve()` + `generate_answer()` to produce a live answer
- Build a ragas `Dataset` from (question, answer, retrieved_contexts, expected_answer) tuples
- Add a one-paragraph comment on ragas: it's an evaluation framework specifically designed for RAG systems. It measures faithfulness (are the answer's claims supported by retrieved context?) and answer relevancy (is the answer on-topic for the question?) using an LLM judge (GPT-4o in this project). Both metrics return a float in [0,1].
- Call `ragas.evaluate(dataset, metrics=[faithfulness, answer_relevancy])`
- Build `EvalReport` from the results
- Write JSON report to `output_path`
- If `GITHUB_STEP_SUMMARY` env var is set, append a Markdown summary table to that file (for GitHub Actions job summary rendering)
- Return `EvalReport`

`generate_eval_pairs(num_pairs: int, settings: Settings, output_path: str) -> None`
- Sample `num_pairs * 3` random chunks from ChromaDB (over-sample so there's variety after rejection)
- For each sampled chunk, call GPT-4o: "Given this passage from an AI research paper, write one specific question a researcher might ask and the correct answer, grounded only in this passage. Format: {question: ..., expected_answer: ...}"
- Present each proposed pair to the user with `typer.confirm()` and the text displayed
- Approved pairs are appended to `output_path` as `EvalSample` objects with `approved_at = datetime.utcnow()`
- Stop when `num_pairs` pairs are approved or the sample pool is exhausted

**`test_eval.py`:**
- `test_eval_report_passed_flag`: an `EvalReport` with `faithfulness_score=0.9` and `threshold=0.8` has `passed=True`
- `test_eval_report_failed_flag`: `faithfulness_score=0.7`, `threshold=0.8` → `passed=False`
- `test_eval_json_output`: `run_eval()` writes valid JSON to the output path (mock ragas and retrieve/generate)
- `test_eval_skips_insufficient_samples`: fewer than 10 samples → returns `passed=True` with warning logged

**`cli.py` additions:**
```
@app.command()
def eval(dataset: Path, threshold: float, output: Path): ...

@app.command("generate-eval")
def generate_eval(num_pairs: int, output: Path): ...
```

**Acceptance criteria:**
- `papertrail eval --dataset data/golden_eval.json --output eval-report.json` produces valid JSON when the dataset has ≥ 10 entries
- `eval-report.json` matches the `EvalReport` schema
- `papertrail generate-eval --num-pairs 3` prompts for 3 approvals and appends approved pairs to `data/golden_eval.json`
- `pytest tests/test_eval.py` passes without real services
- `mypy papertrail/eval.py` exits 0

**Source:** FR-12, FR-13, FR-16, FR-17, NFR-06, spec § Evaluation, § generate-eval

**Verify:**
```bash
pytest tests/test_eval.py -v
mypy papertrail/eval.py
ruff check papertrail/eval.py
papertrail eval --dataset data/golden_eval.json --output /tmp/report.json
cat /tmp/report.json | python -m json.tool
```

---

### Task 13 — GitHub Actions CI Pipeline

**Goal:** Create `.github/workflows/ci.yml` that runs lint → typecheck → test → eval gate on every pull request.

**Context:** FR-16 requires the eval to run automatically on PRs. FR-17 requires the build to fail if faithfulness drops below 0.8. NFR-08 requires ruff and mypy in CI. NFR-09 requires 70% test coverage. The eval step requires `OPENAI_API_KEY` as a GitHub Actions secret.

**Dependencies:** All code tasks complete (Tasks 02–12). `data/golden_eval.json` must have ≥ 10 approved entries before the eval gate is meaningful.

**Relevant files:**
- Create: `.github/workflows/ci.yml`

**Proposed approach:**

```yaml
name: CI
on:
  pull_request:
    branches: [main]

jobs:
  ci:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
          cache: "pip"
      - name: Install dependencies
        run: pip install -e ".[dev]"
      - name: Lint
        run: ruff check .
      - name: Type check
        run: mypy papertrail/
      - name: Test
        run: pytest tests/ --cov=papertrail --cov-fail-under=70
      - name: Eval gate
        env:
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
          # Point at localhost — no Docker services in CI; use mocked ChromaDB
          CHROMA_HOST: localhost
          OLLAMA_BASE_URL: http://localhost:11434
          LANGFUSE_PUBLIC_KEY: ci-placeholder
          LANGFUSE_SECRET_KEY: ci-placeholder
        run: |
          papertrail eval \
            --dataset data/golden_eval.json \
            --threshold 0.8 \
            --output eval-report.json
      - name: Upload eval report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: eval-report
          path: eval-report.json
      - name: Job summary
        if: always()
        run: cat eval-report.json >> $GITHUB_STEP_SUMMARY
```

Note: the eval step in CI runs `retrieve` and `generate` via the real OpenAI API but uses mocked/pre-built ChromaDB data. Add a fixture in `tests/conftest.py` that populates an in-process ChromaDB instance from `data/golden_eval.json` source arxiv IDs. The eval CLI command should accept an `--offline` flag that skips the live `retrieve()` call and uses stored context from `golden_eval.json` directly — this is the safe CI mode.

Add a comment in `ci.yml` explaining the eval gate: why failing CI on faithfulness regression is the right call (treat AI quality like a test suite — silent degradation is worse than a broken build).

**Acceptance criteria:**
- `ci.yml` triggers on pull requests to `main`
- Steps run in order: lint → typecheck → test → eval
- Any step failure blocks the PR
- Eval report is uploaded as an artifact regardless of pass/fail
- `data/golden_eval.json` with fewer than 10 entries → CI logs warning and passes (does not fail)

**Source:** FR-16, FR-17, NFR-08, NFR-09, spec § GitHub Actions CI

**Verify:**
```bash
# Validate YAML syntax locally:
python -c "import yaml; yaml.safe_load(open('.github/workflows/ci.yml'))"
# Run the steps locally to confirm they pass:
ruff check .
mypy papertrail/
pytest tests/ --cov=papertrail --cov-fail-under=70
```

---

### Task 14 — Terraform Infra Scaffold

**Goal:** Create `infra/main.tf` and `infra/variables.tf` with AWS provider configuration and documented TODO blocks for each planned resource. No real AWS resources are provisioned.

**Context:** NFR-03 requires the cloud deployment to be fully Terraform-managed. In v1, only the scaffold is needed — actual resources are out of scope. The scaffold documents the planned cloud architecture and gives a clear starting point for Phase 4.

**Dependencies:** Task 01 (directory structure).

**Relevant files:**
- Create: `infra/main.tf`, `infra/variables.tf`
- Modify: `infra/README.md`

**Proposed approach:**

**`infra/variables.tf`:**
```hcl
variable "aws_region" {
  description = "AWS region for all resources"
  type        = string
  default     = "us-east-1"
}

variable "db_instance_class" {
  description = "RDS instance class for pgvector (vector store in cloud deployment)"
  type        = string
  default     = "db.t3.medium"
}

variable "app_image_tag" {
  description = "Docker image tag for the papertrail application container"
  type        = string
  default     = "latest"
}
```

**`infra/main.tf`:**
```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

# TODO (Phase 4): S3 bucket for storing ingested paper text
# resource "aws_s3_bucket" "papers" { ... }

# TODO (Phase 4): RDS instance with pgvector extension (replaces local ChromaDB)
# resource "aws_db_instance" "vector_store" {
#   engine         = "postgres"
#   engine_version = "16"
#   instance_class = var.db_instance_class
#   ...
# }

# TODO (Phase 4): ECS cluster + task definition for papertrail application
# resource "aws_ecs_cluster" "papertrail" { ... }

# TODO (Phase 4): CloudWatch log group (replaces local Langfuse for prod observability)
# resource "aws_cloudwatch_log_group" "papertrail" { ... }

# TODO (Phase 4): IAM role for ECS task (access to S3 + RDS)
# resource "aws_iam_role" "papertrail_task" { ... }
```

`infra/README.md`: explain that this scaffold represents the planned AWS architecture, list the resources to be provisioned in Phase 4, and document the design rationale (pgvector on RDS instead of a managed vector DB — cost vs. simplicity trade-off).

**Acceptance criteria:**
- `terraform validate` passes in `infra/` (requires Terraform installed; acceptable to skip if not available — verify YAML/HCL syntax manually)
- All planned resources are documented as TODO comments with enough context to implement
- No actual AWS resources are created (`terraform plan` shows no changes)
- `infra/README.md` explains what will be built in Phase 4

**Source:** NFR-03, spec § Infra Scaffold

**Verify:**
```bash
cd infra && terraform init && terraform validate
# OR if terraform not installed:
cat infra/main.tf  # verify TODO blocks are present
```

---

## Documentation

### Task 15 — README

**Goal:** Write the full `README.md` — architecture diagram, prerequisites, quick start, CLI reference, design decisions, and project structure.

**Context:** NFR-04 requires the README to cover architecture, setup, and design decisions. The goal is that someone unfamiliar with the project can run it locally in under 15 minutes (success metric from REQUIREMENTS.md). The README should explain *why* the project is built the way it is, not just *what* it does — the design decisions are as important as the code.

**Dependencies:** All implementation tasks complete.

**Relevant files:**
- Modify: `README.md`

**Proposed approach:**

Sections:
1. **What this is** — one paragraph: production RAG over ArXiv papers, what makes it different from demo projects (eval gates, tracing, CI)
2. **Architecture** — Mermaid diagram showing: ArXiv API → ingest → Ollama (embed) → ChromaDB; query → BM25 index + ChromaDB → RRF → cross-encoder → GPT-4o → answer; Langfuse receiving traces from retrieve + generate
3. **Prerequisites** — Docker + Docker Compose, Python 3.11+, OpenAI API key, (optionally) AWS account for Phase 4
4. **Quick Start** — numbered steps: clone → copy `.env.example` to `.env` → fill in `OPENAI_API_KEY` → `docker compose up` → `pip install -e .` → `papertrail ingest --limit 10` → `papertrail query "..."`
5. **CLI Reference** — table of all commands and flags
6. **Design Decisions** — brief explanations of the 5 key choices (no LangChain, bm25s, Langfuse v3, RRF, tiktoken). One paragraph each. Cross-reference the spec for deeper rationale.
7. **Project Structure** — annotated directory tree
8. **Running Tests** — `pytest` command with expected output
9. **CI Pipeline** — diagram of the CI steps and what each gate checks
10. **Phase 4 (Cloud Deployment)** — brief note that `infra/` contains the Terraform scaffold and what it will provision

Note: Mermaid diagrams render natively on GitHub. Use `\`\`\`mermaid` blocks.

**Acceptance criteria:**
- `docker compose up` + `papertrail ingest --limit 10` + `papertrail query "..."` succeeds by following only the README (no prior context needed)
- Architecture diagram renders in the GitHub preview
- Design decisions section explains all 5 locked choices from the spec
- Total time to follow Quick Start ≤ 15 minutes on a fresh machine with Docker installed

**Source:** NFR-04, REQUIREMENTS.md § Success Metrics

**Verify:**
```bash
# Fresh clone simulation: follow README Quick Start from step 1
# Open README.md on GitHub to confirm Mermaid renders
```

---

## Summary Table

| Task | Phase | File(s) | Depends on | Est. complexity |
|------|-------|---------|------------|-----------------|
| 01 | Foundation | CLAUDE.md, LICENSE, .gitignore, README skeleton | — | Low |
| 02 | Foundation | pyproject.toml, .env.example | 01 | Low |
| 03 | Foundation | docker-compose.yml | 01 | Medium |
| 04 | Phase 1 | papertrail/config.py | 02 | Medium |
| 05 | Phase 1 | prompts/answer.yaml | 04 | Low |
| 06 | Phase 1 | papertrail/ingest.py, tests/test_ingest.py | 02, 03, 04, 05 | Medium |
| 07 | Phase 1 | papertrail/retrieve.py | 02, 04 | Low |
| 08 | Phase 1 | papertrail/generate.py, papertrail/cli.py | 04, 05, 06, 07 | Medium |
| 09 | Phase 2 | papertrail/retrieve.py (extend), papertrail/ingest.py (extend), tests/test_retrieve.py | 06, 07 | High |
| 10 | Phase 2 | papertrail/generate.py (extend) | 08 | Low |
| 11 | Phase 3 | papertrail/tracing.py, retrieve.py (extend), generate.py (extend) | 07, 08, 09, 10 | Medium |
| 12 | Phase 3 | papertrail/eval.py, tests/test_eval.py, cli.py (extend) | 04, 08, 09 | High |
| 13 | Phase 3 | .github/workflows/ci.yml | 02–12 | Medium |
| 14 | Phase 3 | infra/main.tf, infra/variables.tf | 01 | Low |
| 15 | Docs | README.md | All | Medium |
