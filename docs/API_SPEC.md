# API_SPEC.md

Version: 0.1
Date: 2026-05-12
Status: Backend implementation contract before route development

This document defines the target public API for MIRA. The MVP backend may keep the existing `POST /api/v1/style-profile` compatibility route during migration, but new backend work should implement the contracts below first.

## 1. Global Contract

Base path:

```text
/api
```

Optional versioned mirror during migration:

```text
/api/v1
```

Content types:

- JSON endpoints use `application/json`.
- `POST /api/analyze` accepts `multipart/form-data` for direct image upload and may also accept JSON with `image_url` or `image_base64`.
- All timestamps are ISO 8601 UTC strings.
- All money values are in CNY unless explicitly documented.

Standard error body:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "budget_max must be greater than budget_min",
    "details": {
      "field": "user_preferences.budget_max"
    },
    "request_id": "req_01HY..."
  }
}
```

Common error codes:

| HTTP | Code | Meaning |
|---|---|---|
| 400 | `BAD_REQUEST` | Malformed request body or unsupported parameter combination |
| 401 | `UNAUTHORIZED` | Missing or invalid auth/session token |
| 403 | `FORBIDDEN` | User cannot access this task or profile |
| 404 | `NOT_FOUND` | Task, trace, profile, image, or feedback target does not exist |
| 409 | `TASK_STATE_CONFLICT` | Task state does not allow the requested action |
| 413 | `FILE_TOO_LARGE` | Uploaded image exceeds limit |
| 415 | `UNSUPPORTED_MEDIA_TYPE` | Image format is not JPEG, PNG, or WEBP |
| 422 | `VALIDATION_ERROR` | Field-level validation failed |
| 429 | `RATE_LIMITED` | Too many requests |
| 500 | `INTERNAL_ERROR` | Unexpected backend failure |
| 502 | `UPSTREAM_ERROR` | LLM, storage, retrieval, or external provider failed |
| 503 | `SERVICE_UNAVAILABLE` | Required service is temporarily unavailable |

Task statuses:

| Status | Meaning |
|---|---|
| `queued` | Task was accepted and is waiting to run |
| `running` | One or more agents are executing |
| `completed` | Full result is ready |
| `partial` | Some agents failed, but a usable partial result exists |
| `failed` | No usable result can be produced |
| `expired` | Task result or source image is no longer available |

## 2. MVP Priority

Implement these first:

1. `POST /api/analyze`
2. `GET /api/result/{task_id}`
3. `GET /api/trace/{task_id}`

Then add:

4. `POST /api/feedback`
5. `GET /api/profile/{user_id}`

## 3. POST /api/analyze

Starts one analysis task from an uploaded image and user preferences. The endpoint must create a task quickly and return `task_id`; it should not block until all agents finish.

### Request: multipart form

```text
Content-Type: multipart/form-data
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `image` | File | Yes, unless `image_url` or `image_base64` is provided | JPEG, PNG, or WEBP |
| `user_id` | string | No | Anonymous MVP sessions may omit this |
| `image_url` | string | No | Server-accessible image URL; do not expose private object keys to clients |
| `image_base64` | string | No | Only for small demo payloads; reject large base64 bodies |
| `user_preferences` | JSON string | Yes | Must match `AnalyzeUserPreferences` below |
| `options` | JSON string | No | Must match `AnalyzeOptions` below |

### Request: JSON alternative

```json
{
  "user_id": "user_001",
  "image_url": "https://example.com/private-signed-image.webp",
  "user_preferences": {
    "age_range": "18-24",
    "scenario": "daily_work",
    "skin_type": "sensitive",
    "budget_min": 100,
    "budget_max": 300,
    "style_goal": "日常通勤，清爽自然，不要太甜美",
    "avoid": ["too_sweet", "too_expensive", "heavy_filter"],
    "makeup_experience": "beginner",
    "hair_preference": "low_maintenance",
    "color_preference": "muted",
    "creator_platforms": ["xiaohongshu", "douyin"]
  },
  "options": {
    "analysis_goal": "full_style_analysis",
    "include_agent_trace": true,
    "use_memory": true,
    "max_creator_matches": 5
  }
}
```

### AnalyzeUserPreferences

