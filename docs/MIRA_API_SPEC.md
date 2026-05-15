# MIRA API Spec

版本：v0.2  
日期：2026-05-11  
目标：定义前端和后端通信协议，支撑 Mirror Studio、My Mirror、Agent Trace 和用户反馈。

## 1. 基础约定

Base URL：

```text
http://127.0.0.1:8000/api/v1
```

生产环境由前端环境变量指定：

```text
NEXT_PUBLIC_MIRA_API_URL=https://api.example.com
```

返回格式：

- 成功：返回业务 JSON。
- 失败：返回标准错误对象。

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "questionnaire.budget_max must be greater than budget_min",
    "details": {}
  }
}
```

当前 MVP 兼容说明：

- 当前已实现接口是 `POST /api/v1/style-profile`，把上传照片和启动分析合并在一次请求里。
- 本文档定义下一版目标接口：`/upload`、`/analyze`、`/result/{task_id}`、`/trace/{task_id}`、`/feedback`、`/profile/{user_id}`。
- 迁移期可以保留 `POST /style-profile` 作为兼容接口。

## 2. 错误码

| HTTP | code | 场景 |
|---|---|---|
| 400 | `BAD_REQUEST` | 请求格式错误 |
| 401 | `UNAUTHORIZED` | 未登录或 token 无效 |
| 403 | `FORBIDDEN` | 无权访问该资源 |
| 404 | `NOT_FOUND` | task、profile、photo 不存在 |
| 409 | `TASK_STATE_CONFLICT` | 任务状态不允许当前操作 |
| 413 | `FILE_TOO_LARGE` | 图片超过限制 |
| 415 | `UNSUPPORTED_MEDIA_TYPE` | 图片格式不支持 |
| 422 | `VALIDATION_ERROR` | 参数校验失败 |
| 429 | `RATE_LIMITED` | 请求过快 |
| 500 | `INTERNAL_ERROR` | 未预期服务端错误 |
| 502 | `UPSTREAM_ERROR` | LLM、向量库、存储等外部服务失败 |
| 503 | `SERVICE_UNAVAILABLE` | 服务暂不可用 |

## 3. POST /api/upload

上传用户照片，返回 `photo_id`。照片只用于风格分析，不做人脸身份识别。

### Request

Content-Type：`multipart/form-data`

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `image` | File | 是 | JPEG、PNG、WEBP |
| `user_id` | string | 否 | 匿名用户可不传 |
| `source` | string | 否 | `camera` 或 `upload` |

### Response

```json
{
  "photo_id": "photo_001",
  "storage_key": "private/photos/photo_001.webp",
  "content_type": "image/webp",
  "size_bytes": 482912,
  "status": "uploaded",
  "delete_after": "2026-05-14T13:00:00Z",
  "quality_check": {
    "status": "usable",
    "warnings": [],
    "suggestion": null
  }
}
```

### 字段说明

| 字段 | 类型 | 说明 |
|---|---|---|
| `photo_id` | string | 照片资源 ID |
| `storage_key` | string | 服务端私有存储 key，不暴露公开 URL |
| `delete_after` | ISO datetime | 默认 72 小时后删除 |
| `quality_check.status` | enum | `usable`、`needs_retake`、`failed` |
| `quality_check.warnings` | string[] | 光线、角度、遮挡等提示 |

### 错误

- `413 FILE_TOO_LARGE`
- `415 UNSUPPORTED_MEDIA_TYPE`
- `422 VALIDATION_ERROR`
- `502 UPSTREAM_ERROR`

## 4. POST /api/analyze

启动多 Agent 分析流程。该接口只创建任务并返回 `task_id`，前端后续轮询或订阅结果。

### Request

```json
{
  "user_id": "user_001",
  "photo_id": "photo_001",
  "analysis_goal": "full_style_analysis",
  "questionnaire": {
    "age_range": "18-24",
    "scenario": "daily_work",
    "skin_type": "sensitive",
    "budget_min": 100,
    "budget_max": 300,
    "style_goal": "更日常通勤，不要太甜美",
    "avoid": ["too_sweet", "too_expensive", "too_influencer"],
    "makeup_experience": "beginner",
    "hair_preference": "low_maintenance",
    "color_preference": "muted"
  },
  "options": {
    "include_agent_trace": true,
    "use_memory": true
  }
}
```

### Request 字段

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `user_id` | string | 否 | 匿名模式可为空 |
| `photo_id` | string | 是 | `/api/upload` 返回的照片 ID |
| `analysis_goal` | enum | 是 | `creator_match_only`、`outfit_only`、`beauty_only`、`full_style_analysis` |
| `questionnaire.age_range` | enum | 是 | `18-24`、`25-30`、`31-40`、`40+` |
| `questionnaire.scenario` | enum | 是 | `daily_work`、`interview`、`date`、`travel`、`formal` |
| `questionnaire.skin_type` | enum | 是 | `dry`、`oily`、`combination`、`sensitive`、`normal`、`unknown` |
| `questionnaire.budget_min` | number | 是 | 最低预算，单位 CNY |
| `questionnaire.budget_max` | number | 是 | 最高预算，单位 CNY |
| `questionnaire.style_goal` | string | 是 | 用户目标 |
| `questionnaire.avoid` | string[] | 否 | 避雷项 |
| `options.include_agent_trace` | boolean | 否 | 是否记录可观测 trace，默认 true |
| `options.use_memory` | boolean | 否 | 是否读取历史偏好，默认 true |

### Response

```json
{
  "task_id": "task_001",
  "status": "queued",
  "created_at": "2026-05-11T13:00:00Z",
  "estimated_seconds": 20,
  "next_poll_after_ms": 1200,
  "orchestrator_preview": {
    "required_agents": [
      "Mirror Match Agent",
      "Style & Outfit Agent",
      "Creator Beauty Agent",
      "Critic & Memory Agent"
    ],
    "reason": "用户请求完整风格方案，且照片质量可分析。"
  }
}
```

### 错误

- `404 NOT_FOUND`：photo_id 不存在。
- `409 TASK_STATE_CONFLICT`：照片已经过期或被删除。
- `422 VALIDATION_ERROR`：预算范围、枚举值或问答字段非法。

## 5. GET /api/result/{task_id}

获取分析结果。任务未完成时返回状态和当前进度；任务完成时返回完整结果。

### Response：running

```json
{
  "task_id": "task_001",
  "status": "running",
  "current_agent": "Creator Beauty Agent",
  "progress": {
    "completed": 2,
    "total": 5,
    "message": "正在反推可学习的妆容路线"
  },
  "next_poll_after_ms": 1500
}
```

### Response：completed

```json
{
  "task_id": "task_001",
  "status": "completed",
  "profile_id": "profile_001",
  "style_verdict": {
    "main_style": "清透自然感",
    "secondary_style": "柔和通勤",
    "keywords": ["低饱和", "自然", "干净", "亲和"],
    "confidence": 0.78
  },
  "outfit_blueprint": {
    "colors": ["奶茶色", "米白", "浅灰"],
    "silhouette": ["高腰直筒裤", "轻薄衬衫", "短款针织"],
    "materials": ["细棉", "低反光针织"],
    "avoid": ["大面积高饱和粉色", "强网红感套装"]
  },
  "creator_matches": [
    {
      "creator_id": "creator_001",
      "name": "示例博主 A",
      "platform": "xiaohongshu",
      "confidence": 0.82,
      "similar_points": ["眉眼重心清晰", "色彩浓度克制"],
      "learnable_parts": ["低饱和眼妆结构", "低位腮红减少甜美感"],
      "do_not_copy": ["不照搬强滤镜底妆"]
    }
  ],
  "beauty_playbooks": [
    {
      "title": "低饱和通勤清透妆",
      "beginner_steps": ["轻薄底妆统一肤色", "低饱和棕灰眼影打底"],
      "product_suggestions": [
        {
          "product_id": "product_001",
          "name": "示例轻薄底妆",
          "category": "base_makeup",
          "price_cny": 159,
          "why_fit": "预算内，适合轻薄底妆方向",
          "risk_note": "敏感肌先局部试用"
        }
      ]
    }
  ],
  "avoidance_notes": [
    "避免高饱和甜美腮红大面积使用",
    "护肤建议不构成医疗诊断"
  ],
  "memory_summary": {
    "used_memory": true,
    "applied_preferences": ["降低甜美风权重", "优先通勤场景"]
  },
  "agent_trace": "/api/v1/trace/task_001"
}
```

### 状态枚举

| status | 说明 |
|---|---|
| `queued` | 已创建，等待执行 |
| `running` | Agent 正在执行 |
| `completed` | 已完成 |
| `partial` | 部分完成，部分 Agent 失败 |
| `failed` | 失败 |
| `expired` | 任务或照片已过期 |

### 错误

- `404 NOT_FOUND`
- `500 INTERNAL_ERROR`

## 6. GET /api/trace/{task_id}

获取 Agent Trace 执行轨迹。该接口用于 Agent Trace Page，不面向普通用户主流程。

### Response

```json
{
  "task_id": "task_001",
  "status": "completed",
  "started_at": "2026-05-11T13:00:01Z",
  "completed_at": "2026-05-11T13:00:19Z",
  "orchestrator_plan": {
    "task_type": "full_style_analysis",
    "required_agents": [
      "Mirror Match Agent",
      "Style & Outfit Agent",
      "Creator Beauty Agent",
      "Critic & Memory Agent"
    ],
    "hard_constraints": {
      "budget_max": 300,
      "skin_type": "sensitive"
    }
  },
  "steps": [
    {
      "step_id": "step_001",
      "agent": "Orchestrator Agent",
      "status": "completed",
      "summary": "生成完整分析任务计划",
      "tools": ["task_planner"],
      "duration_ms": 1200
    },
    {
      "step_id": "step_002",
      "agent": "Mirror Match Agent",
      "status": "completed",
      "summary": "检索到 6 个相似风格博主",
      "tools": ["face_embedding_tool", "creator_vector_search"],
      "duration_ms": 3200
    }
  ],
  "critic_corrections": [
    {
      "target": "creator_matches[0].summary",
      "before": "你长得像这位博主",
      "after": "这位博主的妆容结构有部分可参考",
      "reason": "避免绝对化相似面容表达"
    }
  ],
  "memory_updates": [
    {
      "event_type": "disliked_style",
      "target": "sweet_cute",
      "weight_delta": -0.35
    }
  ]
}
```

### 字段说明

| 字段 | 类型 | 说明 |
|---|---|---|
| `orchestrator_plan` | object | 编排计划 |
| `steps` | AgentTraceStep[] | Agent 执行步骤 |
| `critic_corrections` | object[] | Critic 修正记录 |
| `memory_updates` | object[] | 本次写入的偏好记忆 |

### 安全规则

- 不返回原始用户照片。
- 不返回密钥、完整 prompt、完整 embedding。
- 工具输入输出只返回摘要。

## 7. POST /api/feedback

提交用户反馈，用于更新 My Mirror 和长期偏好记忆。

### Request

```json
{
  "user_id": "user_001",
  "task_id": "task_001",
  "profile_id": "profile_001",
  "target_type": "creator",
  "target_id": "creator_001",
  "event_type": "like",
  "reason": "这个博主的通勤感比较适合我",
  "metadata": {
    "style_tags": ["clean", "daily_work"]
  }
}
```

### Request 字段

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `user_id` | string | 否 | 匿名 session 可以为空 |
| `task_id` | string | 是 | 任务 ID |
| `profile_id` | string | 否 | 风格档案 ID |
| `target_type` | enum | 是 | `creator`、`style`、`beauty_playbook`、`product`、`outfit`、`overall` |
| `target_id` | string | 否 | 被反馈对象 ID |
| `event_type` | enum | 是 | `like`、`dislike`、`save`、`too_expensive`、`wrong_skin_type`、`too_sweet`、`more_daily`、`other` |
| `reason` | string | 否 | 用户补充原因 |
| `metadata` | object | 否 | 标签、权重、上下文 |

### Response

```json
{
  "feedback_id": "feedback_001",
  "task_id": "task_001",
  "created_at": "2026-05-11T13:05:00Z",
  "memory_update": {
    "applied": true,
    "event_type": "liked_creator",
    "target": "creator_001",
    "weight_delta": 0.25,
    "message": "已记住：下次会提高相似通勤参考的权重。"
  }
}
```

### 错误

- `404 NOT_FOUND`：task 或 target 不存在。
- `422 VALIDATION_ERROR`：反馈类型非法。

## 8. GET /api/profile/{user_id}

获取用户的 My Mirror 风格档案。

### Query 参数

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `include_history` | boolean | 否 | 是否返回历史记录，默认 true |
| `limit` | number | 否 | 历史记录数量，默认 10 |

### Response

```json
{
  "user_id": "user_001",
  "current_profile": {
    "profile_id": "profile_001",
    "task_id": "task_001",
    "created_at": "2026-05-11T13:00:19Z",
    "style_verdict": {
      "main_style": "清透自然感",
      "secondary_style": "柔和通勤",
      "keywords": ["低饱和", "自然", "干净", "亲和"]
    }
  },
  "memory": {
    "liked_styles": ["retro_hongkong", "clean_daily"],
    "disliked_styles": ["sweet_cute"],
    "budget_limit": 300,
    "scene_priority": ["daily_work"]
  },
  "favorites": {
    "creators": ["creator_001"],
    "beauty_playbooks": ["playbook_001"],
    "outfits": ["outfit_001"],
    "products": []
  },
  "history": [
    {
      "task_id": "task_001",
      "profile_id": "profile_001",
      "created_at": "2026-05-11T13:00:19Z",
      "summary": "清透自然感 + 柔和通勤"
    }
  ]
}
```

### 错误

- `404 NOT_FOUND`
- `403 FORBIDDEN`

## 9. 兼容接口：POST /api/v1/style-profile

当前 MVP 已实现该接口。它把 `/upload` 和 `/analyze` 合并为一次同步请求。

### Request

Content-Type：`multipart/form-data`

| 字段 | 类型 | 必填 |
|---|---|---|
| `image` | File | 是 |
| `questionnaire` | JSON string | 是 |

### Response

当前返回字段：

```json
{
  "session_id": "uuid",
  "image_asset": {},
  "image_signals": {},
  "profile": {},
  "trace": []
}
```

迁移建议：

- `session_id` 逐步改名为 `task_id` 或同时返回两个字段。
- `trace` 升级为 `AgentTrace` 完整结构。
- `profile` 扩展为 `style_verdict`、`creator_matches`、`beauty_playbooks`、`outfit_blueprint`。
