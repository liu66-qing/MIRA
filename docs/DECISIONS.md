# Decisions

## Local-first MVP

The first slice uses local JSON and seed files so judges can run the full workflow without Supabase, R2, or LLM credentials. Production targets are represented by schemas and environment variables, not hidden mocks.

## Dedicated MIRA OpenAI Variables

Project instructions prohibit using `OPENAI_API_KEY` or `OPENAI_BASE_URL`. The backend uses `MIRA_OPENAI_API_KEY` and `MIRA_OPENAI_BASE_URL` instead. Default mode is `MIRA_LLM_MODE=mock`.

## JSON Schema Enforcement

Agent outputs are Pydantic models. Even fallback outputs are revalidated via `model_validate`, and the OpenAI path requests JSON schema output before validation.

## Hard Product Filtering

The product recommendation module filters by budget, skin type, scenario, and high-level style tags before returning products. This prevents attractive but unusable recommendations from entering the final style profile, and keeps product recommendations independent from local makeup-region analysis.

## Three-Layer Multi-Agent Product Structure

The product direction is organized as Product Experience Layer, Agent Orchestration Layer, and Agent Observability Layer. User-facing pages should remain polished and non-technical, while `Agent Trace` exposes orchestration, tool calls, intermediate results, critic corrections, and memory updates for evaluators and developers. `OrchestratorAgent` owns dynamic routing; `Critic & Memory Agent` owns final safety, constraint checks, tone correction, and preference memory.

## Creator-Level Overall Similarity MVP

The MVP is scoped around creator-level overall similarity, not local makeup decomposition. The backend should aggregate multiple creator video frames into face/style/profile embeddings and retrieve similar creator profiles with pgvector. Product recommendations remain in scope, but they are generated from high-level style direction, budget, scenario, skin type, and product metadata; they must not depend on brow, eye, lip, or foundation-region analysis.

## Mirror Task API Is Primary

The primary backend path is now `POST /api/analyze`, `GET /api/result/{task_id}`, `GET /api/trace/{task_id}`, `POST /api/feedback`, and `GET /api/profile/{user_id}`. `POST /api/v1/style-profile` remains as a compatibility route for the older frontend slice, but new backend and frontend work should target the task API.

## Local Creator Ingest Before Real Video APIs

The first video-ingest implementation is deterministic local seed generation. It produces creator, video, frame, and embedding-shaped outputs without calling platform APIs or decoding video bytes. This keeps the ingest contract testable while leaving real downloader/extractor work isolated behind `creator_ingest_service` and `frame_service`.

## Supabase Access Model

The MVP schema enables RLS on all public tables and grants table access to `service_role`. The frontend should not receive service keys; all writes go through FastAPI.

## Workbench Assets Are Layered Components

The MIRA workbench should use the ornate background as a stage, while the mirror, envelope, wax seal, paper, and right agent drawer remain separate interactive components. The mirror is treated as an NPC dialog surface with HTML form controls overlaid inside the mirrored safe area; the envelope seal is a real button that opens the report paper only after the task is ready.

## Agent Feedback Loops Are Product Differentiators

The v0.3 agent architecture should highlight three non-linear behaviors in both backend Trace and frontend progress UI: confidence-gated Mirror Match retry, adversarial Critic `REJECT` reruns, and persona-aware routing from user memory. These loops are more important for judging than adding more one-way agent steps.

## Douyin Integration Uses Official APIs First

Creator/video ingestion should start from Douyin Open Platform APIs, not webpage scraping. Public creator discovery should use the official video search capability after permission approval; user-owned account video lists should only use OAuth-authorized scopes. All platform responses enter MIRA through an ingest table and are normalized before embedding or creator matching.
