# infra/

This directory contains a Terraform scaffold for the AWS cloud deployment of
`paper-trail`. The resources defined here are **not yet provisioned** — all
`resource` blocks are commented out as TODOs for Phase 4.

The scaffold documents the planned architecture: RDS with pgvector (replacing
local ChromaDB), ECS for the application container, S3 for paper storage, and
CloudWatch for production observability (replacing the self-hosted Langfuse
used locally).

See `main.tf` for the full list of planned resources with rationale comments,
and `variables.tf` for the configurable inputs.
