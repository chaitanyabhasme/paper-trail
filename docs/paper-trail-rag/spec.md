# Spec: paper-trail — Production RAG System over ArXiv Papers

**Feature slug:** `paper-trail-rag`
**Author:** Chaitanya Bhasme
**Date:** 2026-05-25
**Status:** Draft — awaiting approval before implementation

---

## What

`paper-trail` is a production-grade Retrieval Augmented Generation (RAG) system that ingests AI research papers from ArXiv, answers questions about them with inline citations, and ships a full observability and evaluation layer baked in from the start. It applies the same operational discipline used in production infrastructure — tracing, quality gates, CI failures on regression, versioned config — to an AI system, treating the RAG pipeline as a service rather than a script.

---

## Context

Most RAG systems start as demos: they retrieve chunks and generate answers, but have no evaluation harness, no tracing, and no quality gates. There is no way to tell whether the system reliably produces correct answers or degrades silently when a prompt or retrieval change is made. This project closes that gap.

The project is built in three phases, each adding a layer that separates a demo from a production system:

- **Phase 1** — Core RAG pipeline: ingest papers, embed chunks, retrieve, generate answers with citations.
- **Phase 2** — Hybrid retrieval + re-ranking: BM25 + semantic search fused with RRF, cross-encoder reranking, citation enforcement with retry.
- **Phase 3** — Eval, observability, CI gating: Langfuse tracing, ragas evaluation, GitHub Actions CI that fails on quality regression.

The secondary goal is that the repo itself is a learning resource — every major decision is explained in code comments and in this document.

**Today:** The repo contains only `REQUIREMENTS.md`, `subtitle_file.txt`, and `prompts/scaffold.md`. Nothing has been built yet.

---

## Requirements

All requirements are sourced from `REQUIREMENTS.md`. They are repeated here for self-containment with their original IDs.

### Functional

| ID | Phase | Requirement |
|----|-------|-------------|
| FR-01 | 1 | Ingest ArXiv papers via public API, filtered by configurable categories (default: `cs.AI`, `cs.LG`) |
| FR-02 | 1 | Chunk papers into 500–800 token segments with 100-token overlap |
| FR-03 | 1 | Embed chunks with a configurable model; store in ChromaDB locally |
| FR-04 | 1 | Retrieve top-k relevant chunks per query (k configurable, default 5) |
| FR-05 | 1 | Generate answers using GPT-4o with inline citations (title, authors, ArXiv ID, chunk reference) |
| FR-06 | 1 | Explicitly decline to answer when retrieved chunks do not support a response |
| FR-07 | 1 | All prompts stored in versioned YAML files, not hardcoded |
| FR-08 | 2 | Hybrid retrieval: BM25 keyword search + vector semantic search, fused with RRF |
| FR-09 | 2 | Cross-encoder re-ranker rescores retrieved chunks before passing to the LLM |
| FR-10 | 2 | Citation enforcement: log a warning when the answer is not grounded in retrieved chunks |
| FR-11 | 2 | Retry: re-prompt GPT-4o once on invalid or unsupported output before failing gracefully |
| FR-12 | 3 | Golden evaluation dataset of 50–100 verified Q&A pairs stored at `data/golden_eval.json` |
| FR-13 | 3 | Offline eval script measures faithfulness and answer relevance on the golden dataset |
| FR-14 | 3 | Every request is traced end-to-end via Langfuse (chunks, reranker output, prompt, response, tokens, latency per step) |
| FR-15 | 3 | Metrics dashboard tracks P50/P95 latency, cost per request (USD), citation coverage rate, failure rate |
| FR-16 | 3 | Eval script runs on every pull request via GitHub Actions |
| FR-17 | 3 | CI fails (PR blocked) if faithfulness score drops below configurable threshold (default 0.8) |
| FR-18 | 3 | Prompt files and config files are versioned in Git alongside application code |

### Non-Functional

