# AGENT_IO_SCHEMA.md

Version: 0.2
Date: 2026-05-14
Status: Backend and agent implementation contract

This document defines the input and output boundaries for the MIRA multi-agent system. The goal is to keep DeepSeek, OpenAI-compatible providers, and backend orchestration from turning into untyped helper functions.

Every agent must:

- Receive a typed input object.
- Return a typed output object.
- Write only its owned section of shared state.
- Record at least one trace step.
- Validate LLM output before it enters shared state.
- Degrade explicitly when a tool or model call fails.

## 1. Shared State

```ts
type MiraAgentState = {
  task_id: string;
  user_id?: string;
  image_ref: ImageRef;
  user_preferences: AnalyzeUserPreferences;
  memory_context?: MemoryContext;
  persona?: UserPersona;
  retry_context?: RetryContext;
  orchestrator?: OrchestratorOutput;
  mirror_match?: MirrorMatchOutput;
  style_outfit?: StyleOutfitOutput;
  creator_reference?: CreatorReferenceOutput;
  critic_memory?: CriticMemoryOutput;
  critic_verdict?: "PASS" | "CORRECTED" | "REJECT";
  final_result?: AnalysisResult;
  trace: AgentTraceStep[];
};
```

Owned keys:

| Agent | May write |
|---|---|
| Orchestrator Agent | `orchestrator`, `persona`, `trace` |
| Mirror Match Agent | `mirror_match`, `retry_context`, `trace` |
| Style & Outfit Agent | `style_outfit`, `trace` |
| Creator Reference Agent | `creator_reference`, `trace` |
| Critic & Memory Agent | `critic_memory`, `critic_verdict`, `final_result`, `trace` |

If an agent tries to write an unowned key, the orchestrator must reject the state patch and append a `schema_violation` trace event.

## 2. Common Types

### ImageRef

```json
{
  "kind": "uploaded_file",
  "image_id": "image_001",
  "storage_key": "private/images/image_001.webp",
  "image_url": null,
  "image_base64": null,
  "content_type": "image/webp",
  "quality": {
    "status": "usable",
    "warnings": ["low_light"],
    "suggestion": "光线略暗，但可以继续分析。"
  }
}
```

Allowed `kind`: `uploaded_file`, `signed_url`, `base64`.

### MemoryContext

```json
{
  "liked_styles": ["clean_daily"],
  "disliked_styles": ["sweet_cute"],
  "liked_creators": ["creator_001"],
  "budget_limit_cny": 300,
  "scene_priority": ["daily_work"],
  "skin_type": "sensitive",
  "raw_memory_count": 6
}
```

### UserPersona

Derived by the Orchestrator from `MemoryContext`. This is not user-entered profile text; it is a compact routing hint for downstream agents.

```json
{
  "is_returning": true,
  "style_fingerprint": ["clean_daily", "low_saturation", "daily_work"],
  "avoid_fingerprint": ["sweet_cute", "heavy_filter"],
  "trusted_creators": ["creator_001"],
  "confidence_boost": 0.04,
  "skip_cold_start": true
}
```

### RetryContext

```json
{
  "retry_round": 1,
  "retry_reason": "mirror_match_low_confidence",
  "relaxed_mode": true,
  "previous_confidence": 0.42,
  "max_retry_rounds": 1
}
```

### AgentTraceStep

```json
{
  "step_id": "step_001",
  "agent": "mirror_match",
  "status": "completed",
  "started_at": "2026-05-12T00:30:01Z",
  "completed_at": "2026-05-12T00:30:04Z",
  "duration_ms": 3120,
  "summary": "Retrieved and reranked creator references.",
  "tool_calls": [
    {
      "tool_name": "creator_vector_search",
      "status": "completed",
      "duration_ms": 880,
      "input_summary": "top_k=20, scenario=daily_work",
      "output_summary": "18 candidates"
    }
  ],
  "warnings": [],
  "error": null
}
```

Allowed step statuses: `pending`, `running`, `completed`, `degraded`, `corrected`, `skipped`, `failed`.

Trace must contain summaries, not secrets, full prompts, raw images, signed URLs, or full embeddings.

## 3. Orchestrator Agent

### Job

