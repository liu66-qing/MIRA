# MIRA

MIRA is a creator-level overall style matching system that generates an explainable Style Profile from a user photo and questionnaire. The MVP is intentionally local-runnable: it uses FastAPI, LangGraph, Next.js App Router, Supabase SQL migrations, and seed data. Without real service credentials it runs in explicit `mock` mode.

## Stack

- Frontend: Next.js App Router, React, Tailwind CSS
- Backend: FastAPI, Pydantic, LangGraph
- Database target: Supabase Postgres with pgvector
- Storage target: Cloudflare R2, with local file storage for MVP
- LLM target: GPT-5.5 via `MIRA_OPENAI_API_KEY`
- Embedding target: `text-embedding-3-small`

## Local Setup

```powershell
cd E:\字节全栈挑战
copy .env.example .env.local
npm install
cd apps\api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
cd ..\..
```

Run API and web in two terminals:

```powershell
npm run dev:api
npm run dev:web
```

Open `http://127.0.0.1:3000`.

## MVP Demo Path

1. Upload a JPEG, PNG, or WEBP image.
2. Fill the questionnaire.
3. Generate a creator-level mirror analysis through `POST /api/analyze`.
4. Poll `GET /api/result/{task_id}` and review creator matches, style direction, outfit blueprint, product recommendations, and safety warnings.
5. Review `GET /api/trace/{task_id}` for the orchestrator, mirror match, style/outfit, creator reference, and critic/memory steps.
6. Submit feedback through `POST /api/feedback`; logged-in demo users can retrieve memory through `GET /api/profile/{user_id}`.

The old `POST /api/v1/style-profile` route remains available for compatibility while the frontend finishes migrating to the task API.

## Data And Privacy

Local MVP images are written to `apps/api/.local_uploads` and each response includes `delete_after`, set to 72 hours after upload. The cleanup endpoint is `POST /api/v1/style-profile/cleanup`. The Supabase schema includes `image_delete_after` and a private marking function for production cleanup orchestration.

## Creator Ingest MVP

The local creator ingest path is a seed/mock worker, not a real platform API integration yet:

```powershell
python apps/api/scripts/ingest_creator_video.py --platform youtube --creator-url https://youtube.com/@example --max-videos 3
```

Add `--persist` to upsert the generated creator profile into `apps/api/app/data/creator_seed.json`.

## Verification

```powershell
python -m pytest apps/api/tests
npm run typecheck:web
npm run build:web
```

## External Service Diagnostics

After filling `.env.local`, start the API and call:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/diagnostics
```

Setup details are in `docs/SETUP_EXTERNAL_SERVICES.md`.
