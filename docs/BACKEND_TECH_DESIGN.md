# MIMA 后端技术方案

版本：0.2
日期：2026-05-12
状态：MVP 后端开发执行文档

本文档的目标是让 IDE / 编程 Agent 可以直接按章节拆任务实现后端。所有实现都应优先遵守本文件、`docs/API_SPEC.md` 和 `docs/AGENT_IO_SCHEMA.md`。

## 1. MVP 产品边界

MIMA MVP 是一个“博主级整体相似匹配系统”，不是局部妆容拆解系统。

用户上传照片后，系统要做：

1. 提取用户整体人脸特征和整体视觉风格特征。
2. 在博主库中检索整体面部气质、风格表达、视觉氛围相近的博主。
3. 解释为什么这些博主适合作为整体风格参考。
4. 生成风格方向、穿搭方向、代表视频和受约束的产品推荐。
5. 记录 Agent Trace 和用户反馈，用于展示工程过程和后续排序。

MVP 明确不做：

- 不做眼妆、眉形、唇色、底妆等局部妆容识别。
- 不做“第几秒学眼影 / 眉毛 / 口红”的视频时间戳教学。
- 不输出“你长得像她”这类身份识别式表达。
- 不输出颜值打分、五官缺点、医美或皮肤诊断。

产品推荐保留，但边界是：

- 可以推荐具体产品。
- 推荐依据必须来自高层风格方向、预算、肤质、场景和商品元数据。
- 不允许说“照着这个博主的眼妆买某产品”。
- 对敏感肌、护肤、底妆类产品必须给风险提示。

## 2. 公开仓库亮点如何融合

这些仓库只作为工程参考，不改变 MVP 范围。

| 参考方向 | 仓库 / 技术 | 融合到 MIMA 的点 | 明确不采用的点 |
|---|---|---|---|
| 人脸检索链路 | FaceVector Engine | `检测 -> embedding -> pgvector 检索` 的 API 和工程链路 | 身份认证、人脸验证式产品表达 |
| 人脸模型 | InsightFace | SCRFD / RetinaFace 检测、ArcFace embedding、对齐裁剪流程 | 对用户展示“人脸识别”或身份判断 |
| 快速验证 | DeepFace | MVP 可用作 detect / align / represent 的快速封装 | age / gender / race / emotion 等敏感属性 |
| 视频抽脸 | Face-Clipper / video-to-faces | 视频抽帧、人脸质量过滤、代表脸帧选择 | 用户侧人物身份聚类 |
| 关键帧 | Katna | 每条视频抽 3-5 张代表帧，避免只依赖封面 | 局部妆容步骤切片 |
| 视频流水线 | VideoPipe / video-understanding-engine | 元数据、抽帧、模型推理、摘要的模块化 worker 思路 | MVP 阶段重型多模型视频理解 |
| 风格向量 | OpenCLIP | 提取整体视觉氛围 / 穿搭风格 embedding | 用 CLIP 推断敏感身份属性 |
| 向量数据库 | Supabase pgvector | MVP 主向量检索方案，和业务表共存 | 一开始引入独立 FAISS 服务 |
| 后期扩展 | FAISS | 数据量变大后的独立向量检索加速方案 | MVP 提前拆分两套检索系统 |
| 时尚推荐 | Fashion-Sense-AI / fashion-visual-search | “上传图像 -> 相似检索 -> 推荐解释”的产品结构 | 把主线改成通用商品图搜商品 |
| 色彩辅助 | Colorinsight / SkinToneClassifier | 未来可辅助色彩方向 | 肤色、种族、身份类敏感表达 |
| 局部妆容研究 | Virtual_Makeup / MediaPipe Face Mesh | 仅作为未来 R&D 资料 | MVP 不做眼唇眉局部分析 |

最终技术亮点应表达为：

```text
Creator-level Overall Similarity Profile
= 多视频代表帧
+ 人脸质量过滤
+ face embedding 聚合
+ style embedding 聚合
+ creator profile embedding
+ pgvector hybrid retrieval
+ Agent 可解释推荐
+ 用户反馈 rerank
+ 受约束产品推荐
```

