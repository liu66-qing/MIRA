# MIRA Tech Design

版本：v0.3  
日期：2026-05-14  
目标：定义 MIRA 新版三层产品和多 Agent 架构的技术实现方案，覆盖前端、后端、Agent、数据、环境变量和异常处理。

## 1. 技术目标

MIRA 要做到三件事：

1. 用户体验层足够完整：Home、Mirror Studio、My Mirror、Agent Trace 都能连成一条 demo 路径。
2. Agent 编排层真实可解释：Orchestrator 动态路由，专业 Agent 分工，Critic & Memory 兜底校验。
3. 可观测层能证明架构：Trace 页面展示任务拆解、工具调用、中间结果、修正和记忆更新。

## 2. 当前技术栈

### 前端

- Next.js App Router 15
- React 19
- TypeScript
- Tailwind CSS v4
- lucide-react
- zod

状态管理：

- MVP 可以先用 React state + server response。
- 当 Mirror Studio 拆成多步骤、任务轮询和 My Mirror 后，再引入 Zustand。

动效：

- MVP 不强依赖 Framer Motion。
- 只在上传、Agent 进度、Trace 展开折叠中使用轻量 CSS transition。

### 后端

- FastAPI
- Pydantic v2
- LangGraph 1.x
- Uvicorn
- httpx

### 数据与存储

- 本地 MVP：JSON 文件 + 本地上传目录。
- 生产目标：Supabase Postgres + pgvector。
- 文件存储目标：Cloudflare R2 私有 bucket。
- 向量检索目标：Supabase Vector / pgvector。

### AI 能力

- 图像理解：MVP 使用 mock image analysis，后续接入视觉模型。
- LLM：通过 `MIRA_OPENAI_API_KEY` 和 `MIRA_OPENAI_BASE_URL` 访问 OpenAI-compatible provider。
- Embedding：默认 `text-embedding-3-small`。
- RAG：creator、style reference、beauty product 使用 embedding 检索 + rerank。
- Agent Trace：后端自定义 trace 结构，前端渲染 Trace 页面。

## 3. 分层架构

```mermaid
flowchart TD
  Web["Next.js Product Experience Layer"] --> API["FastAPI API Layer"]
  API --> Orchestrator["Agent Orchestration Layer"]
  Orchestrator --> Match["Mirror Match Agent"]
  Orchestrator --> Outfit["Style & Outfit Agent"]
  Orchestrator --> Beauty["Creator Beauty Agent"]
  Orchestrator --> Critic["Critic & Memory Agent"]
  Match --> Trace["Agent Observability Layer"]
  Outfit --> Trace
  Beauty --> Trace
  Critic --> Trace
  API --> DB["Supabase Postgres / local JSON"]
  API --> Storage["R2 / local uploads"]
  API --> Vector["pgvector / local seed search"]
```

## 4. 前端目录结构

当前：

```text
apps/web/
  app/
    page.tsx
    layout.tsx
    globals.css
  components/
    mira-workbench.tsx
  lib/
    api.ts
    types.ts
```

目标：

```text
apps/web/
  app/
    page.tsx
    studio/
      page.tsx
    mirror/
      page.tsx
    trace/
      [taskId]/
        page.tsx
    privacy/
      page.tsx
  components/
    home/
      hero-entry.tsx
      sample-profile-preview.tsx
    studio/
      photo-input.tsx
      questionnaire-panel.tsx
      agent-progress.tsx
      result-preview.tsx
    result/
      style-verdict.tsx
      creator-match-list.tsx
      beauty-playbook-list.tsx
      outfit-blueprint.tsx
      feedback-bar.tsx
    mirror/
      profile-summary.tsx
      memory-panel.tsx
      history-list.tsx
      favorites-list.tsx
    trace/
      trace-timeline.tsx
      agent-step-card.tsx
      tool-call-list.tsx
      critic-corrections.tsx
  lib/
    api.ts
    types.ts
    validators.ts
```

