# Architecture

MIRA is a vertical-slice MVP with a local fallback path and production-facing adapters.

The v0.2 target architecture is documented in:

- `docs/MIRA_AGENT_ARCHITECTURE.md`
- `docs/MIRA_API_SPEC.md`
- `docs/MIRA_DATA_SCHEMA.md`
- `docs/MIRA_TECH_DESIGN.md`

The diagram below describes the current MVP implementation. The new task API uses the Orchestrator-driven mirror graph; the older fixed style-profile graph remains as a compatibility route.

```mermaid
flowchart LR
  Web["Next.js App Router UI"] --> Analyze["FastAPI /api/analyze"]
  Analyze --> Storage["StorageService: local now, R2 target"]
  Analyze --> Graph["LangGraph mirror_graph"]
  Graph --> Orchestrator["Orchestrator"]
  Orchestrator --> Match["Mirror Match"]
  Match --> Style["Style & Outfit"]
  Style --> Reference["Creator Reference"]
  Reference --> Critic["Critic & Memory"]
  Match --> CreatorSeeds["creator_seed.json / pgvector target"]
  Critic --> Catalog["products.json / Supabase product_catalog"]
  Critic --> TaskRepo["Local task_store.json now, Supabase target"]
  Web --> Result["/api/result/{task_id}"]
  Web --> Trace["/api/trace/{task_id}"]
  Web --> Feedback["/api/feedback"]
  Feedback --> TaskRepo
```

## Backend Boundaries

- Routes live under `apps/api/app/api/v1/endpoints`.
- New task orchestration lives in `services/task_service.py`.
- New LangGraph nodes live in `agents/mirror_graph.py`.
- Compatibility orchestration remains in `services/style_profile_service.py` and `agents/style_graph.py`.
- Pydantic schemas in `schemas/mirror.py`, `schemas/creators.py`, and `schemas/tasks.py` validate the mirror API and agent IO.
- `TaskRepository` is the MVP persistence adapter. Supabase SQL is in `supabase/migrations` and `supabase/seed`.

## Agent Ownership

For the mirror graph, each Agent can only return its owned state key plus `trace`:

- `orchestrator` -> `orchestrator`
- `mirror_match` -> `mirror_match`
- `style_outfit` -> `style_outfit`
- `creator_reference` -> `creator_reference`
- `critic_memory` -> `critic_memory`

The graph guard rejects unowned keys before state updates are accepted.

## Safety Rules

- Skincare copy is non-medical and explicitly avoids diagnosis or treatment.
- Product recommendations are hard-filtered by budget, skin type, and scenario before ranking.
- Images are marked for 72-hour deletion and can be cleaned up locally through the cleanup endpoint.
