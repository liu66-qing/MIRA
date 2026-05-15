# MIRA Data Schema

版本：v0.3  
日期：2026-05-14  
目标：定义 MIRA 需要存储的数据对象、字段结构、关系、索引和隐私边界，为 My Mirror、Agent Trace 和长期记忆做准备。

## 1. 数据设计原则

- 原始照片只存私有对象 key，不暴露公开 URL。
- 用户可见结果和 Agent Trace 分开存储，避免用户体验层混入工程日志。
- 预算、肤质、场景等硬约束需要结构化存储，便于后续校验和复用。
- 用户反馈以事件流存储，长期偏好画像由事件聚合生成。
- Agent Trace 只记录摘要、状态和工具名，不记录密钥、完整 prompt、完整 embedding 或用户原图。
- Supabase 表必须启用 RLS；前端不直接持有 `service_role` key，所有写入经过 FastAPI。

## 2. 数据对象关系

```mermaid
erDiagram
  User ||--o{ Photo : uploads
  User ||--o{ StyleProfile : owns
  User ||--o{ UserFeedback : submits
  User ||--o{ UserStyleMemory : accumulates
  Photo ||--o{ StyleProfile : produces
  StyleProfile ||--o{ CreatorMatch : includes
  StyleProfile ||--o{ OutfitSuggestion : includes
  StyleProfile ||--o{ BeautyPlaybook : includes
  StyleProfile ||--o{ AgentTrace : has
  Creator ||--o{ CreatorMatch : matched_as
  Creator ||--o{ CreatorSourceVideo : publishes
  BeautyProduct ||--o{ BeautyPlaybookProduct : referenced_by
```

## 3. User 用户

匿名 MVP 可以不强制登录，但数据结构要支持长期 My Mirror。

### Table：`users`

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | uuid | 是 | 用户 ID，可对应 Supabase Auth user id |
| `display_name` | text | 否 | 用户昵称 |
| `avatar_url` | text | 否 | 用户头像 |
| `created_at` | timestamptz | 是 | 创建时间 |
| `updated_at` | timestamptz | 是 | 更新时间 |

MVP 可使用 `auth.users` 或匿名 `session_user_id`，不一定单独建 public users 表。

## 4. Photo 用户上传照片

### Table：`photos`

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | uuid | 是 | 照片 ID |
| `user_id` | uuid | 否 | 用户 ID，匿名可空 |
| `storage_key` | text | 是 | 私有对象存储 key |
| `content_type` | text | 是 | `image/jpeg`、`image/png`、`image/webp` |
| `size_bytes` | int | 是 | 文件大小 |
| `source` | text | 是 | `camera`、`upload` |
| `quality_status` | text | 是 | `usable`、`needs_retake`、`failed` |
| `quality_warnings` | jsonb | 是 | 光线、遮挡、角度等摘要 |
| `delete_after` | timestamptz | 是 | 默认 72 小时后删除 |
| `deleted_at` | timestamptz | 否 | 实际删除时间 |
| `created_at` | timestamptz | 是 | 创建时间 |

### 示例

```json
{
  "id": "photo_001",
  "user_id": "user_001",
  "storage_key": "private/photos/photo_001.webp",
  "content_type": "image/webp",
  "size_bytes": 482912,
  "source": "upload",
  "quality_status": "usable",
  "quality_warnings": [],
  "delete_after": "2026-05-14T13:00:00Z"
}
```

## 5. StyleProfile 风格档案

### Table：`style_profiles`

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | uuid | 是 | 风格档案 ID |
| `task_id` | uuid | 是 | 分析任务 ID |
| `user_id` | uuid | 否 | 用户 ID |
| `photo_id` | uuid | 否 | 使用的照片 ID |
| `status` | text | 是 | `completed`、`partial`、`failed` |
| `questionnaire` | jsonb | 是 | 用户问答 |
| `style_verdict` | jsonb | 是 | 风格判断 |
| `creator_matches` | jsonb | 是 | 博主匹配摘要 |
| `beauty_playbooks` | jsonb | 是 | 妆容学习卡 |
| `outfit_blueprint` | jsonb | 是 | 穿搭方案 |
| `avoidance_notes` | jsonb | 是 | 避雷和边界 |
| `memory_summary` | jsonb | 是 | 本次使用和更新的记忆 |
| `created_at` | timestamptz | 是 | 创建时间 |

