# paper-trail

> A production-grade RAG system for AI research papers — with hybrid retrieval,
> cross-encoder reranking, Langfuse tracing, and CI-gated evaluation baked in.

---

## Overview

<!-- TODO (Task 15): one paragraph explaining what this is and what makes it
different from a demo RAG project -->

## Architecture

<!-- TODO (Task 15): Mermaid diagram
ArXiv API → ingest → Ollama (embed) → ChromaDB
query → BM25 + ChromaDB → RRF → cross-encoder → GPT-4o → answer with citations
Langfuse receiving traces from retrieve + generate steps
-->

## Prerequisites

<!-- TODO (Task 15): Docker + Docker Compose, Python 3.11+, OpenAI API key -->

## Quick Start

<!-- TODO (Task 15): numbered steps from clone to first query -->

## CLI Reference

<!-- TODO (Task 15): table of commands and flags -->

## Design Decisions

<!-- TODO (Task 15): one paragraph each on the 5 locked choices:
no LangChain, bm25s, Langfuse v3, RRF fusion, tiktoken cl100k_base -->

## Project Structure

<!-- TODO (Task 15): annotated directory tree -->

## Running Tests

<!-- TODO (Task 15): pytest command with expected output -->

## CI Pipeline

<!-- TODO (Task 15): diagram of lint → typecheck → test → eval gate -->

## Phase 4 — Cloud Deployment

<!-- TODO (Task 15): note on infra/ Terraform scaffold and what it will provision -->