## 3. 后端总体架构

```text
视频入库链路
  平台视频元数据
  -> 封面 + 3-5 张代表帧
  -> 人脸检测与质量过滤
  -> face embedding
  -> style embedding
  -> 聚合 creator-level profile
  -> 写入 Supabase / pgvector

用户分析链路
  用户上传照片
  -> 图片质量校验
  -> 用户 face/style embedding
  -> creator profile 混合检索
  -> Agent 生成解释
  -> 风格方向
  -> 产品过滤推荐
  -> Critic 安全审校
  -> result + trace
```

后端运行组件：

| 组件 | 责任 | 建议文件 |
|---|---|---|
| API 层 | FastAPI 路由、请求校验、结构化错误 | `apps/api/app/api/v1/endpoints/*.py` |
| Schema 层 | Pydantic 请求 / 响应 / Agent IO | `apps/api/app/schemas/*.py` |
| Task Service | 创建任务、状态流转、结果保存 | `apps/api/app/services/task_service.py` |
| Creator Ingest Service | 视频元数据、封面、代表帧入库 | `apps/api/app/services/creator_ingest_service.py` |
| Frame Service | 抽帧、人脸质量过滤、帧存储 | `apps/api/app/services/frame_service.py` |
| Embedding Service | face/style/profile embedding 适配器 | `apps/api/app/services/embedding_service.py` |
| Retrieval Service | creator profile 混合检索与 rerank | `apps/api/app/services/creator_retrieval_service.py` |
| Product Service | 商品过滤、排序、解释 | 复用并扩展 `apps/api/app/services/product_service.py` |
| Agent Graph | 多 Agent 编排 | 新增或替换 `apps/api/app/agents/mirror_graph.py` |
| Trace Service | 安全 Trace 写入和查询 | `apps/api/app/services/trace_service.py` |
| Repository 层 | 本地 JSON / Supabase 读写 | `apps/api/app/repositories/*.py` |

当前代码已有 `style_graph.py`、`style_profile_service.py`、`product_service.py`、`retrieval_service.py`。不要一次性删除旧链路；先新增目标链路，再保留 `POST /api/v1/style-profile` 作为兼容接口。

## 4. 目录和文件落地计划

优先新增这些文件：

```text
apps/api/app/schemas/mirror.py
apps/api/app/schemas/tasks.py
apps/api/app/schemas/creators.py
apps/api/app/api/v1/endpoints/analyze.py
apps/api/app/api/v1/endpoints/results.py
apps/api/app/api/v1/endpoints/traces.py
apps/api/app/services/task_service.py
apps/api/app/services/embedding_service.py
apps/api/app/services/creator_retrieval_service.py
apps/api/app/services/creator_ingest_service.py
apps/api/app/services/frame_service.py
apps/api/app/services/trace_service.py
apps/api/app/repositories/task_repository.py
apps/api/app/repositories/creator_repository.py
apps/api/app/agents/mirror_graph.py
```

需要修改：

```text
apps/api/app/api/v1/router.py
apps/api/app/services/product_service.py
apps/api/app/repositories/local_repository.py
apps/api/app/repositories/supabase_repository.py
supabase/migrations/*
supabase/seed/seed.sql
apps/web/lib/types.ts
apps/web/lib/api.ts
apps/web/components/mira-workbench.tsx
```

## 5. API 实现顺序

详细接口见 `docs/API_SPEC.md`。开发顺序必须是：

1. `POST /api/analyze`
2. `GET /api/result/{task_id}`
3. `GET /api/trace/{task_id}`
4. `POST /api/feedback`
5. `GET /api/profile/{user_id}`

MVP 可以先让 `POST /api/analyze` 同步跑完整链路后返回 `task_id`，再把结果写入本地 task store。第二阶段再改成真正后台任务。

结果结构必须包含：

```json
{
  "task_id": "task_001",
  "status": "completed",
  "result": {
    "creator_matches": [],
    "style_direction": {},
    "representative_videos": [],
    "product_recommendations": [],
    "safety_warnings": [],
    "memory_summary": {}
  }
}
```