| ID | Requirement |
|----|-------------|
| NFR-01 | CLI response within 10 seconds on a machine with no GPU |
| NFR-02 | Full local stack starts with `docker compose up` (single command) |
| NFR-03 | AWS deployment fully Terraform-managed — no manual console steps (scaffold only in v1) |
| NFR-04 | README includes architecture diagram, setup instructions, design decisions |
| NFR-05 | All secrets via environment variables — nothing hardcoded |
| NFR-06 | Eval script produces structured JSON report renderable as a GitHub Actions job summary |
| NFR-07 | Structured JSON logging to stdout |
| NFR-08 | Python 3.11+, passes `ruff` linting and `mypy` type checking in CI |
| NFR-09 | Test coverage ≥ 70% for core retrieval and eval logic |
| NFR-10 | Public GitHub repo under MIT license |

---

## Design

### Repository Layout

```
paper-trail/
├── CLAUDE.md                      # AI assistant conventions for this repo
├── REQUIREMENTS.md                # Product requirements (already exists)
├── README.md                      # Architecture diagram, setup, design decisions
├── LICENSE                        # MIT
├── .gitignore
├── .env.example                   # All required env vars documented, no secrets
├── docker-compose.yml             # ChromaDB + Langfuse v3 stack + Ollama
├── pyproject.toml                 # Dependencies, ruff + mypy + pytest config
│
├── papertrail/                    # Main Python package
│   ├── __init__.py
│   ├── cli.py                     # typer app: ingest, query, eval, generate-eval
│   ├── config.py                  # Pydantic-settings: loads all config from env vars
│   ├── ingest.py                  # ArXiv fetch → chunking → embedding → ChromaDB
│   ├── retrieve.py                # BM25 + semantic hybrid retrieval + cross-encoder reranking
│   ├── generate.py                # GPT-4o answer generation with citation enforcement + retry
│   ├── eval.py                    # Ragas faithfulness + relevance, JSON report output
│   └── tracing.py                 # Langfuse decorator helpers
│
├── prompts/
│   ├── scaffold.md                # Already exists
│   └── answer.yaml                # Versioned prompt for answer generation
│
├── data/
│   └── golden_eval.json           # 50–100 verified Q&A pairs (populated via generate-eval)
│
├── infra/                         # Terraform scaffold — AWS resources are TODOs
│   ├── main.tf
│   ├── variables.tf
│   └── README.md
│
├── .github/
│   └── workflows/
│       └── ci.yml                 # lint → typecheck → test → eval gate
│
└── tests/
    ├── __init__.py
    ├── test_ingest.py
    ├── test_retrieve.py
    └── test_eval.py
```

---

### Data Models

These are the core types shared across modules. All defined in `papertrail/config.py` as Pydantic models so they are validated and type-checked everywhere.

```python
# A single ingested paper from ArXiv
class Paper(BaseModel):
    arxiv_id: str           # e.g. "2301.07041"
    title: str
    authors: list[str]
    abstract: str
    url: str                # canonical ArXiv URL
    published: datetime
    categories: list[str]

# A chunk of text derived from a paper
class Chunk(BaseModel):
    chunk_id: str           # f"{arxiv_id}-{chunk_index}"
    arxiv_id: str
    title: str              # paper title, included for citation generation
    authors: list[str]
    text: str
    token_count: int
    chunk_index: int        # position within the paper

# The result of a single query
class QueryResult(BaseModel):
    question: str
    answer: str
    citations: list[str]    # ["ArXiv:2301.07041 — Title", ...]
    retrieved_chunks: list[Chunk]
    was_declined: bool      # True if system declined to answer
    latency_ms: int
    tokens_used: int

# One entry in the golden evaluation dataset
class EvalSample(BaseModel):
    id: str
    question: str
    expected_answer: str
    source_arxiv_ids: list[str]
    approved_at: datetime

# Output of the eval script
class EvalReport(BaseModel):
    faithfulness_score: float
    answer_relevancy_score: float
    samples_evaluated: int
    passed: bool            # True if faithfulness >= threshold
    threshold: float
    generated_at: datetime
```

---

### Configuration (`config.py`)

All config is loaded via `pydantic-settings` from environment variables. This means `.env` files work locally and actual env vars work in CI and Docker.