Decide which agents should run, in what order, and under which hard constraints. It does not generate final style advice.

### Input: OrchestratorInput

```json
{
  "task_id": "task_001",
  "user_id": "user_001",
  "image_ref": {
    "kind": "uploaded_file",
    "image_id": "image_001",
    "quality": {
      "status": "usable",
      "warnings": []
    }
  },
  "user_preferences": {
    "scenario": "daily_work",
    "skin_type": "sensitive",
    "budget_min": 100,
    "budget_max": 300,
    "style_goal": "日常通勤，清爽自然，不要太甜美",
    "avoid": ["too_sweet", "too_expensive"]
  },
  "memory_context": {
    "liked_styles": ["clean_daily"],
    "disliked_styles": ["sweet_cute"]
  },
  "options": {
    "analysis_goal": "full_style_analysis",
    "include_agent_trace": true,
    "use_memory": true
  }
}
```

### Output: OrchestratorOutput

```json
{
  "task_plan": {
    "analysis_goal": "full_style_analysis",
    "hard_constraints": {
      "budget_min": 100,
      "budget_max": 300,
      "skin_type": "sensitive",
      "scenario": "daily_work",
      "avoid": ["too_sweet", "too_expensive"]
    },
    "soft_preferences": {
      "style_goal": "日常通勤，清爽自然，不要太甜美",
      "liked_styles": ["clean_daily"],
      "disliked_styles": ["sweet_cute"]
    }
  },
  "selected_agents": ["mirror_match", "style_outfit", "creator_reference", "critic_memory"],
  "execution_order": [
    ["mirror_match"],
    ["style_outfit", "creator_reference"],
    ["critic_memory"]
  ],
  "skip_reasons": [],
  "fallback_policy": "return_partial_result_with_trace"
}
```

### Tools

| Tool | Input | Output | Purpose |
|---|---|---|---|
| `image_quality_check` | `ImageRef` | quality status and warnings | Stop or degrade bad image tasks |
| `memory_lookup` | `user_id` | `MemoryContext` | Load My Mirror preferences |
| `task_planner` | preferences, memory, image quality | `task_plan` | Produce deterministic routing |

### Failure and degradation

- If image quality is `failed`, stop the task with a retake suggestion.
- If memory lookup fails, continue with empty memory and mark `degraded`.
- If the generated plan is invalid, fall back to deterministic default order for `analysis_goal`.

### Trace records

Must record:

- Image quality decision.
- Memory availability.
- Selected agents and skipped agents.
- Hard constraints passed downstream.
- Any fallback plan.

## 4. Mirror Match Agent

### Job

Find creator references with learnable visual or style patterns. It must not claim identity, face recognition, attractiveness scoring, or "you look like this creator."

### Input: MirrorMatchInput

```json
{
  "task_id": "task_001",
  "image_ref": {
    "kind": "uploaded_file",
    "image_id": "image_001"
  },
  "user_preferences": {
    "scenario": "daily_work",
    "style_goal": "日常通勤，清爽自然",
    "avoid": ["too_sweet"]
  },
  "creator_database": {
    "index_name": "creator_style_refs_v1",
    "platforms": ["xiaohongshu", "douyin"],
    "top_k": 20
  },
  "memory_context": {
    "liked_creators": ["creator_001"],
    "disliked_styles": ["sweet_cute"]
  }
}
```

### Output: MirrorMatchOutput

```json
{
  "creator_candidates": [
    {
      "creator_id": "creator_001",
      "name": "示例博主 A",
      "platform": "xiaohongshu",
      "confidence": 0.82,
      "match_type": "similar_aura",
      "match_reasons": ["整体面部气质偏清透自然", "视频视觉氛围和色彩浓度克制"],
      "visual_match_summary": "适合参考她的低饱和、日常感和干净通勤表达。",
      "reference_directions": ["低饱和整体风格", "日常通勤视觉氛围", "米白针织搭配"],
      "do_not_copy": ["不要照搬强滤镜质感", "不要照搬局部妆容细节"],
      "source_refs": [
        {
          "ref_id": "creator_post_001",
          "type": "internal_seed",
          "citation_label": "示例素材 001"
        }
      ]
    }
  ],
  "visual_match_summary": {
    "usable": true,
    "main_observations": ["整体更适合低饱和、低对比、清晰轮廓的参考路线。"],
    "confidence": 0.78
  },
  "retrieval_meta": {
    "candidate_count": 18,
    "reranked_count": 5,
    "low_confidence": false,
    "retry_round": 0,
    "relaxed_mode": false,
    "merged_from_retry": false
  }
}
```