### JSON 示例

```json
{
  "id": "profile_001",
  "task_id": "task_001",
  "style_verdict": {
    "main_style": "清透自然感",
    "secondary_style": "柔和通勤",
    "keywords": ["低饱和", "自然", "干净", "亲和"],
    "confidence": 0.78
  },
  "outfit_blueprint": {
    "colors": ["奶茶色", "米白", "浅灰"],
    "silhouette": ["高腰直筒裤", "轻薄衬衫", "短款针织"]
  },
  "creator_matches": [],
  "beauty_playbooks": [],
  "avoidance_notes": ["护肤建议不构成医疗诊断"]
}
```

## 6. Creator 博主信息

### Table：`creators`

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | text | 是 | 博主 ID |
| `platform` | text | 是 | 小红书、抖音、B站、Instagram 等 |
| `name` | text | 是 | 展示名 |
| `profile_url` | text | 否 | 主页链接 |
| `avatar_url` | text | 否 | 头像或样例图 |
| `external_user_id` | text | 否 | 平台侧用户标识，如抖音 open_id 或搜索结果可用的作者标识 |
| `source_channel` | text | 是 | `seed`、`douyin_search`、`douyin_oauth`、`manual` |
| `style_tags` | text[] | 是 | 风格标签 |
| `aura_tags` | text[] | 是 | 气质标签 |
| `face_feature_tags` | text[] | 否 | 可参考视觉特征标签，避免身份识别 |
| `suitable_for` | text[] | 是 | 适合学习的人群或场景 |
| `not_suitable_for` | text[] | 是 | 不建议照搬场景 |
| `learnable_parts` | jsonb | 是 | 可学习妆容、穿搭、镜头表达 |
| `risk_notes` | text[] | 是 | 滤镜、营销、浓妆等风险说明 |
| `embedding` | vector | 否 | 用于向量召回 |
| `created_at` | timestamptz | 是 | 创建时间 |

### 示例

```json
{
  "id": "creator_001",
  "platform": "xiaohongshu",
  "name": "示例博主 A",
  "style_tags": ["clean", "daily_work"],
  "aura_tags": ["soft", "friendly"],
  "learnable_parts": {
    "makeup": ["低饱和眼妆", "低位腮红"],
    "outfit": ["米白针织", "直筒裤比例"]
  },
  "risk_notes": ["部分内容滤镜较强，不建议照搬底妆亮度"]
}
```

### 6.1 CreatorSourceVideo 博主来源视频

该表用于承接抖音搜索/授权账号视频列表等外部视频来源。MIRA 不直接依赖平台页面爬取，优先通过官方 API 获取标题、封面、链接、点赞等公开元数据，再由 ingest worker 生成风格标签、可学习点和 embedding。

### Table：`creator_source_videos`

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | uuid | 是 | 内部视频记录 ID |
| `creator_id` | text | 否 | 关联到 `creators.id`，未归并前可为空 |
| `platform` | text | 是 | 默认 `douyin` |
| `external_video_id` | text | 是 | 抖音 video_id 或 item_id |
| `title` | text | 否 | 视频标题 |
| `cover_url` | text | 否 | 封面 URL |
| `video_url` | text | 否 | 抖音视频链接或官方返回链接 |
| `author_nickname` | text | 否 | 搜索结果中的作者昵称 |
| `author_avatar_url` | text | 否 | 作者头像 |
| `statistics` | jsonb | 是 | 点赞、评论等公开统计摘要 |
| `search_keyword` | text | 否 | 来源搜索词 |
| `source_api` | text | 是 | `dy_open_api.search.video`、`video.list` 等 |
| `raw_payload` | jsonb | 否 | 去敏后的原始响应片段，仅用于调试 |
| `ingest_status` | text | 是 | `new`、`parsed`、`embedded`、`rejected` |
| `created_at` | timestamptz | 是 | 创建时间 |
| `updated_at` | timestamptz | 是 | 更新时间 |