| Field | Type | Required | Allowed values / constraints |
|---|---|---|---|
| `age_range` | enum | Yes | `18-24`, `25-30`, `31-40`, `40+`, `unknown` |
| `scenario` | enum | Yes | `daily_work`, `interview`, `date`, `travel`, `formal`, `school`, `other` |
| `skin_type` | enum | Yes | `dry`, `oily`, `combination`, `sensitive`, `normal`, `unknown` |
| `budget_min` | number | Yes | `>= 0` |
| `budget_max` | number | Yes | Must be `>= budget_min` |
| `style_goal` | string | Yes | 1-500 characters |
| `avoid` | string[] | No | User dislikes, hard avoid tags, or style risks |
| `makeup_experience` | enum | No | `beginner`, `intermediate`, `advanced`, `unknown` |
| `hair_preference` | string | No | Free-form or controlled tag |
| `color_preference` | string | No | Free-form or controlled tag |
| `creator_platforms` | string[] | No | Preferred creator platforms |

### AnalyzeOptions

| Field | Type | Default | Notes |
|---|---|---|---|
| `analysis_goal` | enum | `full_style_analysis` | `creator_match_only`, `outfit_only`, `beauty_only`, `full_style_analysis` |
| `include_agent_trace` | boolean | `true` | If false, persist minimal trace for debugging but hide detailed trace response |
| `use_memory` | boolean | `true` | Reads My Mirror memory if `user_id` exists |
| `max_creator_matches` | integer | `5` | Range 1-10 |

### Response: 202 Accepted

```json
{
  "task_id": "task_01HY8Q6T5P4S9N0E5K8E0N7D2C",
  "status": "queued",
  "created_at": "2026-05-12T00:30:00Z",
  "estimated_seconds": 20,
  "next_poll_after_ms": 1200,
  "links": {
    "result": "/api/result/task_01HY8Q6T5P4S9N0E5K8E0N7D2C",
    "trace": "/api/trace/task_01HY8Q6T5P4S9N0E5K8E0N7D2C"
  },
  "orchestrator_preview": {
    "analysis_goal": "full_style_analysis",
    "selected_agents": [
      "orchestrator",
      "mirror_match",
      "style_outfit",
      "creator_reference",
      "critic_memory"
    ],
    "reason": "完整风格分析需要整体相似博主检索、风格方向、博主参考解释、产品过滤和最终安全审校。"
  }
}
```

### Failure behavior

- If the image is unusable, return `422 VALIDATION_ERROR` when no analysis can start.
- If quality is weak but usable, create a task and record warnings in trace.
- If memory lookup fails, continue without memory and mark trace step as `degraded`.

## 4. GET /api/result/{task_id}

Returns task progress or the final user-facing analysis result.

### Response: running

```json
{
  "task_id": "task_01HY8Q6T5P4S9N0E5K8E0N7D2C",
  "status": "running",
  "current_agent": "creator_reference",
  "progress": {
    "completed": 3,
    "total": 5,
    "message": "正在解释整体相似博主和可参考的风格方向。"
  },
  "next_poll_after_ms": 1500
}
```

### Response: completed

```json
{
  "task_id": "task_01HY8Q6T5P4S9N0E5K8E0N7D2C",
  "status": "completed",
  "profile_id": "profile_01HY8Q8F4GJQ3C1X6J6J4K4K5A",
  "completed_at": "2026-05-12T00:30:22Z",
  "result": {
    "style_verdict": {
      "main_style": "清透自然感",
      "secondary_style": "柔和通勤",
      "keywords": ["低饱和", "干净", "亲和", "日常"],
      "confidence": 0.78,
      "summary": "更适合用克制色彩和清晰轮廓建立稳定气质。"
    },
    "creator_matches": [
      {
        "creator_id": "creator_001",
        "name": "示例博主 A",
        "platform": "xiaohongshu",
        "confidence": 0.82,
        "match_type": "similar_aura",
        "match_reasons": ["整体面部气质偏清透自然", "视频视觉氛围和色彩浓度克制"],
        "reference_directions": ["低饱和整体风格", "日常通勤视觉氛围", "干净轻量的穿搭色系"],
        "do_not_copy": ["不要照搬强滤镜质感", "不要把相似理解成身份或长相判断"],
        "representative_videos": [
          {
            "video_id": "video_001",
            "title": "示例日常通勤风格视频",
            "thumbnail_url": "https://example.com/thumb.webp"
          }
        ]
      }
    ],
    "outfit_blueprint": {
      "colors": ["奶茶色", "米白", "浅灰"],
      "silhouette": ["高腰直筒裤", "轻薄衬衫", "短款针织"],
      "materials": ["细棉", "低反光针织"],
      "avoid": ["大面积高饱和粉色", "强网红感套装"]
    },
    "creator_references": [
      {
        "creator_id": "creator_001",
        "title": "适合作为清透通勤风格参考",
        "based_on_creator_ids": ["creator_001"],
        "why_reference": "这类博主的整体视觉表达和用户目标接近，适合参考其低饱和、日常感、轻量化风格。",
        "reference_directions": ["整体妆造氛围", "低饱和色彩", "日常穿搭色系"],
        "not_for": ["不做局部眉眼唇照搬", "不做身份相似判断"]
      }
    ],
    "product_recommendations": [
      {
        "product_id": "product_001",
        "category": "base_makeup",
        "name": "示例轻薄底妆",
        "price_cny": 159,
        "why_fit": "符合清透自然、日常通勤和预算上限。",
        "risk_note": "敏感肌先局部试用；不构成医疗建议。"
      }
    ],
    "safety_warnings": [
      "妆容和护肤建议只用于日常风格参考，不构成医疗或皮肤诊断。"
    ],
    "memory_summary": {
      "used_memory": true,
      "applied_preferences": ["降低甜美风格权重", "优先通勤场景"]
    }
  },
  "links": {
    "trace": "/api/trace/task_01HY8Q6T5P4S9N0E5K8E0N7D2C",
    "profile": "/api/profile/user_001"
  }
}
```

