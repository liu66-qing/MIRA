# Website Config Checklist

## Local Demo

You can run the current website locally without external service credentials.

Required:

- Node dependencies installed with `npm install`.
- Python API dependencies installed with `pip install -e ".[dev]"` inside `apps/api`.
- `.env.local` copied from `.env.example`.
- `MIRA_LLM_MODE=mock`.
- `NEXT_PUBLIC_MIRA_API_URL=http://127.0.0.1:8000`.

Run:

```powershell
npm run dev:api
npm run dev:web
```

Open `http://127.0.0.1:3000`.

## Polished Website MVP

To make the website use the new backend task flow, the remaining frontend work is:

- Switch the main workbench from `createStyleProfile` to `startMirrorAnalysis`.
- Render `GET /api/result/{task_id}` fields: creator matches, style verdict, outfit blueprint, product recommendations, and safety warnings.
- Render `GET /api/trace/{task_id}` as the Agent Trace panel.
- Use `POST /api/feedback` for creator/product/overall feedback.

The old `/api/v1/style-profile` client remains available only as a compatibility path.

## Hosted / Real-Service Demo

Provide or configure:

- Backend host URL for FastAPI.
- Frontend host URL for Next.js.
- `MIRA_API_CORS_ORIGINS` with the frontend URL.
- `NEXT_PUBLIC_MIRA_API_URL` with the backend URL.
- Supabase project URL and service-role key:
  - `MIRA_SUPABASE_URL`
  - `MIRA_SUPABASE_SERVICE_KEY`
- Apply SQL migrations in `supabase/migrations`.
- Cloudflare R2 bucket and credentials for private uploads:
  - `MIRA_R2_ENDPOINT_URL`
  - `MIRA_R2_ACCESS_KEY_ID`
  - `MIRA_R2_SECRET_ACCESS_KEY`
  - `MIRA_R2_BUCKET`
- OpenAI-compatible relay credentials if leaving mock mode:
  - `MIRA_LLM_MODE=openai`
  - `MIRA_OPENAI_API_KEY`
  - `MIRA_OPENAI_BASE_URL`
  - `MIRA_LLM_MODEL`

Do not set `OPENAI_API_KEY` or `OPENAI_BASE_URL` for this project.

## Not Yet Required

- Real platform video API keys.
- Real InsightFace/OpenCLIP model weights.
- User login provider.

Those can be added after the local MVP is accepted because the backend now has mock-compatible interfaces for creator ingest, embeddings, and memory.