前端实现规则：

- `/` 是品牌入口，但第一屏必须能进入实际产品。
- `/studio` 是核心工作区，负责照片、问答、进度和结果。
- `/mirror` 展示长期档案、收藏、历史和偏好记忆。
- `/trace/[taskId]` 面向评委和开发者，可使用技术术语。
- 普通用户页不展示 token、模型名、embedding 等工程细节。

## 5. 后端目录结构

当前：

```text
apps/api/app/
  api/v1/endpoints/
    profiles.py
    feedback.py
    diagnostics.py
  agents/
    style_graph.py
  schemas/
    style.py
  services/
    style_profile_service.py
    image_analysis_service.py
    retrieval_service.py
    product_service.py
    storage_service.py
  repositories/
    local_repository.py
    supabase_repository.py
```

目标：

```text
apps/api/app/
  api/v1/endpoints/
    uploads.py
    analyze.py
    results.py
    traces.py
    feedback.py
    profiles.py
    diagnostics.py
  agents/
    graph.py
    orchestrator_agent.py
    mirror_match_agent.py
    style_outfit_agent.py
    creator_beauty_agent.py
    critic_memory_agent.py
    state.py
    trace.py
  tools/
    face_embedding_tool.py
    facial_feature_tool.py
    creator_database_search.py
    creator_vector_search.py
    creator_reranker.py
    beauty_product_search.py
    product_safety_filter.py
  schemas/
    api.py
    agent.py
    profile.py
    trace.py
    feedback.py
  services/
    analysis_task_service.py
    upload_service.py
    memory_service.py
    retrieval_service.py
    product_service.py
    storage_service.py
  repositories/
    profile_repository.py
    trace_repository.py
    memory_repository.py
    local_repository.py
    supabase_repository.py
```

后端实现规则：

- API endpoint 只做参数解析、鉴权、错误映射。
- service 层负责任务生命周期、存储、编排调用。
- Agent 层只处理 Agent 状态和结构化输出。
- tool 层封装外部检索、向量搜索、产品过滤和视觉分析。
- repository 层封装 local JSON 和 Supabase 两套持久化。

## 6. Agent 实现设计

LangGraph 适合作为底层编排框架，因为它支持状态图、节点、条件路由、持久化、streaming 和调试可观测性。MIRA 采用“Router + custom workflow”混合模式：Orchestrator 先做路由，再按任务目标执行一个动态图。

目标状态：

```python
class MiraAgentState(TypedDict, total=False):
    task_id: UUID
    user_id: UUID | None
    photo_id: UUID
    input_context: InputContext
    user_memory: UserStyleMemory
    persona: UserPersona
    retry_context: RetryContext
    critic_verdict: Literal["PASS", "CORRECTED", "REJECT"]
    orchestrator_plan: OrchestratorPlan
    mirror_match: MirrorMatchOutput
    style_outfit: StyleOutfitOutput
    creator_beauty: CreatorBeautyOutput
    critic_memory: CriticMemoryOutput
    final_result: AnalysisResult
    trace: Annotated[list[AgentTraceStep], operator.add]
```

推荐图结构：

```text
START
  -> orchestrator
  -> persona_builder
  -> photo_quality_gate
  -> conditional:
       creator_match_only -> mirror_match -> critic_memory -> END
       outfit_only -> style_outfit -> critic_memory -> END
       beauty_only -> mirror_match -> creator_beauty -> critic_memory -> END
       full_style_analysis -> mirror_match -> confidence_gate
         confidence_gate.low -> mirror_match_retry -> merge_matches
         confidence_gate.ok -> merge_matches
         merge_matches -> style_outfit -> creator_beauty -> critic_memory
         critic_memory.reject_style -> style_outfit_retry -> creator_beauty -> critic_memory_retry -> END
         critic_memory.pass_or_corrected -> END
```

MVP 可以先顺序执行；后续把 `style_outfit` 和 `creator_beauty` 做成可并行节点，但并行前必须明确它们读取的状态不会互相覆盖。