```python
class Settings(BaseSettings):
    # LLM
    openai_api_key: str
    openai_model: str = "gpt-4o"

    # Embeddings (Ollama)
    ollama_base_url: str = "http://ollama:11434"
    embedding_model: str = "nomic-embed-text"

    # Vector store (ChromaDB)
    chroma_host: str = "chromadb"
    chroma_port: int = 8000
    chroma_collection: str = "arxiv_papers"

    # Retrieval
    top_k: int = 5
    bm25_weight: float = 0.5       # weight for BM25 in RRF fusion

    # ArXiv ingestion
    arxiv_categories: list[str] = ["cs.AI", "cs.LG"]
    arxiv_max_papers: int = 500

    # Langfuse tracing
    langfuse_public_key: str
    langfuse_secret_key: str
    langfuse_host: str = "http://langfuse-web:3000"

    # Evaluation
    faithfulness_threshold: float = 0.8
    eval_dataset_path: str = "data/golden_eval.json"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")
```

Prompt files are loaded separately from `prompts/answer.yaml` and accessed via a `load_prompt(name: str) -> dict` helper. Prompts are **never** constructed by f-strings in application code.

---

### Phase 1 — Core RAG Pipeline

#### Ingestion (`ingest.py`)

**ArXiv API → Chunking → Embedding → ChromaDB**

1. Fetch papers using the `arxiv` Python package (search by category, sorted by `submittedDate`, limited to `arxiv_max_papers`).
2. Chunk each paper's abstract + body text using `tiktoken` with the `cl100k_base` encoding (the encoding used by GPT-4o). Chunk size: 500–800 tokens, overlap: 100 tokens.
3. Embed each chunk by calling the Ollama REST API at `POST /api/embeddings` with `model: nomic-embed-text`.
4. Store chunks in ChromaDB via `chromadb.HttpClient`, with metadata: `arxiv_id`, `title`, `authors`, `chunk_index`.

**Why `tiktoken` for chunking?** Token counts are model-specific. Using the same tokenizer as GPT-4o ensures chunks fit cleanly in the context window and token-count estimates in FR-15 are accurate.

**Why Ollama for embeddings instead of the OpenAI API?** Cost. Embedding 500 papers × ~10 chunks each = ~5,000 API calls every time the corpus is refreshed. `nomic-embed-text` via Ollama is free, runs locally, and produces embeddings of comparable quality for semantic search.

#### Retrieval (`retrieve.py`) — Phase 1 (semantic only)

For Phase 1, retrieval is semantic-only:
1. Embed the user's query using the same Ollama endpoint.
2. Query ChromaDB for the top-k most similar chunks by cosine distance.
3. Return the chunks with their metadata.

Phase 2 upgrades this to hybrid retrieval (see below).

#### Answer Generation (`generate.py`)

1. Load the versioned prompt from `prompts/answer.yaml`.
2. Format the prompt: inject the retrieved chunks as context, include their arxiv IDs and titles.
3. Call GPT-4o via the OpenAI Python SDK.
4. Parse the response, extract inline citations.
5. **Citation enforcement (FR-06):** if the answer contains no citations traceable to retrieved chunks, decline explicitly: *"I cannot answer this based on the available papers."*

The prompt instructs GPT-4o to answer only from context and to cite sources in `[ArXiv:XXXX.XXXXX]` format. This is enforced both in the prompt and in post-processing.

**Why versioned YAML prompts?** A prompt is part of the system. Changing it changes system behavior as surely as changing code. By storing prompts in Git, every prompt change is visible in `git diff`, reviewable in PRs, and can be rolled back. This is standard practice in production AI teams and makes prompt changes as auditable as code changes.

#### CLI (`cli.py`)

```
papertrail ingest [--categories TEXT...] [--limit INT]
papertrail query TEXT [--top-k INT]
```

---

### Phase 2 — Hybrid Retrieval + Re-ranking

#### Hybrid Retrieval (`retrieve.py` extended)

Two retrieval strategies run in parallel, then their results are fused:

