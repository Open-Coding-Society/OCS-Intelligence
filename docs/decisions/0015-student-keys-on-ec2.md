---
status: proposed
date: 2026-12-02
last_verified: 2026-12-02
---

# 0015. Student keys and usage on EC2

## Context

The shared public key makes it difficult to attribute traffic or replace a single credential. The FastAPI admission gateway already controls the model queues and streams.

## Decision

Run self-hosted LiteLLM with PostgreSQL on EC2 for individual keys and usage records. Keep the existing public endpoint and GPU admission gateway. Use distinct service credentials on the private hops. Keep the existing public credentials valid through permanent mappings, with usage attributed to the credential presented.

## Consequences

Operators can issue or block individual keys and inspect model and token usage from EC2. The service has a database to maintain, and restore must preserve both the database and the legacy mapping. Anyone who shares a legacy key also shares that reporting identity.

## Blueprint

The [blueprint](../sources/2026-09-11-blueprint-v2.2.md) includes per-student quotas in §3. The first rollout measures usage with per-key quotas disabled. Review the pilot data before setting limits.