### Response: partial

```json
{
  "task_id": "task_01HY8Q6T5P4S9N0E5K8E0N7D2C",
  "status": "partial",
  "result": {
    "style_verdict": {
      "main_style": "清透自然感",
      "confidence": 0.71
    },
    "creator_matches": [],
    "outfit_blueprint": {
      "colors": ["米白", "浅灰"],
      "silhouette": ["直筒裤", "轻薄上衣"]
    },
    "creator_references": [],
    "product_recommendations": []
  },
  "degraded_reason": "creator retrieval unavailable; returned style and outfit guidance only.",
  "links": {
    "trace": "/api/trace/task_01HY8Q6T5P4S9N0E5K8E0N7D2C"
  }
}
```

### Errors

- `404 NOT_FOUND` if `task_id` does not exist.
- `403 FORBIDDEN` if the task belongs to a different authenticated user.
- `410 TASK_EXPIRED` may be added later if old task payloads are purged.

## 5. GET /api/trace/{task_id}

Returns the agent execution trace for judges, developers, and the Agent Trace page. This is observability data, not the primary user result.

### Response

```json
{
  "task_id": "task_01HY8Q6T5P4S9N0E5K8E0N7D2C",
  "status": "completed",
  "started_at": "2026-05-12T00:30:01Z",
  "completed_at": "2026-05-12T00:30:22Z",
  "orchestrator_plan": {
    "analysis_goal": "full_style_analysis",
    "selected_agents": ["mirror_match", "style_outfit", "creator_reference", "critic_memory"],
    "execution_order": [
      ["mirror_match"],
      ["style_outfit", "creator_reference"],
      ["critic_memory"]
    ],
    "hard_constraints": {
      "budget_max": 300,
      "skin_type": "sensitive",
      "scenario": "daily_work"
    }
  },
  "steps": [
    {
      "step_id": "step_001",
      "agent": "orchestrator",
      "status": "completed",
      "started_at": "2026-05-12T00:30:01Z",
      "completed_at": "2026-05-12T00:30:02Z",
      "duration_ms": 940,
      "summary": "Generated a full analysis plan with four specialist agents.",
      "tool_calls": [
        {
          "tool_name": "memory_lookup",
          "status": "completed",
          "duration_ms": 120,
          "input_summary": "user_id only",
          "output_summary": "2 preference memories found"
        }
      ],
      "warnings": []
    }
  ],
  "critic_corrections": [
    {
      "target": "creator_matches[0].match_reasons",
      "before_summary": "Overstated face similarity.",
      "after_summary": "Rewritten as learnable makeup and style reference.",
      "reason": "Avoid identity-like face comparison."
    }
  ],
  "memory_updates": [
    {
      "memory_type": "disliked_style",
      "target": "sweet_cute",
      "weight_delta": -0.2,
      "source": "user_preferences.avoid"
    }
  ]
}
```

### Trace privacy rules

The trace must not return:

- Raw user images.
- Full prompts.
- Secrets, API keys, signed storage URLs, or service role tokens.
- Full embeddings or raw vector payloads.
- Any face identity claim.

Trace may return:

- Agent names, statuses, durations, and summaries.
- Tool names and sanitized input/output summaries.
- Schema validation failures.
- Degradation decisions.
- Critic rewrites as summaries, not necessarily full raw text.

## 6. POST /api/feedback

Stores explicit user feedback and updates My Mirror memory when possible.

### Request

```json
{
  "user_id": "user_001",
  "task_id": "task_01HY8Q6T5P4S9N0E5K8E0N7D2C",
  "profile_id": "profile_01HY8Q8F4GJQ3C1X6J6J4K4K5A",
  "target_type": "creator",
  "target_id": "creator_001",
  "event_type": "like",
  "reason": "这个博主的通勤感更适合我",
  "metadata": {
    "style_tags": ["clean", "daily_work"]
  }
}
```

### Fields

| Field | Type | Required | Notes |
|---|---|---|---|
| `user_id` | string | No | Required for durable memory; optional for anonymous local feedback |
| `task_id` | string | Yes | Source task |
| `profile_id` | string | No | Source profile if already created |
| `target_type` | enum | Yes | `creator`, `style`, `beauty_playbook`, `product`, `outfit`, `overall` |
| `target_id` | string | No | Required unless `target_type` is `overall` |
| `event_type` | enum | Yes | `like`, `dislike`, `save`, `too_expensive`, `wrong_skin_type`, `too_sweet`, `more_daily`, `not_me`, `other` |
| `reason` | string | No | 0-500 characters |
| `metadata` | object | No | Sanitized client context |

### Response: 201 Created

```json
{
  "feedback_id": "feedback_01HY8QAFZP2G8Z9V6R5V0N2DJH",
  "task_id": "task_01HY8Q6T5P4S9N0E5K8E0N7D2C",
  "created_at": "2026-05-12T00:35:00Z",
  "memory_update": {
    "applied": true,
    "memory_type": "liked_creator",
    "target": "creator_001",
    "weight_delta": 0.25,
    "message": "已记住：下次会提高相似通勤参考的权重。"
  }
}
```

### Failure behavior

- If memory write fails, still persist feedback if possible and return `memory_update.applied = false`.
- If `target_id` is unknown but feedback is otherwise valid, store the event with `memory_update.applied = false`.

## 7. GET /api/profile/{user_id}

Returns the current My Mirror profile and preference memory for a user.

### Query parameters

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `include_history` | boolean | `true` | Include recent profile runs |
| `limit` | integer | `10` | Range 1-50 |

### Response

```json
{
  "user_id": "user_001",
  "current_profile": {
    "profile_id": "profile_01HY8Q8F4GJQ3C1X6J6J4K4K5A",
    "task_id": "task_01HY8Q6T5P4S9N0E5K8E0N7D2C",
    "created_at": "2026-05-12T00:30:22Z",
    "style_verdict": {
      "main_style": "清透自然感",
      "secondary_style": "柔和通勤",
      "keywords": ["低饱和", "干净", "亲和", "日常"]
    }
  },
  "memory": {
    "liked_styles": ["clean_daily"],
    "disliked_styles": ["sweet_cute"],
    "liked_creators": ["creator_001"],
    "budget_limit_cny": 300,
    "scene_priority": ["daily_work"],
    "skin_type": "sensitive"
  },
  "favorites": {
    "creators": ["creator_001"],
    "outfits": ["outfit_001"],
    "products": ["product_001"]
  },
  "history": [
    {
      "task_id": "task_01HY8Q6T5P4S9N0E5K8E0N7D2C",
      "profile_id": "profile_01HY8Q8F4GJQ3C1X6J6J4K4K5A",
      "created_at": "2026-05-12T00:30:22Z",
      "summary": "清透自然感 + 柔和通勤"
    }
  ]
}
```

### Errors

- `404 NOT_FOUND` if no profile exists for the user.
- `403 FORBIDDEN` if authenticated user cannot read this profile.

## 8. Compatibility Route

Existing route:

```text
POST /api/v1/style-profile
```

Migration rule:

- Keep it for local demo stability until the async task APIs are implemented.
- New frontend work should move to `POST /api/analyze` plus polling `GET /api/result/{task_id}`.
- During migration, `session_id` may be aliased to `task_id`, and existing `trace` arrays should be transformed into the `GET /api/trace/{task_id}` response shape.