## 6. 数据库设计

### 6.1 creator_profiles

一行代表一个博主。检索单位是 creator profile，不是单张封面。

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | uuid | 主键 |
| `platform` | text | `youtube`、`douyin`、`xiaohongshu` |
| `platform_creator_id` | text | 平台侧博主 ID |
| `handle` | text | 博主 handle |
| `display_name` | text | 展示名 |
| `avatar_url` | text | 头像 |
| `bio` | text | 清洗后的简介 |
| `style_tags` | text[] | 高层风格标签 |
| `content_tags` | text[] | 内容标签 |
| `profile_summary` | text | 博主整体风格摘要 |
| `frame_count` | int | 有效帧数量 |
| `video_count` | int | 入库视频数量 |
| `quality_score` | numeric | 聚合质量分 |
| `created_at` | timestamptz | 创建时间 |
| `updated_at` | timestamptz | 更新时间 |

### 6.2 creator_videos

一行代表一个已入库视频。

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | uuid | 主键 |
| `creator_id` | uuid | 关联 `creator_profiles.id` |
| `platform_video_id` | text | 平台视频 ID |
| `source_url` | text | 视频来源 URL |
| `title` | text | 标题 |
| `description` | text | 清洗后的描述 |
| `thumbnail_url` | text | 封面 URL 或对象存储地址 |
| `published_at` | timestamptz | 发布时间 |
| `duration_seconds` | int | 视频时长 |
| `metadata` | jsonb | 平台扩展字段 |
| `created_at` | timestamptz | 创建时间 |

### 6.3 creator_frames

一行代表一张封面或代表帧。

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | uuid | 主键 |
| `creator_id` | uuid | 关联博主 |
| `video_id` | uuid | 关联视频 |
| `frame_type` | text | `thumbnail`、`keyframe`、`face_crop` |
| `timestamp_ms` | int | 视频帧时间；封面可为空 |
| `storage_key` | text | 私有对象存储 key |
| `face_detected` | boolean | 是否检测到清晰人脸 |
| `face_quality_score` | numeric | 人脸质量分 |
| `style_quality_score` | numeric | 整体画面质量分 |
| `rejection_reason` | text | 被过滤原因 |
| `created_at` | timestamptz | 创建时间 |

### 6.4 creator_embeddings

一行代表某个 embedding 版本下的博主聚合向量。

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | uuid | 主键 |
| `creator_id` | uuid | 关联博主 |
| `face_embedding` | vector(512) | ArcFace 类模型聚合向量 |
| `style_embedding` | vector(512 或 768) | OpenCLIP 类模型聚合向量 |
| `profile_embedding` | vector(1536) | 可选文本画像向量 |
| `embedding_version` | text | 例如 `arcface_v1+openclip_v1` |
| `aggregation_method` | text | `weighted_mean`、`trimmed_mean` |
| `source_frame_ids` | uuid[] | 用于聚合的帧 |
| `created_at` | timestamptz | 创建时间 |

注意：向量维度必须跟模型一致。不要在迁移里写模糊维度。

### 6.5 match_results

保存一次任务的候选博主排序，便于复现、反馈和 Trace。

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | uuid | 主键 |
| `task_id` | uuid | 分析任务 |
| `user_id` | uuid | 匿名用户可为空 |
| `creator_id` | uuid | 匹配博主 |
| `rank` | int | 排名 |
| `final_score` | numeric | 综合分 |
| `face_similarity` | numeric | 人脸整体相似度 |
| `style_similarity` | numeric | 风格相似度 |
| `content_tag_similarity` | numeric | 标签相似度 |
| `feedback_score` | numeric | 用户反馈加权 |
| `reason_summary` | text | 安全解释摘要 |
| `created_at` | timestamptz | 创建时间 |

### 6.6 product_catalog

