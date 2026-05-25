"""papertrail/config.py — data models, settings, logging, and prompt loading."""

import functools
import pathlib
from datetime import datetime
from typing import Any

import structlog
import yaml
from pydantic import BaseModel, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# ---------------------------------------------------------------------------
# Structured JSON logging
#
# structlog is chosen over Python's stdlib logging because it emits
# machine-parseable JSON by default with zero per-call boilerplate. Every
# log line becomes {"level": "...", "event": "...", "ts": "..."} — the format
# CloudWatch, Splunk, and log aggregators ingest without extra parsing rules.
# Stdlib logging requires a custom Formatter and a JSON serialization step to
# produce the same output; structlog does it with three processors.
# ---------------------------------------------------------------------------
structlog.configure(
    processors=[
        structlog.stdlib.add_log_level,                          # adds "level"
        structlog.processors.TimeStamper(fmt="iso", key="ts"),   # adds "ts"
        structlog.processors.JSONRenderer(),                     # → JSON string
    ],
    wrapper_class=structlog.BoundLogger,
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
)


# ---------------------------------------------------------------------------
# Data models — shared across ingest, retrieve, generate, and eval
# ---------------------------------------------------------------------------


class Paper(BaseModel):
    arxiv_id: str
    title: str
    authors: list[str]
    abstract: str
    url: str
    published: datetime
    categories: list[str]


class Chunk(BaseModel):
    chunk_id: str       # f"{arxiv_id}-{chunk_index}"
    arxiv_id: str
    title: str          # paper title, carried through for citation generation
    authors: list[str]
    text: str
    token_count: int
    chunk_index: int    # 0-based position within the paper


class QueryResult(BaseModel):
    question: str
    answer: str
    citations: list[str]          # ["ArXiv:2301.07041 — Title", ...]
    retrieved_chunks: list[Chunk]
    was_declined: bool
    latency_ms: int
    tokens_used: int
    attempts: int = 1             # incremented on citation-grounding retry (Task 10)


class EvalSample(BaseModel):
    id: str
    question: str
    expected_answer: str
    source_arxiv_ids: list[str]
    approved_at: datetime


class EvalReport(BaseModel):
    faithfulness_score: float
    answer_relevancy_score: float
    samples_evaluated: int
    passed: bool          # True if faithfulness_score >= threshold
    threshold: float
    generated_at: datetime


# ---------------------------------------------------------------------------
# Settings — all config loaded from environment variables via pydantic-settings
# ---------------------------------------------------------------------------


class Settings(BaseSettings):
    # LLM inference
    openai_api_key: str
    openai_model: str = "gpt-4o"

    # Embeddings — Ollama serves nomic-embed-text locally.
    # Default points at the Docker Compose service name; override to
    # "http://localhost:11434" in .env when running the CLI on the host.
    ollama_base_url: str = "http://ollama:11434"
    embedding_model: str = "nomic-embed-text"

    # Vector store (ChromaDB)
    chroma_host: str = "chromadb"
    chroma_port: int = 8000
    chroma_collection: str = "arxiv_papers"

    # Retrieval
    top_k: int = 5
    bm25_weight: float = 0.5  # used by RRF fusion in Task 09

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

    # .env.example uses comma-separated strings (ARXIV_CATEGORIES=cs.AI,cs.LG).
    # Pydantic-settings expects JSON format for list fields by default, so this
    # validator handles the human-readable comma-separated form as well.
    @field_validator("arxiv_categories", mode="before")
    @classmethod
    def _parse_categories(cls, v: object) -> object:
        if isinstance(v, str):
            return [c.strip() for c in v.split(",")]
        return v


# ---------------------------------------------------------------------------
# Prompt loading
# ---------------------------------------------------------------------------

# config.py lives at papertrail/config.py; two levels up is the repo root.
_PROJECT_ROOT = pathlib.Path(__file__).parent.parent


def load_prompt(name: str) -> dict[str, Any]:
    # Prompts live in YAML files rather than hardcoded strings so that changes
    # produce meaningful Git diffs, the version field can be logged in Langfuse
    # traces for auditability, and prompt edits don't require touching
    # application code.
    path = _PROJECT_ROOT / "prompts" / f"{name}.yaml"
    if not path.exists():
        raise FileNotFoundError(
            f"Prompt file not found: {path}. "
            "Check that you are running from the repo root and the file exists."
        )
    with path.open() as f:
        result: dict[str, Any] = yaml.safe_load(f)
    return result


# ---------------------------------------------------------------------------
# Cached settings singleton — reads .env once per process
# ---------------------------------------------------------------------------


@functools.cache
def get_settings() -> Settings:
    # mypy sees openai_api_key and the langfuse keys as missing required args.
    # pydantic-settings loads them from env vars at runtime, never as kwargs.
    return Settings()  # type: ignore[call-arg]
