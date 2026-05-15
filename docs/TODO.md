# TODO

- Review first MIRA component batch at `/ui-lab`: navigation, mirror entry, Studio inputs, agent progress, result envelope, palette, and privacy state.
- Documented v0.3 Agent architecture: confidence-gated retry, adversarial critic REJECT, and persona-aware routing. Keep Trace UI aligned with these fields.
- Verify current `mirror_graph.py` and `task_service.py` behavior with targeted tests for low-confidence retry, critic REJECT rerun, and returning-user persona.
- Verify `product_service` file-loading fallback, caching behavior, and dynamic `why_fit` generation with tests.
- Verify memory bounds for `liked_styles`, `disliked_styles`, `scene_priority`, and `liked_creators`.
- Add `creator_source_videos` migration for external platform video metadata.
- Apply for Douyin Open Platform permissions: `aweme.dy.video_search_v2` for public video search; optionally `video.list` for user-authorized account video list.
- Implement `douyin_client.py` with client_token caching, quota/error handling, and no-token logging.
- Implement Douyin video ingest worker that maps search results into `creator_source_videos`, then reuses `creator_ingest_service`.
- Apply Supabase migrations, including `20260512170000_mira_creator_trace_schema.sql`, in the hosted project.
- Verify hosted pgvector HNSW indexes and service-role-only RLS policies after Supabase CLI or hosted access is available.
- Fix OpenAI relay key/model access until diagnostics passes.
- Replace local image cleanup marker with scheduled R2 object deletion after hosted deployment.
- Add real image analysis provider with the same non-medical safety boundary.
- Replace local seed/mock creator ingest with a real platform/local-video worker while keeping the same `creator_ingest_service` output contract.
- Generate and store real embeddings for creator profiles and products.
- Add Playwright E2E after the local browser flow stabilizes.
- Add authentication and per-user authorization after the single-session MVP is accepted.