1. **BM25 (keyword search):** `bm25s` library. At ingest time, a BM25 index is built over the chunk texts and persisted to disk. At query time, BM25 returns a ranked list of chunks.
2. **Semantic search:** ChromaDB cosine similarity (same as Phase 1).
3. **Fusion:** Reciprocal Rank Fusion (RRF). For each chunk, its RRF score is `1 / (k + rank_bm25) + 1 / (k + rank_semantic)` where `k=60` is the standard constant. The top-k chunks by RRF score are forwarded to the reranker.

**Why RRF instead of weighted score combination?** RRF is rank-based, not score-based, so it doesn't require normalizing BM25 scores (which are unbounded) against cosine similarities (which are bounded to [0,1]). It requires no tuning and has been shown to match or outperform weighted combinations in most settings.

#### Cross-Encoder Reranker (`retrieve.py` continued)

After fusion, the top-k×2 candidates are passed to `cross-encoder/ms-marco-MiniLM-L-6-v2` from `sentence-transformers`. The cross-encoder scores each (query, chunk) pair jointly — unlike bi-encoders, it sees both texts together, giving more accurate relevance judgments. The top-k chunks by cross-encoder score are returned.

**Why not a bi-encoder for reranking?** The ChromaDB retrieval already uses a bi-encoder (nomic-embed-text) for speed. The cross-encoder is slower but more accurate, and we only run it over the pre-filtered candidate set (top k×2), not the full corpus. This two-stage retrieve-then-rerank pattern is standard in production IR systems.

#### Citation Enforcement + Retry (FR-10, FR-11)

After generation:
1. Check that every `[ArXiv:XXXX.XXXXX]` in the answer maps to a chunk that was actually retrieved.
2. If not, log a structured warning (`{"event": "citation_grounding_failure", ...}`).
3. Re-prompt once with an explicit instruction: *"Your previous answer cited sources not in the provided context. Answer only from the context below."*
4. If the second attempt also fails, return a declined response.

#### CLI additions

```
papertrail generate-eval [--num-pairs INT] [--output PATH]
```

---

### Phase 3 — Evaluation, Observability & CI

#### Tracing (`tracing.py`)

Every function in `retrieve.py` and `generate.py` is decorated with Langfuse spans. For each request, Langfuse records:
- Which chunks were retrieved (with scores)
- Reranker input/output
- Exact prompt sent to GPT-4o
- Response text
- Token counts (prompt + completion)
- Latency per step

**Why Langfuse v3 (self-hosted)?** Langfuse is open source and can run entirely in Docker Compose with no account or usage limits. This means the system remains fully reproducible for anyone who clones it, and tracing data stays local. LangSmith requires an account; Langfuse does not.

**Important:** Langfuse v3 is a 6-service stack (see Docker Compose section). This is heavier than Langfuse v2 but is the current supported version.

#### Evaluation (`eval.py`)

Uses `ragas` to measure two metrics on the golden dataset:

1. **Faithfulness:** Are the claims in the generated answer supported by the retrieved chunks? Computed by ragas as: *number of claims in answer that can be inferred from retrieved context / total claims in answer*.
2. **Answer Relevancy:** Is the answer relevant to the question? Computed by ragas by generating back-questions from the answer and measuring similarity to the original question.

Both metrics require an LLM judge — this uses GPT-4o (same as the main pipeline). Cost per eval run over 100 samples is approximately $0.05–$0.15.

Output: structured JSON report written to the path specified by `--output` (default: `eval-report.json`). This report is also rendered as a GitHub Actions job summary via the `$GITHUB_STEP_SUMMARY` env var.

#### Generate-Eval Subcommand

`papertrail generate-eval` proposes Q&A pairs for human review:
1. Sample `--num-pairs` chunks from ChromaDB (random, across different papers).
2. Ask GPT-4o to generate a question and expected answer grounded in that chunk.
3. Present each pair to the user via CLI with approve/reject/skip prompt.
4. Approved pairs are appended to `data/golden_eval.json` with an `approved_at` timestamp.

This is how the golden dataset is built without purely manual effort, while keeping human verification in the loop.

#### GitHub Actions CI (`.github/workflows/ci.yml`)

