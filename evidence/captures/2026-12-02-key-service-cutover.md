---
date: 2026-12-02
---

# Public API key cutover

The public model catalog and chat endpoint now route through LiteLLM. The shared key and unauthenticated requests returned an authorization error on both API endpoints. The direct rig checks also rejected the shared key.

Open WebUI's single active OCS connection listed all three models with its own managed key. The separate Rig 2 connection was disabled. Two synthetic requests with the Open WebUI key were recorded in PostgreSQL, with 55 input and 12 output tokens on Bonsai and 13 input and 12 output tokens on Rig 2.

Scheduled key-service backups await encrypted storage verification.