### 6.1 v0.3 编排实现要点

当前核心架构升级以 `mirror_graph.py` 和 `task_service._run_pipeline()` 为主：

- `orchestrator_agent` 从 memory 构建 `UserPersona`，并把 persona 记录到 Trace。
- `mirror_match_agent` 支持 `relaxed_mode`，低置信时由 pipeline 或 LangGraph 条件边触发第二轮检索。
- `creator_retrieval_service.search()` 需要支持 `relaxed_mode`，普通模式保守，宽松模式降低阈值并弱化 avoid 惩罚。
- `critic_memory_agent` 输出 `critic_verdict`，当 verdict 为 `REJECT` 且目标为 `style_outfit` 时，pipeline 局部重跑风格和博主解释。
- 所有 retry/reject/persona 事件都必须进入 `AgentTrace`，否则评委无法看出这不是线性流水线。

### 6.2 产品与记忆服务修复要求

`product_service`：

- 文件加载失败不能静默返回空推荐；需要结构化错误、fallback 和 Trace 摘要。
- 产品数据应缓存，避免每次任务重复读取 seed 文件。
- `why_fit` 必须由预算、肤质、style tags、产品功效和过滤原因组合生成，不能使用固定硬编码字符串。

`memory`：

- memory 更新必须累积而非覆盖。
- `liked_styles`、`disliked_styles`、`scene_priority` 等列表需要上限，避免长期使用后无限增长。
- 用户显式反馈优先级高于系统推断记忆。

## 7. API 实现设计

目标接口：

| 接口 | 后端 endpoint | service |
|---|---|---|
| `POST /api/upload` | `uploads.py` | `upload_service.store_photo` |
| `POST /api/analyze` | `analyze.py` | `analysis_task_service.create_task` |
| `GET /api/result/{task_id}` | `results.py` | `analysis_task_service.get_result` |
| `GET /api/trace/{task_id}` | `traces.py` | `trace_repository.get_trace` |
| `POST /api/feedback` | `feedback.py` | `memory_service.record_feedback` |
| `GET /api/profile/{user_id}` | `profiles.py` | `profile_repository.get_my_mirror` |

当前兼容接口：

| 当前接口 | 保留策略 |
|---|---|
| `POST /api/v1/style-profile` | 继续支持，内部调用 upload + analyze 的同步路径 |
| `POST /api/v1/feedback` | 扩展字段，兼容旧 rating/signal |
| `POST /api/v1/style-profile/cleanup` | 保留为本地清理和 R2 清理入口 |

## 8. 数据实现设计

MVP：

- `apps/api/app/data/runtime_store.json` 保存 session、profile、feedback。
- `apps/api/.local_uploads` 保存临时图片。
- seed JSON 保存 products 和 references。

生产目标：

- Supabase Postgres 保存业务数据。
- pgvector 保存 creator、product、style reference embedding。
- R2 保存私有照片。
- 定时任务清理过期图片。

优先新增表：

1. `agent_traces`
2. `creators`
3. `creator_matches`
4. `beauty_products`
5. `user_feedback`
6. `user_style_memory`

Supabase 安全规则：

- public schema 表启用 RLS。
- 前端不直接写业务表。
- `service_role` 只在 FastAPI 服务端使用。
- Storage/R2 不返回公开图片 URL。

## 9. 环境变量

项目指令要求不要使用 `OPENAI_API_KEY` / `OPENAI_BASE_URL`。只使用 MIRA 专属变量。

```env
# Backend
MIRA_API_CORS_ORIGINS=http://localhost:3000
MIRA_LLM_MODE=mock
MIRA_OPENAI_API_KEY=
MIRA_OPENAI_BASE_URL=
MIRA_LLM_MODEL=gpt-5.5
MIRA_EMBEDDING_MODEL=text-embedding-3-small
MIRA_SUPABASE_URL=
MIRA_SUPABASE_SERVICE_KEY=
MIRA_R2_ENDPOINT_URL=
MIRA_R2_ACCESS_KEY_ID=
MIRA_R2_SECRET_ACCESS_KEY=
MIRA_R2_BUCKET=mira-private-images

# Frontend
NEXT_PUBLIC_MIRA_API_URL=http://127.0.0.1:8000
```