```
on: [pull_request]

jobs:
  ci:
    steps:
      1. ruff check .                             # lint
      2. mypy papertrail/                         # type check
      3. pytest tests/ --cov=papertrail \
              --cov-fail-under=70                 # unit tests + coverage gate
      4. papertrail eval \
              --dataset data/golden_eval.json \
              --threshold 0.8 \
              --output eval-report.json           # quality gate
      5. Render eval-report.json as job summary
```

The eval step requires `OPENAI_API_KEY` to be set as a GitHub Actions secret.

**Why fail the build on faithfulness regression?** Because a prompt change or retrieval change that silently degrades answer quality is just as bad as a code change that breaks a unit test. This makes AI system quality a first-class CI concern, not something you notice weeks later from user complaints.

---

### Docker Compose Services

```yaml
services:
  # Vector store — stores chunk embeddings
  chromadb:
    image: chromadb/chroma:1.5.9
    ports: ["8000:8000"]
    volumes: ["chroma_data:/chroma/chroma"]

  # Embedding model — nomic-embed-text pulled on first startup
  ollama:
    image: ollama/ollama:latest
    ports: ["11434:11434"]
    volumes: ["ollama_data:/root/.ollama"]

  # Init container — pulls the embedding model into the Ollama volume
  ollama-pull:
    image: ollama/ollama:latest
    depends_on: [ollama]
    entrypoint: ["ollama", "pull", "nomic-embed-text"]
    environment:
      OLLAMA_HOST: http://ollama:11434

  # Langfuse v3 — 6 services required by the current architecture
  langfuse-web:
    image: langfuse/langfuse:3
    ports: ["3000:3000"]
    depends_on: [postgres, redis, clickhouse, minio]

  langfuse-worker:
    image: langfuse/langfuse-worker:3
    depends_on: [langfuse-web]

  postgres:
    image: postgres:17
    environment: {POSTGRES_DB: langfuse, POSTGRES_USER: langfuse, POSTGRES_PASSWORD: langfuse}

  redis:
    image: redis:7

  clickhouse:
    image: clickhouse/clickhouse-server:24

  minio:
    image: minio/minio
    command: server /data
```

**Why is Langfuse v3 so complex?** Langfuse v3 replaced v2's single-process architecture with a microservice model to handle scale. For a local dev environment this is heavier than necessary, but v2 is no longer maintained. The benefit is that the local setup matches how you'd deploy it on AWS (the same containers, just on ECS or EC2).

---

### Prompt File Format (`prompts/answer.yaml`)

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

Prompt variables `{context}` and `{question}` are filled at runtime. The prompt file is loaded by `config.py` and its version is logged with every Langfuse trace so prompt changes are auditable.

---

### Infra Scaffold (`infra/`)

`infra/main.tf` contains:
- AWS provider configuration
- TODO blocks for: RDS (pgvector), ECS cluster, S3 bucket for paper storage, CloudWatch log group, IAM roles
- No actual resources created until Phase 4 (cloud deployment, out of scope for v1)

`infra/variables.tf` declares `aws_region`, `db_instance_class`, `app_image_tag` as typed variables with descriptions.

---

## Decisions

### 1. No LangChain

**Choice:** Direct Python using the OpenAI SDK, ChromaDB client, and Ollama REST API — no LangChain.

**Alternatives considered:** LangChain 1.3.1 (with `langchain-openai` and `langchain-community` for ChromaDB integration), which would provide pre-built retriever abstractions and chain orchestration.

**Why not LangChain:** LangChain abstracts the retrieval and generation steps behind framework-specific objects, which makes the code shorter but harder to understand and debug. Writing the BM25 fusion, reranking, and citation enforcement explicitly makes every design decision visible. LangChain also moves fast and has a history of breaking changes.

**Reversible?** Yes — LangChain can be added later without changing the external interface.

---

### 2. BM25 library: `bm25s` over `rank-bm25`

**Choice:** `bm25s` for BM25 keyword search.

**Alternatives considered:** `rank-bm25` (0.2.2), which is the most-referenced BM25 library in tutorials but has had no releases in over 12 months and shows low maintenance activity.