约束：

- `(platform, external_video_id)` 唯一。
- 不保存下载后的视频二进制，除非后续获得合规存储授权。
- `raw_payload` 不保存 access token、open_id 以外的敏感授权信息或用户隐私字段。

## 7. CreatorMatch 博主匹配结果

### Table：`creator_matches`

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | uuid | 是 | 匹配结果 ID |
| `task_id` | uuid | 是 | 分析任务 ID |
| `profile_id` | uuid | 否 | 风格档案 ID |
| `creator_id` | text | 是 | 博主 ID |
| `rank` | int | 是 | 排名 |
| `match_type` | text | 是 | `similar_face_structure`、`similar_aura`、`style_reference` |
| `confidence` | numeric | 是 | 0-1 |
| `similar_points` | jsonb | 是 | 相似点 |
| `learnable_parts` | jsonb | 是 | 适合学习部分 |
| `do_not_copy` | jsonb | 是 | 不建议照搬 |
| `rerank_reasons` | jsonb | 是 | rerank 原因 |
| `created_at` | timestamptz | 是 | 创建时间 |

## 8. BeautyProduct 美妆产品

### Table：`beauty_products`

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | text | 是 | 产品 ID |
| `brand` | text | 是 | 品牌 |
| `name` | text | 是 | 产品名 |
| `category` | text | 是 | `base_makeup`、`lip`、`blush`、`skincare` 等 |
| `price_cny` | int | 是 | 价格 |
| `skin_types` | text[] | 是 | 适合肤质 |
| `unsuitable_skin_types` | text[] | 是 | 不适合肤质 |
| `color_tone` | text | 否 | 色调 |
| `finish` | text | 否 | 妆效 |
| `concern_tags` | text[] | 是 | 控油、保湿、泛红等 |
| `risk_notes` | text[] | 是 | 风险提示 |
| `alternatives` | jsonb | 否 | 平替或升级选项 |
| `embedding` | vector | 否 | 检索向量 |
| `created_at` | timestamptz | 是 | 创建时间 |

## 9. BeautyPlaybook 妆容学习卡

### Table：`beauty_playbooks`

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | uuid | 是 | 学习卡 ID |
| `profile_id` | uuid | 是 | 风格档案 ID |
| `title` | text | 是 | 学习卡标题 |
| `based_on_creator_ids` | text[] | 是 | 来源博主 |
| `why_this_route` | text | 是 | 为什么适合 |
| `beginner_steps` | jsonb | 是 | 入门步骤 |
| `advanced_steps` | jsonb | 是 | 进阶步骤 |
| `product_suggestions` | jsonb | 是 | 产品建议 |
| `risk_notes` | jsonb | 是 | 风险提示 |
| `created_at` | timestamptz | 是 | 创建时间 |

## 10. OutfitSuggestion 穿搭建议

### Table：`outfit_suggestions`

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | uuid | 是 | 穿搭建议 ID |
| `profile_id` | uuid | 是 | 风格档案 ID |
| `scenario` | text | 是 | 场景 |
| `title` | text | 是 | 方案标题 |
| `colors` | text[] | 是 | 推荐颜色 |
| `silhouette` | text[] | 是 | 版型和轮廓 |
| `materials` | text[] | 是 | 材质 |
| `items` | jsonb | 是 | 单品列表 |
| `avoid` | jsonb | 是 | 避雷 |
| `seven_day_plan` | jsonb | 否 | 7 天尝试计划 |
| `created_at` | timestamptz | 是 | 创建时间 |

## 11. AgentTrace Agent 执行轨迹

### Table：`agent_traces`

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | uuid | 是 | Trace ID |
| `task_id` | uuid | 是 | 任务 ID |
| `user_id` | uuid | 否 | 用户 ID |
| `status` | text | 是 | `queued`、`running`、`completed`、`partial`、`failed` |
| `orchestrator_plan` | jsonb | 是 | Orchestrator 计划 |
| `steps` | jsonb | 是 | Agent step 列表 |
| `critic_corrections` | jsonb | 是 | Critic 修正 |
| `memory_updates` | jsonb | 是 | 记忆更新 |
| `started_at` | timestamptz | 是 | 开始时间 |
| `completed_at` | timestamptz | 否 | 完成时间 |