产品推荐保留，但只基于高层风格和约束过滤。

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | uuid | 主键 |
| `brand` | text | 品牌 |
| `name` | text | 产品名 |
| `category` | text | `base_makeup`、`lip`、`blush`、`eyeshadow`、`skincare`、`tool` |
| `price_cny` | int | 价格 |
| `style_tags` | text[] | 适配风格标签 |
| `scenario_tags` | text[] | 场景标签 |
| `suitable_skin_types` | text[] | 适合肤质 |
| `avoid_skin_types` | text[] | 谨慎肤质 |
| `risk_notes` | text[] | 风险提示 |
| `source_url` | text | 商品链接 |
| `embedding` | vector | 可选商品文本 / 风格向量 |
| `created_at` | timestamptz | 创建时间 |

## 7. Pydantic Schema 设计

新增 `apps/api/app/schemas/mirror.py`，至少包含：

```python
class AnalyzeUserPreferences(BaseModel):
    age_range: str
    scenario: str
    skin_type: str
    budget_min: int
    budget_max: int
    style_goal: str
    avoid: list[str] = []
    makeup_experience: str | None = None
    hair_preference: str | None = None
    color_preference: str | None = None

class CreatorMatch(BaseModel):
    creator_id: str
    name: str
    platform: str
    confidence: float
    final_score: float
    face_similarity: float
    style_similarity: float
    content_tag_similarity: float
    feedback_score: float
    match_reasons: list[str]
    reference_directions: list[str]
    representative_videos: list[RepresentativeVideo]
    do_not_copy: list[str]

class ProductRecommendation(BaseModel):
    product_id: str
    category: str
    name: str
    price_cny: int
    why_fit: str
    risk_note: str | None = None

class MirrorAnalysisResult(BaseModel):
    creator_matches: list[CreatorMatch]
    style_direction: StyleDirection
    representative_videos: list[RepresentativeVideo]
    product_recommendations: list[ProductRecommendation]
    safety_warnings: list[str]
    memory_summary: MemorySummary
```

校验规则：

- `budget_max >= budget_min`。
- 所有 similarity / score 范围必须是 `0 <= value <= 1`。
- `creator_matches` MVP 最多返回 6 个。
- `product_recommendations` MVP 最多返回 3 个。
- 输出文本不得包含身份识别、局部妆容照搬、医疗诊断表达。

## 8. 视频入库链路

### 8.1 输入

```json
{
  "platform": "youtube",
  "creator_url": "https://youtube.com/@example",
  "max_videos": 20
}
```

### 8.2 处理步骤

1. 拉取博主元数据和视频元数据。
2. 保存封面。
3. 每个视频抽 3-5 张代表帧。
4. 过滤产品图、文字图、模糊帧、过度侧脸、强滤镜帧。
5. 对有效帧做人脸检测、质量评分、style embedding。
6. 聚合为 creator-level embedding。
7. 写入 `creator_profiles`、`creator_videos`、`creator_frames`、`creator_embeddings`。

### 8.3 MVP 实现建议

第一阶段不要接真实平台 API，可以用 seed 数据：

```text
supabase/seed/seed.sql
apps/api/app/data/creator_seed.json
apps/api/app/data/product_seed.json
```

第二阶段再加本地脚本：

```text
apps/api/scripts/ingest_creator_video.py
```

脚本先处理本地视频或公开视频 URL，抽帧后写本地 JSON，再接 Supabase。

## 9. Embedding Service 设计

新增 `apps/api/app/services/embedding_service.py`。

接口建议：

```python
class EmbeddingService:
    async def extract_user_embeddings(self, image_asset: ImageAsset) -> UserEmbeddingResult: ...
    async def extract_frame_embeddings(self, frame: CreatorFrame) -> FrameEmbeddingResult: ...
    def aggregate_creator_embeddings(self, frames: list[FrameEmbeddingResult]) -> CreatorEmbeddingResult: ...
```

MVP 必须支持 mock mode：

- 没有本地模型时返回 deterministic mock embedding。
- mock embedding 必须可复现，建议由 `image_id` 或 `creator_id` hash 生成。
- Trace 里标记 `embedding_mode = "mock"`。

真实模型阶段：

- face embedding 参考 InsightFace / ArcFace。
- style embedding 参考 OpenCLIP。
- DeepFace 只能作为快速验证适配器，不允许暴露 age/gender/race/emotion。