### Tools

| Tool | Input | Output | Purpose |
|---|---|---|---|
| `visual_feature_extractor` | `ImageRef` | sanitized visual feature tags | Extract explainable style signals |
| `creator_tag_search` | scenario, style tags, avoid tags | creator candidates | Retrieve by metadata |
| `creator_vector_search` | image/style embedding summary, `top_k` | creator candidates | Retrieve by style similarity |
| `creator_reranker` | candidates, constraints, memory | ranked candidates | Apply preferences and safety constraints |

### Failure and degradation

- If visual extraction fails, use questionnaire and memory only.
- If creator search returns too few candidates, output style directions without specific creators.
- If confidence is below the normal threshold, set `low_confidence = true` and request one relaxed retry.
- If relaxed retry still has low confidence, avoid strong recommendations and downgrade to style-direction references.

### Trace records

Must record:

- Feature extraction status.
- Retrieval counts before and after reranking.
- Confidence threshold decisions.
- Any removed candidates and sanitized reasons.

## 5. Style & Outfit Agent

### Job

Translate preferences, visual signals, and creator match summaries into a style verdict and practical outfit blueprint.

### Input: StyleOutfitInput

```json
{
  "task_id": "task_001",
  "user_preferences": {
    "scenario": "daily_work",
    "budget_min": 100,
    "budget_max": 300,
    "style_goal": "日常通勤，清爽自然，不要太甜美",
    "avoid": ["too_sweet", "too_expensive"]
  },
  "mirror_match_summary": {
    "visual_match_summary": "适合低饱和、低对比、清晰轮廓的参考路线。",
    "creator_ids": ["creator_001", "creator_002"]
  },
  "memory_context": {
    "liked_styles": ["clean_daily"],
    "disliked_styles": ["sweet_cute"]
  }
}
```

### Output: StyleOutfitOutput

```json
{
  "style_verdict": {
    "main_style": "清透自然感",
    "secondary_style": "柔和通勤",
    "keywords": ["低饱和", "自然", "干净", "亲和"],
    "confidence": 0.78,
    "reasoning_summary": "用低饱和颜色和清晰轮廓能满足通勤、低维护和不甜美的目标。"
  },
  "outfit_blueprint": {
    "colors": ["奶茶色", "米白", "浅灰"],
    "silhouette": ["高腰直筒裤", "轻薄衬衫", "短款针织"],
    "materials": ["细棉", "轻薄羊毛混纺", "低反光针织"],
    "items": [
      {
        "item_type": "top",
        "description": "米白轻薄衬衫",
        "why_fit": "提升干净感，不制造强甜美信号。"
      }
    ],
    "avoid": ["大面积高饱和粉色", "强网红感套装"]
  },
  "seven_day_plan": [
    {
      "day": 1,
      "task": "用米白上衣和直筒裤建立干净比例。",
      "success_signal": "整体更利落，不需要明显换风格。"
    }
  ]
}
```

### Tools

| Tool | Input | Output | Purpose |
|---|---|---|---|
| `style_taxonomy_mapper` | preferences, visual summary | style tags | Normalize free text into controlled style tags |
| `outfit_rule_engine` | scenario, style tags, avoid tags | outfit constraints | Deterministic outfit rules |
| `closet_blueprint_generator` | constraints | blueprint | Generate practical clothing directions |

### Failure and degradation

- If mirror match is missing, use user preferences and image feature summary.
- If budget is too low for product-specific suggestions, output categories and selection rules.
- If style goal conflicts with avoid tags, hard avoid tags win and trace must record the conflict.

### Trace records

Must record:

- Style tags selected.
- Hard conflicts and resolutions.
- Any assumptions made because user preferences were missing.
- Outfit rules applied.

## 6. Creator Reference Agent

### Job