**Why `bm25s`:** Actively maintained, faster (uses NumPy/SciPy vectorization), and supports index persistence out of the box. API surface is simple enough that swapping it later is a one-file change.

**Reversible?** Yes.

---

### 3. Langfuse v3 (6 services) over Langfuse v2 (single service)

**Choice:** Langfuse v3.

**Alternatives considered:** Langfuse v2 via the legacy Docker Compose, which runs as a single service with a simpler setup.

**Why v3:** v2 is no longer maintained. Running deprecated software in a system that prioritises production discipline is inconsistent with the project's goals.

**Implication:** The `docker-compose.yml` includes 6 Langfuse-related services. First `docker compose up` will take 2–4 minutes while images are pulled. This is noted prominently in the README.

**Reversible?** Switching to v2 is possible but not recommended.

---

### 4. RRF for hybrid search fusion over weighted score combination

**Choice:** Reciprocal Rank Fusion (RRF, k=60).

**Alternatives considered:** Linear weighted combination of normalized BM25 and cosine similarity scores (requires tuning the weight `α`).

**Why RRF:** No hyperparameters to tune. Rank-based, so it handles the incompatible score scales of BM25 (unbounded) and cosine similarity ([0,1]) without normalization. Well-established in the IR literature with consistently good results out of the box.

**Reversible?** Yes — the fusion step is isolated to a single function in `retrieve.py`.

---

### 5. `tiktoken` (`cl100k_base`) for token counting

**Choice:** `tiktoken` with the `cl100k_base` encoding (the GPT-4o tokenizer).

**Why:** Token-accurate chunking ensures that chunks fit within GPT-4o's context window and that the token counts reported in FR-15 match what OpenAI actually charges. Rough word-count or character-count chunking leads to subtle overflows and inaccurate cost estimates.

**Reversible?** Yes.

---

### 6. `Assumption:` ChromaDB in-process vs. server mode

The spec assumes ChromaDB runs as an HTTP server (via Docker Compose) and the Python code uses `chromadb.HttpClient`. This is production-representative and means the same client code works locally and on AWS (pointing at pgvector requires a different client, but the interface is the same shape).

If ChromaDB is not available when running tests, tests mock the ChromaDB client (not the embedding call).

---

## Versions