## 10. Creator Retrieval Service 设计

新增 `apps/api/app/services/creator_retrieval_service.py`。

输入：

```python
class CreatorSearchInput(BaseModel):
    user_face_embedding: list[float] | None
    user_style_embedding: list[float] | None
    user_preferences: AnalyzeUserPreferences
    memory_context: MemoryContext | None
    limit: int = 20
```

输出：

```python
class CreatorSearchResult(BaseModel):
    candidates: list[CreatorCandidate]
    retrieval_meta: RetrievalMeta
```

综合评分：

```text
final_score =
0.55 * face_similarity
+ 0.30 * style_similarity
+ 0.10 * content_tag_similarity
+ 0.05 * feedback_score
```

硬过滤：

- 被用户明确 dislike 的 creator 降权或过滤。
- `quality_score < 0.6` 的 creator 不进入主推荐。
- 和用户 `avoid` 明确冲突的风格标签降权。

Postgres / pgvector 查询草案：

```sql
select
  cp.id as creator_id,
  cp.display_name,
  1 - (ce.face_embedding <=> :user_face_embedding) as face_similarity,
  1 - (ce.style_embedding <=> :user_style_embedding) as style_similarity
from creator_embeddings ce
join creator_profiles cp on cp.id = ce.creator_id
where cp.quality_score >= 0.6
order by ce.face_embedding <=> :user_face_embedding
limit 50;
```

索引草案：

```sql
create index creator_embeddings_face_hnsw
on creator_embeddings
using hnsw (face_embedding vector_cosine_ops);

create index creator_embeddings_style_hnsw
on creator_embeddings
using hnsw (style_embedding vector_cosine_ops);
```

## 11. Agent Graph 设计

新增 `apps/api/app/agents/mirror_graph.py`。不要继续扩展旧 `style_graph.py` 的 ProfileAgent / QAWriterAgent 命名。

目标 Agent：

```text
Orchestrator Agent
Mirror Match Agent
Style & Outfit Agent
Creator Reference Agent
Critic & Memory Agent
```

### 11.1 Orchestrator Agent

职责：

- 校验任务目标。
- 判断图片质量是否可继续。
- 决定是否读 memory。
- 决定执行顺序。

输出：

```json
{
  "selected_agents": ["mirror_match", "style_outfit", "creator_reference", "critic_memory"],
  "execution_order": [["mirror_match"], ["style_outfit", "creator_reference"], ["critic_memory"]],
  "hard_constraints": {
    "budget_max": 300,
    "skin_type": "sensitive",
    "scenario": "daily_work"
  }
}
```

### 11.2 Mirror Match Agent

这是核心 Agent。

职责：

- 调用 `EmbeddingService.extract_user_embeddings`。
- 调用 `CreatorRetrievalService.search`。
- 返回整体相似博主和分数拆解。

不得做：

- 不输出“长得像某博主”。
- 不输出局部五官评价。
- 不输出颜值或缺陷判断。

### 11.3 Style & Outfit Agent

职责：

- 根据用户偏好、整体相似博主、图片风格摘要生成风格方向。
- 输出颜色、材质、版型、场景化穿搭建议。

不负责：

- 不做商品检索。
- 不做局部妆容拆解。

### 11.4 Creator Reference Agent

职责：

- 解释这些博主为什么适合作为整体参考对象。
- 输出代表视频。
- 输出“可参考方向”和“不要照搬方向”。

允许表达：

- “整体气质接近”
- “视觉氛围接近”
- “适合参考低饱和、日常感表达”

禁止表达：

- “你长得像她”
- “照着她的眼妆画”
- “你的脸型缺点是”

### 11.5 Product Recommendation Module

产品推荐建议做成确定性 service，不一定做成 Agent。

输入：

- `style_tags`
- `scenario`
- `budget_min`
- `budget_max`
- `skin_type`
- `avoid`
- `product_catalog`

过滤规则：

1. `price_cny <= budget_max`。
2. `scenario_tags` 匹配用户场景。
3. `avoid_skin_types` 不包含用户肤质。
4. `style_tags` 与风格方向有交集。
5. 敏感肌产品必须带 `risk_note`。