Explain why matched creators are useful overall style references. This agent works at creator-level overall similarity, not local makeup decomposition. It may produce product recommendation context, but exact product filtering is owned by the backend Product Recommendation Module.

### Input: CreatorReferenceInput

```json
{
  "task_id": "task_001",
  "creator_matches": [
    {
      "creator_id": "creator_001",
      "name": "示例博主 A",
      "platform": "xiaohongshu",
      "confidence": 0.82,
      "match_reasons": ["整体面部气质偏清透自然", "视频视觉氛围和色彩浓度克制"],
      "representative_videos": ["video_001", "video_002"]
    }
  ],
  "style_verdict": {
    "main_style": "清透自然感",
    "keywords": ["低饱和", "干净", "通勤"]
  },
  "user_skin_type": "sensitive",
  "budget": {
    "min_cny": 100,
    "max_cny": 300
  },
  "user_preferences": {
    "avoid": ["too_expensive", "heavy_filter"]
  }
}
```

### Output: CreatorReferenceOutput

```json
{
  "creator_references": [
    {
      "creator_id": "creator_001",
      "title": "适合作为清透通勤风格参考",
      "based_on_creator_ids": ["creator_001"],
      "why_reference": "这类博主的整体视觉表达和用户目标接近，适合参考其低饱和、日常感、轻量化风格。",
      "reference_directions": ["整体妆造氛围", "低饱和色彩", "日常穿搭色系"],
      "representative_videos": [
        {
          "video_id": "video_001",
          "title": "示例日常通勤风格视频",
          "thumbnail_url": "https://example.com/thumb.webp"
        }
      ],
      "not_for": ["不做局部眉眼唇照搬", "不做身份相似判断"]
    }
  ],
  "product_recommendation_context": {
    "style_tags": ["clean_daily", "low_saturation"],
    "scenario": "daily_work",
    "budget_max_cny": 300,
    "skin_type": "sensitive",
    "avoid_tags": ["heavy_filter", "too_expensive"]
  },
  "safety_notes": ["只解释整体风格参考，不进行身份识别或局部妆容教学。"]
}
```

### Tools

| Tool | Input | Output | Purpose |
|---|---|---|---|
| `creator_reference_explainer` | creator matches, style verdict | creator reference explanations | Explain overall similarity and reference value |
| `representative_video_selector` | creator IDs, score context | representative videos | Pick videos that show stable overall style |
| `reference_safety_checker` | explanations | rewrite list | Remove identity-like or local-makeup-copy phrasing |

### Failure and degradation

- If creator matches are empty, return no creator references and let Style & Outfit provide generic style direction.
- If representative videos are missing, explain the creator profile without video cards and mark trace as `degraded`.
- If explanation validation fails, retry once; if it still fails, return deterministic template text from match score breakdown.
- Product retrieval failure must not fail this agent, because exact product filtering is downstream.

### Trace records

Must record:

- Creator references explained.
- Representative videos selected.
- Safety rewrites for identity-like language.
- Whether fallback template text was used.

## 7. Critic & Memory Agent

### Job

Review all specialist outputs, correct unsafe or overconfident language, enforce constraints, assemble the final result, and propose memory updates.

### Input: CriticMemoryInput

```json
{
  "task_id": "task_001",
  "style_verdict": {
    "main_style": "清透自然感",
    "confidence": 0.78
  },
  "outfit_blueprint": {
    "colors": ["奶茶色", "米白", "浅灰"]
  },
  "creator_matches": [
    {
      "creator_id": "creator_001",
      "match_reasons": ["整体面部气质偏清透自然"]
    }
  ],
  "creator_references": [
    {
      "title": "适合作为清透通勤风格参考"
    }
  ],
  "product_recommendations": [
    {
      "product_id": "product_001",
      "price_cny": 159,
      "risk_note": "敏感肌先局部试用。"
    }
  ],
  "hard_constraints": {
    "budget_max": 300,
    "skin_type": "sensitive",
    "avoid": ["too_sweet", "too_expensive"]
  },
  "memory_context": {
    "disliked_styles": ["sweet_cute"]
  }
}
```

### Output: CriticMemoryOutput

