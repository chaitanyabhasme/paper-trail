# Requirements

## Overview
A production-grade Retrieval Augmented Generation (RAG) system that ingests AI research papers from ArXiv, answers questions with cited sources, and includes a full observability and evaluation layer. Built to demonstrate what a production-ready AI system looks like when operational discipline — tracing, eval gates, CI quality gating, and versioned config — is applied from the start rather than bolted on later.

## Problem Statement
Most RAG systems start as demos — they retrieve text and generate answers but have no evaluation, no observability, and no quality gates. There is no way to tell whether the system works reliably or degrades silently over time. This project closes that gap by treating the RAG pipeline as a production system: with tracing, evals, CI gating, and cost tracking baked in from the start.

## Users
- **Primary:** Engineers and researchers using it as a tool for querying AI research papers
- **Secondary:** Developers who fork or extend the system for their own document corpus

---

## Functional Requirements

<requirements>

### Phase 1 — Core RAG Pipeline
- FR-01: The system ingests AI research papers from ArXiv using the public ArXiv API, filtered by configurable topic categories (e.g., cs.AI, cs.LG, cs.CL)
- FR-02: Ingested papers are chunked into segments of 500–800 tokens with 100-token overlap between chunks
- FR-03: Chunks are embedded using a configurable embedding model and stored in a vector store (ChromaDB for local, pgvector on AWS RDS for cloud)
- FR-04: Given a user query via CLI, the system retrieves the top-k most relevant chunks (k is configurable, default 5)
- FR-05: The system generates an answer using a language model and includes inline citations pointing to the source paper (title, authors, ArXiv ID, page/chunk reference)
- FR-06: If no retrieved chunks adequately support an answer, the system explicitly declines to answer rather than hallucinating
- FR-07: All prompts are stored in versioned YAML config files, not hardcoded in application code

### Phase 2 — Hybrid Retrieval + Re-ranking
- FR-08: The retrieval pipeline combines BM25 keyword search with vector-based semantic search (hybrid retrieval)
- FR-09: Retrieved chunks are re-ranked using a cross-encoder model before being passed to the language model
- FR-10: The system validates that the final answer is grounded in retrieved chunks (citation enforcement) and logs a warning if it is not
- FR-11: A retry mechanism re-prompts the language model once on invalid or unsupported output before failing gracefully

### Phase 3 — Evaluation, Observability & CI
- FR-12: A golden evaluation dataset of 50–100 manually verified question-answer pairs is stored in the repo
- FR-13: An offline evaluation script measures faithfulness (are claims supported by retrieved chunks?) and answer relevance on the golden dataset
- FR-14: Every RAG pipeline request is traced end-to-end: chunks retrieved, re-ranker output, prompt sent, response received, token count, latency per step
- FR-15: A metrics dashboard tracks per-request latency at P50 and P95, cost per request in USD, citation coverage rate, and failure rate
- FR-16: The evaluation script runs automatically on every pull request via GitHub Actions CI
- FR-17: If faithfulness score drops below a configurable threshold (default 0.8), the CI build fails and the PR is blocked
- FR-18: Prompt files and config files are versioned in Git alongside application code

</requirements>

---

## Non-Functional Requirements

<nfr>

- NFR-01: The CLI returns a response (including citations) within 10 seconds for a standard query on a machine with no GPU
- NFR-02: The system runs fully via Docker Compose locally with a single `docker compose up` command
- NFR-03: AWS deployment is fully Terraform-managed — no manual console steps
- NFR-04: The repo includes a README with architecture diagram, setup instructions, and a section explaining design decisions and trade-offs
- NFR-05: All secrets (API keys, DB credentials) are managed via environment variables — nothing hardcoded
- NFR-06: The evaluation script produces a structured JSON report that can be rendered as a GitHub Actions job summary
- NFR-07: The system logs structured JSON to stdout so logs are parseable by any standard log aggregator (Splunk, CloudWatch, etc.)
- NFR-08: The codebase uses Python 3.11+ and passes linting (ruff) and type checking (mypy) in CI
- NFR-09: Test coverage for core retrieval and eval logic is above 70%
- NFR-10: The entire project is public on GitHub under a clear open-source license (MIT)

</nfr>

---

## Out of Scope

- No user authentication or multi-user support
- No fine-tuning of any model — inference only
- No real-time paper ingestion (ingestion is a scheduled or manually triggered job, not a live stream)
- No mobile or web frontend in v1 (CLI only; basic web UI is a future phase)
- No support for non-English papers in v1
- No PDF OCR for scanned papers — ArXiv provides text-based PDFs and abstracts via API
- No OCI or GCP deployment — AWS only for cloud target

---

## Success Metrics

- Faithfulness score ≥ 0.80 on the golden evaluation dataset
- CI pipeline runs end-to-end (lint → test → eval) in under 10 minutes
- P95 query latency ≤ 10 seconds measured over 50 test queries
- Every answer includes at least one citation with ArXiv ID
- Zero hardcoded secrets detectable by `git log` or `truffleHog` scan
- README renders a working architecture diagram and someone unfamiliar with the project can run it locally in under 15 minutes

---

## Assumptions

- [ASSUMED] ArXiv API access is free and sufficient for ingesting hundreds of papers without rate limit issues for a project-scale corpus
- [ASSUMED] OpenAI API (or a compatible open-source alternative via Ollama) will be used as the language model — final choice is TBD
- [ASSUMED] ChromaDB is used locally; pgvector on AWS RDS is the cloud vector store — this may change based on cost
- [ASSUMED] The engineer has an AWS account with permissions to provision RDS, EC2/ECS, S3, and CloudWatch
- [ASSUMED] GitHub Actions is the CI platform — no internal CI system involved
- [ASSUMED] Langfuse (self-hosted via Docker) is the tracing backend for local dev; CloudWatch is used on AWS

---

## Open Questions

- [TBD] Language model choice: OpenAI GPT-4o vs. a self-hosted model via Ollama — cost vs. quality trade-off needs a decision before Phase 1 starts
- [TBD] Embedding model: OpenAI `text-embedding-3-small` vs. a local model (e.g., `nomic-embed-text`) — affects cost and offline capability
- [TBD] Vector store on AWS: pgvector on RDS vs. a managed option — needs cost estimate before Terraform work begins
- [TBD] Re-ranker model: Cohere Rerank API vs. a local cross-encoder from sentence-transformers — Cohere adds an external dependency and cost
- [TBD] ArXiv corpus scope: which categories and how many papers to seed initially — affects ingestion time and storage cost estimate