| Dependency | Version | Source |
|---|---|---|
| Python | 3.11+ | [python.org](https://www.python.org/downloads/) |
| `openai` | 2.38.0 | [PyPI](https://pypi.org/project/openai/) |
| `chromadb` | 1.5.9 | [PyPI](https://pypi.org/project/chromadb/) |
| `langchain` | *(not used)* | — |
| `sentence-transformers` | 5.3.0 | [PyPI](https://pypi.org/project/sentence-transformers/) |
| `ragas` | 0.4.3 | [PyPI](https://pypi.org/project/ragas/) |
| `typer` | 0.25.1 | [PyPI](https://pypi.org/project/typer/) |
| `bm25s` | latest stable | [PyPI](https://pypi.org/project/bm25s/) |
| `tiktoken` | latest stable | [PyPI](https://pypi.org/project/tiktoken/) |
| `arxiv` (Python client) | latest stable | [PyPI](https://pypi.org/project/arxiv/) |
| `pydantic-settings` | latest stable | [PyPI](https://pypi.org/project/pydantic-settings/) |
| `langfuse` (Python SDK) | latest stable | [PyPI](https://pypi.org/project/langfuse/) |
| `ruff` | latest stable | [PyPI](https://pypi.org/project/ruff/) |
| `mypy` | latest stable | [PyPI](https://pypi.org/project/mypy/) |
| `pytest` / `pytest-cov` | latest stable | [PyPI](https://pypi.org/project/pytest/) |
| ChromaDB Docker image | `chromadb/chroma:1.5.9` | Docker Hub |
| Langfuse Docker image | `langfuse/langfuse:3` | [Docker Hub](https://hub.docker.com/r/langfuse/langfuse) |
| Ollama Docker image | `ollama/ollama:latest` | Docker Hub |
| PostgreSQL | 17 | (Langfuse dependency) |
| Redis | 7 | (Langfuse dependency) |

---

## Invariants

These must hold throughout all phases. Any change that breaks them should fail CI.

1. **No hardcoded secrets.** `git log -p` must contain no API keys, passwords, or credentials. `truffleHog` scan must pass. All secrets come from environment variables.
2. **Faithfulness ≥ 0.8** on the golden eval dataset. Enforced by the CI eval gate.
3. **No answer without a citation.** Every non-declined answer must contain at least one `[ArXiv:XXXX.XXXXX]` citation pointing to a retrieved chunk.
4. **Type checking passes.** `mypy papertrail/` must exit 0. All public functions have type annotations.
5. **Linting passes.** `ruff check .` must exit 0.
6. **Test coverage ≥ 70%** on `papertrail/retrieve.py` and `papertrail/eval.py`.

---

## Error Behavior

| Scenario | Behavior |
|---|---|
| ArXiv API returns empty results | Log structured warning, exit 0 with message "No papers found for categories [...]" |
| Ollama embedding service unreachable | Raise `ConnectionError` with message pointing to Ollama service. Ingest fails fast — do not store partial results. |
| ChromaDB unreachable | Raise `ConnectionError`. CLI exits non-zero with a clear message. |
| GPT-4o API error (5xx) | Retry once after 2 seconds. If still failing, return `QueryResult.was_declined=True` with error logged. |
| GPT-4o citation grounding failure | Re-prompt once (FR-11). If second attempt fails, return declined response. Log `citation_grounding_failure` event to Langfuse. |
| Ragas eval API error | Eval script exits non-zero. CI build fails. This is intentional — a broken eval is as bad as a broken build. |
| Missing `.env` file | `pydantic-settings` raises `ValidationError` listing all missing required fields. Never silently use defaults for secrets. |

All errors are logged as structured JSON to stdout so they are parseable by any log aggregator:

```json
{"level": "error", "event": "ollama_unreachable", "url": "http://ollama:11434", "ts": "2026-05-25T..."}
```

---

## Testing Strategy

### Unit tests (`tests/`)

| File | Tests |
|---|---|
| `test_ingest.py` | Chunking produces chunks within 500–800 token range; overlap is ~100 tokens; chunk metadata is populated correctly |
| `test_retrieve.py` | RRF fusion combines BM25 and semantic rankings correctly; cross-encoder reranking changes chunk order; top-k limit is respected |
| `test_eval.py` | EvalReport is correctly built from ragas output; `passed` flag respects threshold; JSON report is valid |

ChromaDB and Ollama calls are mocked in unit tests. The real services are only exercised in manual end-to-end testing or the CI eval gate (which runs against actual services via Docker Compose).

### Integration / end-to-end

Verified manually by:
1. `docker compose up`
2. `papertrail ingest --limit 10` (small batch for speed)
3. `papertrail query "What is attention in transformers?"`
4. Confirm answer contains at least one `[ArXiv:...]` citation
5. Open Langfuse at `http://localhost:3000`, confirm trace is visible

The CI eval gate (`papertrail eval`) is the automated proxy for end-to-end correctness. It requires a populated `data/golden_eval.json` to be meaningful — running CI before the golden dataset has ≥ 10 entries should log a warning and skip (not fail).

### Success criteria

- `docker compose up` completes without errors
- `papertrail ingest --limit 10` runs in under 5 minutes
- `papertrail query "..."` returns an answer with a citation in under 10 seconds (NFR-01)
- `pytest` passes with ≥ 70% coverage
- `ruff check .` and `mypy papertrail/` exit 0
- `papertrail eval` produces a JSON report with `faithfulness_score ≥ 0.8`

---

## Out of Scope

- Web UI or REST API (CLI only in v1)
- Fine-tuning any model
- Real-time paper ingestion (ingestion is manually triggered)
- Non-English papers
- PDF OCR (ArXiv provides text-based PDFs and abstracts)
- Actual AWS resource provisioning (infra/ is scaffolded as TODOs)
- Multi-user support or authentication
- Support for paper bodies beyond abstract (full-text extraction is a Phase 4 enhancement)