排序公式：

```text
product_score =
0.40 * style_tag_match
+ 0.25 * scenario_match
+ 0.20 * budget_fit
+ 0.10 * skin_type_fit
+ 0.05 * feedback_score
```

返回策略：

- 高置信度返回 1-3 个具体产品。
- 商品库不足时返回品类级购买原则。
- 全部产品被过滤时返回空数组和解释，不要强行推荐。

### 11.6 Critic & Memory Agent

职责：

- 审核 creator explanation、style direction、product recommendations。
- 删除身份识别式表达。
- 删除医疗化表达。
- 删除超预算或肤质冲突产品。
- 生成 memory updates。

## 12. Trace 设计

Trace 要证明工程过程，但不能泄露敏感数据。

必须记录：

- task 状态变化。
- 图片质量检查结果。
- embedding 模式：`mock` 或 `real`。
- creator 候选数量。
- face/style/tag/feedback 分数权重。
- 产品过滤前后数量。
- Agent 输出摘要。
- Critic 修改和删除动作。

禁止记录：

- 原始图片。
- 完整 signed URL。
- 完整 prompt。
- 完整 embedding。
- 敏感属性：年龄、性别、种族、情绪。
- 身份识别式结论。

Trace step 建议：

```json
{
  "step_id": "step_001",
  "agent": "mirror_match",
  "status": "completed",
  "summary": "检索到 20 个候选博主，保留 5 个整体相似参考。",
  "tool_calls": [
    {
      "tool_name": "creator_profile_search",
      "status": "completed",
      "input_summary": "face/style vectors + daily_work preferences",
      "output_summary": "20 candidates"
    }
  ],
  "duration_ms": 820
}
```

## 13. 失败与降级策略

| 失败点 | 后端行为 |
|---|---|
| 用户照片没有清晰人脸 | 返回补拍建议，不做博主匹配 |
| face embedding 失败 | 使用 style + tag 检索，标记低置信度 |
| style embedding 失败 | 使用 face + tag 检索，标记降级 |
| creator index 为空 | 如果是 demo seed，明确标记；否则返回可解释错误 |
| 产品库为空 | 返回产品选择原则，不返回假产品 |
| 产品全部被过滤 | 返回空产品数组和过滤原因 |
| LLM 输出不合法 | 重试一次；仍失败则使用模板解释 |
| memory 读取失败 | 不阻断结果，Trace 标记 memory degraded |
| memory 写入失败 | 不阻断结果，反馈仍保存 |

## 14. 安全规则

- 用户图片是私有数据。
- API 不返回原图 URL，除非是短期 signed URL。
- 不存储或展示 age/gender/race/emotion 等敏感属性。
- 不表达身份识别。
- 不表达医疗诊断或治疗承诺。
- 不使用 `OPENAI_API_KEY` / `OPENAI_BASE_URL`。
- 继续使用项目专属环境变量，如 `MIRA_OPENAI_API_KEY`、`MIRA_OPENAI_BASE_URL`。
- 所有外部输入必须走 Pydantic 校验。

## 15. MVP 编码顺序

按这个顺序做，避免同时改太多模块。

### 阶段 1：本地任务闭环

1. 新增 `schemas/mirror.py` 和 `schemas/tasks.py`。
2. 新增 `task_repository.py`，先用本地 JSON 存 `tasks`、`results`、`traces`。
3. 新增 `task_service.py`。
4. 新增 `POST /api/analyze`，先同步执行 mock 链路并写 task。
5. 新增 `GET /api/result/{task_id}`。
6. 新增 `GET /api/trace/{task_id}`。

验收：

- 上传图片后能拿到 `task_id`。
- result 返回 creator matches、style direction、products。
- trace 返回至少 5 个步骤。

### 阶段 2：Creator seed 检索

1. 新增 `creator_seed.json`。
2. 新增 `creator_repository.py`。
3. 新增 `embedding_service.py` mock embedding。
4. 新增 `creator_retrieval_service.py`。
5. 用固定 seed creator 跑 hybrid score。