### JSON 示例

```json
{
  "task_id": "task_001",
  "steps": [
    {
      "agent": "Orchestrator Agent",
      "status": "completed",
      "summary": "生成完整分析任务计划",
      "tools": ["task_planner"],
      "duration_ms": 1200
    },
    {
      "agent": "Mirror Match Agent",
      "status": "completed",
      "summary": "检索到 6 个相似风格博主",
      "tools": ["face_embedding_tool", "creator_vector_search"],
      "duration_ms": 3200
    }
  ]
}
```

## 12. UserFeedback 用户反馈

### Table：`user_feedback`

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | uuid | 是 | 反馈 ID |
| `user_id` | uuid | 否 | 用户 ID |
| `task_id` | uuid | 是 | 任务 ID |
| `profile_id` | uuid | 否 | 风格档案 ID |
| `target_type` | text | 是 | `creator`、`style`、`beauty_playbook`、`product`、`outfit`、`overall` |
| `target_id` | text | 否 | 被反馈对象 ID |
| `event_type` | text | 是 | `like`、`dislike`、`save`、`too_expensive`、`wrong_skin_type`、`too_sweet`、`more_daily` |
| `reason` | text | 否 | 用户原因 |
| `metadata` | jsonb | 否 | 额外上下文 |
| `created_at` | timestamptz | 是 | 创建时间 |

## 13. UserStyleMemory 用户偏好记忆

### Table：`user_style_memory`

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | uuid | 是 | 记忆 ID |
| `user_id` | uuid | 是 | 用户 ID |
| `memory_type` | text | 是 | `liked_style`、`disliked_style`、`liked_creator`、`budget_limit` 等 |
| `target` | text | 是 | 偏好对象 |
| `weight` | numeric | 是 | 权重，范围可为 -1 到 1 |
| `source_feedback_id` | uuid | 否 | 来源反馈 |
| `last_seen_at` | timestamptz | 是 | 最近更新 |
| `created_at` | timestamptz | 是 | 创建时间 |

### 示例

```json
{
  "user_id": "user_001",
  "memory_type": "disliked_style",
  "target": "sweet_cute",
  "weight": -0.35,
  "source_feedback_id": "feedback_001",
  "last_seen_at": "2026-05-11T13:05:00Z"
}
```

## 14. 建议索引

| 表 | 索引 |
|---|---|
| `photos` | `(user_id, created_at desc)`、`(delete_after) where deleted_at is null` |
| `style_profiles` | `(user_id, created_at desc)`、`(task_id)` |
| `creators` | GIN `style_tags`、GIN `aura_tags`、HNSW `embedding` |
| `creator_source_videos` | `(platform, external_video_id)` unique、`(creator_id)`、`(search_keyword)`、`(ingest_status)` |
| `beauty_products` | `(price_cny)`、GIN `skin_types`、GIN `concern_tags`、HNSW `embedding` |
| `creator_matches` | `(profile_id, rank)`、`(creator_id)` |
| `agent_traces` | `(task_id)`、`(status)` |
| `user_feedback` | `(user_id, created_at desc)`、`(target_type, target_id)` |
| `user_style_memory` | `(user_id, memory_type)`、`(user_id, target)` |

## 15. 和当前 Supabase MVP 的关系

当前迁移文件已经包含：

- `style_sessions`
- `style_profiles`
- `feedback_events`
- `style_references`
- `product_catalog`

新版 schema 可以渐进迁移：

1. 先新增 `agent_traces`，支持 Trace 页面。
2. 再新增 `creators` 和 `creator_matches`，替换泛化的 `style_references`。
3. 新增 `creator_source_videos`，把抖音搜索/授权视频接入为可审计的 ingest 来源。
4. 将 `product_catalog` 扩展或迁移为 `beauty_products`。
5. 新增 `user_feedback` 和 `user_style_memory`，形成长期记忆。
6. 需要登录后再正式引入 `users` 和 My Mirror 历史档案。