新增建议：

```env
MIRA_AGENT_TRACE_ENABLED=true
MIRA_UPLOAD_RETENTION_HOURS=72
MIRA_MAX_UPLOAD_BYTES=8388608
MIRA_ANALYSIS_TIMEOUT_SECONDS=60
MIRA_VECTOR_SEARCH_TOP_K=20
MIRA_DOUYIN_CLIENT_KEY=
MIRA_DOUYIN_CLIENT_SECRET=
MIRA_DOUYIN_SEARCH_ENABLED=false
MIRA_DOUYIN_SEARCH_DEFAULT_COUNT=10
MIRA_DOUYIN_SEARCH_MAX_PAGES=3
```

## 10. 异常处理方式

### API 层

- Pydantic 校验失败：返回 `422 VALIDATION_ERROR`。
- 图片太大：返回 `413 FILE_TOO_LARGE`。
- 图片格式不支持：返回 `415 UNSUPPORTED_MEDIA_TYPE`。
- task 不存在：返回 `404 NOT_FOUND`。
- 外部服务失败：返回 `502 UPSTREAM_ERROR`。

### Agent 层

- Agent 输出 schema 不合法：重试一次。
- 重试失败：记录 trace，返回 partial result。
- 工具调用失败：记录 tool status = `failed`，由 Orchestrator 决定是否降级。
- Critic 拦截高风险内容：不返回原始内容，只返回修正后内容和 trace 摘要。

### 前端层

- 上传失败：显示明确原因和重新选择入口。
- 任务运行中：显示 Agent 进度，不用空白 loading。
- 部分失败：展示已完成模块，标记未完成模块。
- Trace 为空：提示当前任务未开启 trace 或 trace 已过期。

## 11. Agent Trace 页面实现

前端渲染规则：

- 左侧 Timeline 展示 Agent 执行顺序。
- 中间展示每个 Agent 的 input summary、output summary、tool calls。
- 右侧展示 Critic corrections 和 memory updates。
- completed 节点默认折叠，running 节点展开。
- skipped 节点不占主视觉，但在 Orchestrator plan 中可见。

后端返回规则：

- 每个 step 必须有 `agent`、`status`、`summary`、`duration_ms`。
- tool calls 只展示工具名、状态、耗时和摘要。
- 不返回用户原图、完整 prompt、embedding 原文、密钥。

## 12. 验证计划

每次实现相关模块后运行最窄检查：

```powershell
npm run typecheck:web
npm run build:web
pytest apps/api/tests
```

API smoke test：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/diagnostics
```

Agent Trace 验收：

- 至少展示 Orchestrator、Mirror Match、Style & Outfit、Creator Beauty、Critic & Memory。
- 至少一个 tool call 可见。
- 至少一个 Critic 修正或产品过滤可见。
- 至少一个 memory update 可见。

## 13. 迁移路线

Phase 1：保留当前 `style-profile` 接口，新增文档中的类型和 trace schema。  
Phase 2：拆出 `/upload` 和 `/analyze`，让前端能展示真实任务状态。  
Phase 3：新增 Agent Trace Page 和 `agent_traces` 持久化。  
Phase 4：引入 creator 数据库、向量召回和 Mirror Match Agent。  
Phase 4a：接入抖音官方视频搜索 API，建立 creator/video ingest worker，仍保持本地 seed fallback。  
Phase 5：引入 Creator Beauty Agent 和产品安全过滤。  
Phase 6：实现 My Mirror、UserFeedback 和 UserStyleMemory。  
Phase 7：把固定流水线迁移为 Orchestrator 条件路由，并在 Trace 页面展示 retry/reject/persona。