验收：

- 同一张图多次返回结果稳定。
- 不同用户偏好会影响排序。
- score breakdown 可在 trace 中看到摘要。

### 阶段 3：新 Agent Graph

1. 新增 `agents/mirror_graph.py`。
2. 实现 Orchestrator、Mirror Match、Style & Outfit、Creator Reference、Critic & Memory。
3. 每个 Agent 只写自己的 owned key。
4. 所有 Agent 输出 Pydantic 校验。

验收：

- 任一 Agent 输出非法字段会被拒绝。
- Critic 能删除危险表达。
- Trace 能展示每个 Agent 的摘要。

### 阶段 4：产品推荐

1. 扩展 `product_service.py`。
2. 商品过滤加入 style_tags、scenario_tags、skin_type、budget。
3. result 中返回 `product_recommendations`。
4. Critic 二次检查产品是否超预算或肤质冲突。

验收：

- 超预算产品不会进入主推荐。
- 敏感肌产品都有 risk_note。
- 商品库不足时返回品类原则，不编造商品。

### 阶段 5：Supabase / pgvector

1. 新增 migration。
2. 新增 creator 表、frame 表、embedding 表、match_results 表。
3. 增加 HNSW vector index。
4. repository 从本地 JSON 切到 Supabase。

验收：

- 本地 mock mode 仍可运行。
- Supabase 配置存在时写入云端。
- pgvector 检索结果和本地 mock 检索接口一致。

### 阶段 6：视频入库

1. 新增 `creator_ingest_service.py`。
2. 新增 `frame_service.py`。
3. 新增本地脚本处理公开视频或本地视频。
4. 抽封面 + 3-5 张代表帧。
5. 写入 creator_frames 和 creator_embeddings。

验收：

- 每个视频最多保留 6 张图。
- 没有人脸或质量差的帧会被标记 rejected。
- creator profile 聚合向量可用于检索。

## 16. 测试要求

后端至少补这些窄测试：

```text
apps/api/tests/test_task_flow.py
apps/api/tests/test_creator_retrieval.py
apps/api/tests/test_product_filtering.py
apps/api/tests/test_trace_safety.py
```

测试点：

- `budget_max < budget_min` 返回 422。
- 无 task 返回 404。
- hybrid score 公式稳定。
- disliked creator 降权。
- 超预算产品被过滤。
- 敏感肌产品必须有 risk_note。
- trace 不包含 embedding、prompt、原图 URL。
- Critic 删除“你长得像她”等表达。

## 17. 前端对接要求

前端不要再展示局部妆容教学。

博主卡片展示：

- 博主名称。
- 整体相似度。
- 相似原因。
- 风格关键词。
- 适合参考的整体方向。
- 代表视频。
- 喜欢 / 不喜欢 / 收藏反馈。

产品区展示：

- 产品名。
- 品类。
- 价格。
- 为什么适合。
- 风险提示。

禁止展示：

- “学她的眼妆”
- “学她的唇色”
- “第 20 秒学眉毛”
- “你长得像她”

## 18. 完成定义

MVP 后端完成必须满足：

- `POST /api/analyze` 可运行。
- `GET /api/result/{task_id}` 可返回完整结果。
- `GET /api/trace/{task_id}` 可展示 Agent Trace。
- 至少有 seed creator 数据和 seed product 数据。
- creator match 有分数拆解。
- product recommendation 有硬过滤。
- 所有输出通过 Pydantic 校验。
- 失败场景有结构化错误或降级结果。
- README 能说明如何跑 demo。

## 19. 参考链接

- InsightFace: https://github.com/deepinsight/insightface
- DeepFace: https://github.com/serengil/deepface
- Katna: https://github.com/keplerlab/katna
- OpenCLIP: https://github.com/mlfoundations/open_clip
- pgvector: https://github.com/pgvector/pgvector
- Supabase vector docs: https://supabase.com/docs/guides/ai/vector-columns
- FAISS: https://github.com/facebookresearch/faiss
- MediaPipe Face Mesh: https://mediapipe.readthedocs.io/en/latest/solutions/face_mesh.html