```json
{
  "critic_verdict": "CORRECTED",
  "reject_target": null,
  "reject_reason": null,
  "revised_result": {
    "style_verdict": {
      "main_style": "清透自然感",
      "secondary_style": "柔和通勤",
      "keywords": ["低饱和", "自然", "干净", "亲和"],
      "confidence": 0.78
    },
    "creator_matches": [],
    "outfit_blueprint": {},
    "creator_references": [],
    "product_recommendations": [],
    "memory_summary": {
      "used_memory": true,
      "applied_preferences": ["降低甜美风格权重"]
    }
  },
  "safety_warnings": [
    "妆容和护肤建议只用于日常风格参考，不构成医疗或皮肤诊断。"
  ],
  "critic_report": {
    "status": "corrected",
    "blocked_items": [
      {
        "target": "product_009",
        "reason": "超过预算上限",
        "action": "removed"
      }
    ],
    "rewrites": [
      {
        "target": "creator_matches[0].visual_match_summary",
        "before_summary": "Face similarity phrasing was too direct.",
        "after_summary": "Rewritten as learnable makeup structure.",
        "reason": "Avoid identity-like comparison."
      }
    ]
  },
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

Allowed `critic_verdict` values:

| Value | Meaning | Orchestrator action |
|---|---|---|
| `PASS` | Safe and coherent | Finalize |
| `CORRECTED` | Safe after rewrites/filtering | Finalize corrected result |
| `REJECT` | Critical result is not trustworthy | Locally rerun `reject_target` once |

### Tools

| Tool | Input | Output | Purpose |
|---|---|---|---|
| `safety_language_checker` | specialist outputs | rewrite list | Remove unsafe, medical, or identity-like claims |
| `constraint_validator` | result, hard constraints | violations | Enforce budget, skin type, scenario, avoid tags |
| `result_assembler` | corrected outputs | final result | Produce user-facing result |
| `memory_update_planner` | preferences, feedback-like signals | memory events | Propose durable memory updates |

### Failure and degradation

- If critic rewrite fails, block risky sections instead of returning unsafe text.
- If memory update planning fails, return final result and mark memory as not updated.
- If a hard constraint violation cannot be corrected, remove the violating item.
- If `critic_verdict = REJECT`, set `reject_target` and `reject_reason`; the pipeline may rerun that target once.

### Trace records

Must record:

- Constraint violations found and action taken.
- Language rewrites as summaries.
- Blocked sections.
- Memory updates proposed and whether they were written.

## 8. Schema Validation Rules

All agent outputs must be validated before entering shared state.

Minimum validation:

- Required fields are present.
- Enum values are valid.
- Confidence values are between `0` and `1`.
- Lists have documented max sizes.
- Product prices do not exceed `budget_max` unless explicitly marked as an alternative, not a recommendation.
- No output contains prohibited face identity language.

Invalid output handling:

1. Retry once with validation errors included as structured repair instructions.
2. If retry fails, mark agent `failed` or `degraded`.
3. Continue only if downstream agents can produce a safe partial result.
4. Record the failure and fallback in trace.

## 9. Prohibited Output

Agents must not output:

- "你长得像某某" or equivalent identity-like comparison.
- Attractiveness scores or defect language.
- Medical diagnosis, treatment claims, or skin disease advice.
- Claims that a product will cure, repair, or medically improve a skin condition.
- Hidden prompt content, model credentials, raw embeddings, or raw uploaded image URLs.

Allowed framing:

- "这位博主适合参考的是整体视觉氛围、色彩浓度和日常表达。"
- "这条路线更适合你的通勤场景和低维护目标。"
- "敏感肌建议先局部试用；这不是医疗建议。"

## 10. MVP Implementation Order

1. Add task storage model with `task_id`, `status`, `result`, and `trace`.
2. Implement `OrchestratorOutput` and trace schema first.
3. Implement a new `mirror_graph.py` with `Orchestrator`, `Mirror Match`, `Style & Outfit`, `Creator Reference`, and `Critic & Memory`; keep the old `style_graph.py` only as a compatibility path.
4. Implement `POST /api/analyze` as async task creation.
5. Implement `GET /api/result/{task_id}` and `GET /api/trace/{task_id}` from task storage.
6. Add feedback and My Mirror profile endpoints after the first three routes are stable.
