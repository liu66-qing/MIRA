# MIRA Agent Architecture

版本：v0.3  
日期：2026-05-14  
目标：定义 MIRA 新版多 Agent 架构，明确每个 Agent 的职责、输入、输出、工具、状态边界、互相制约方式和 Trace 记录规则。

## 1. 架构目标

MIRA 的 Agent 系统不是固定流水线，而是一个动态编排系统。用户可能只想找相似博主，也可能想要完整的风格、美妆、穿搭和产品方案；系统必须根据用户目标、照片质量、偏好、风险信号和历史记忆决定调用哪些 Agent。

核心原则：

- Orchestrator Agent 负责路由和编排，不直接生成最终审美结论。
- 专业 Agent 只处理自己的领域，输出结构化结果。
- Critic & Memory Agent 负责最终安全审核、表达修正、约束冲突检查和偏好记忆。
- 所有 Agent 调用、工具调用、中间结果和修正动作都必须写入 Agent Trace。
- 用户侧体验保持克制和非技术化，Trace 页面面向评委和开发者展示技术过程。

## 2. 总体流程

```mermaid
flowchart TD
  Input["用户照片 + 问答 + 历史偏好"] --> Orchestrator["Orchestrator Agent"]
  Orchestrator --> Persona["构建 UserPersona / 判断冷启动"]
  Persona --> Plan["生成动态执行计划"]
  Plan --> Match["Mirror Match Agent"]
  Match --> ConfidenceGate{"匹配置信度足够?"}
  ConfidenceGate -- "否，宽松检索" --> MatchRetry["Mirror Match Retry"]
  MatchRetry --> MergeMatch["合并/降级匹配结果"]
  ConfidenceGate -- "是" --> MergeMatch
  Plan --> Outfit["Style & Outfit Agent"]
  Plan --> Beauty["Creator Beauty Agent"]
  MergeMatch --> Critic["Critic & Memory Agent"]
  Outfit --> Critic
  Beauty --> Critic
  Critic --> CriticGate{"Critic verdict"}
  CriticGate -- "REJECT style_outfit" --> OutfitRetry["Style & Outfit Retry"]
  OutfitRetry --> Beauty
  CriticGate -- "PASS / CORRECTED" --> Fusion["融合与修正"]
  Fusion --> Result["用户可见结果"]
  Fusion --> Trace["Agent Trace"]
  Fusion --> Memory["用户偏好记忆"]
  Memory --> Orchestrator
```

### 2.1 v0.3 差异化 Agent 特性

v0.3 的核心不是简单串联 Agent，而是让 Agent 之间形成真实的反馈回路：

| 特性 | 触发条件 | 处理方式 | 用户价值 | Trace 证据 |
|---|---|---|---|---|
| Confidence-Gated Retry Loop | Mirror Match 最高置信度低于阈值或候选不足 | 自动进入 `relaxed_mode` 第二轮宽松检索，降低过滤强度后合并结果 | 低质量输入不会直接给出空洞结果 | `step_002b`、`retry_context`、`low_confidence` |
| Adversarial Critic with REJECT | Critic 判断风格/产品/博主组合不可信或违反约束 | 返回 `critic_verdict = REJECT`，触发局部重跑 `style_outfit -> creator_reference -> critic_memory` | Critic 从“润色器”升级为质量门控 | `critic_verdict`、`reject_target`、`reject_reason` |
| Persona-Aware Routing | 用户已有足够历史偏好、收藏博主或场景记忆 | Orchestrator 构建 `UserPersona`，下游 Agent 使用 persona 调整召回、风格和产品解释 | 老用户跳过冷启动，结果更像“认识你” | `persona_builder` tool call、`persona` |

## 3. Agent 列表

| Agent | 核心职责 | 关键输出 | 是否用户直接可见 |
|---|---|---|---|
| Orchestrator Agent | 任务编排，决定调用哪些 Agent 和工具 | 执行计划、路由结果、融合策略 | Trace 可见，用户侧只看到进度 |
| Mirror Match Agent | 相似面容 / 相似气质博主检索 | creator_matches、可学习点、不要照搬点 | 结果页可见 |
| Style & Outfit Agent | 判断适合风格并生成穿搭塑造方案 | style_verdict、outfit_blueprint、7 天计划 | 结果页可见 |
| Creator Beauty Agent | 基于相似博主生成妆容学习卡和产品建议 | beauty_playbooks、product_suggestions | 结果页可见 |
| Critic & Memory Agent | 安全审核、表达修正、偏好记忆 | critic_report、final_result、memory_updates | 结果页部分可见，Trace 完整可见 |

## 4. 共享状态模型

Agent 之间不互相传递自由文本，而是通过共享状态读写结构化字段。每个 Agent 只能写自己的 owned keys。

```ts
type MiraAgentState = {
  task_id: string;
  user_id?: string;
  photo_id?: string;
  input_context: InputContext;
  user_memory: UserStyleMemory;
  persona?: UserPersona;
  retry_context?: RetryContext;
  critic_verdict?: "PASS" | "CORRECTED" | "REJECT";
  orchestrator_plan?: OrchestratorPlan;
  mirror_match?: MirrorMatchOutput;
  style_outfit?: StyleOutfitOutput;
  creator_beauty?: CreatorBeautyOutput;
  critic_memory?: CriticMemoryOutput;
  final_result?: AnalysisResult;
  trace: AgentTraceStep[];
};
```

Owned keys：

| Agent | 可写字段 |
|---|---|
| Orchestrator Agent | `orchestrator_plan`、`persona`、`trace` |
| Mirror Match Agent | `mirror_match`、`retry_context`、`trace` |
| Style & Outfit Agent | `style_outfit`、`trace` |
| Creator Beauty Agent | `creator_beauty`、`trace` |
| Critic & Memory Agent | `critic_memory`、`critic_verdict`、`final_result`、`trace`、`memory_updates` |

如果 Agent 尝试写入非 owned key，后端必须拒绝该状态更新并记录 `schema_violation`。

## 5. Orchestrator Agent

### 5.1 职责

- 判断用户当前任务类型。
- 判断照片是否足够继续分析。
- 决定调用哪些 Agent。
- 决定 Agent 是顺序执行、并行执行还是跳过。
- 在某些信息缺失时发起补问。
- 管理失败降级和结果融合顺序。

### 5.2 输入

```json
{
  "task_id": "task_001",
  "user_id": "user_001",
  "photo_quality": {
    "status": "usable",
    "warnings": []
  },
  "questionnaire": {
    "scenario": "daily_work",
    "budget_range": [100, 300],
    "skin_type": "sensitive",
    "style_goal": "更日常通勤，不要太甜美",
    "avoid": ["too_sweet", "too_expensive"]
  },
  "user_memory": {
    "liked_styles": ["retro_hongkong"],
    "disliked_styles": ["sweet_cute"]
  }
}
```

### 5.3 输出

```json
{
  "task_type": "full_style_analysis",
  "required_agents": [
    "Mirror Match Agent",
    "Style & Outfit Agent",
    "Creator Beauty Agent",
    "Critic & Memory Agent"
  ],
  "parallel_groups": [
    ["Mirror Match Agent"],
    ["Style & Outfit Agent", "Creator Beauty Agent"],
    ["Critic & Memory Agent"]
  ],
  "hard_constraints": {
    "budget_max": 300,
    "skin_type": "sensitive",
    "scenario": "daily_work"
  },
  "skip_reasons": [],
  "fallback_policy": "return_partial_result_with_trace"
}
```

### 5.4 动态路由规则

| 条件 | 路由 |
|---|---|
| 照片不可分析 | 停止生成，返回补拍建议 |
| 用户只选择“找博主参考” | Mirror Match -> Critic & Memory |
| 用户选择“完整方案” | Mirror Match -> Style & Outfit + Creator Beauty -> Critic & Memory |
| 用户肤质敏感或痘痘泛红 | Creator Beauty 必须启用低风险产品规则 |
| 用户历史明确不喜欢某风格 | Orchestrator 将该风格作为 rerank 降权参数 |
| 用户历史记忆充足 | 构建 `UserPersona`，下游 Agent 注入 `style_fingerprint`、`avoid_fingerprint` 和 trusted creators |
| 博主候选置信度低 | 先触发 Mirror Match 宽松重试；仍不足时结果降级为“风格参考方向” |
| Critic 返回 `REJECT` | 局部重跑被拒绝目标，默认最多重跑一次，防止无限循环 |

## 6. Mirror Match Agent

### 6.1 职责

Mirror Match Agent 负责相似面容 / 相似气质博主检索，但不能进行身份识别，也不能说“你长得像某某”。它输出的是可学习参考，而不是外貌判定。

### 6.2 工具

| 工具 | 输入 | 输出 | 用途 |
|---|---|---|---|
| `face_embedding_tool` | photo_id | face_embedding | 提取视觉相似向量，不用于身份识别 |
| `facial_feature_tool` | photo_id | feature_summary | 提取眉眼重心、面部留白、轮廓柔和度等可解释特征 |
| `creator_database_search` | tags、scenario、style_goal | creator_candidates | 基于标签和场景召回 |
| `creator_vector_search` | embedding、top_k | creator_candidates | 基于向量召回相似气质参考 |
| `creator_reranker` | candidates、constraints、memory | ranked_matches | 结合预算、场景、偏好、可学习性重排 |

### 6.3 输出 Schema

```json
{
  "matches": [
    {
      "creator_id": "creator_001",
      "name": "示例博主 A",
      "platform": "xiaohongshu",
      "match_type": "similar_aura",
      "confidence": 0.82,
      "similar_points": [
        "眉眼重心偏清晰，适合学习她的眼妆结构",
        "面部留白处理克制，适合日常通勤场景"
      ],
      "learnable_parts": [
        "学习她把腮红压低、减少甜美感的处理方式",
        "参考她用低饱和唇色维持干净气质的方式"
      ],
      "do_not_copy": [
        "不建议直接照搬高对比眼线",
        "不建议照搬过强滤镜下的底妆亮度"
      ]
    }
  ],
  "retrieval_notes": {
    "candidate_count": 18,
    "reranked_count": 5,
    "low_confidence": false,
    "retry_round": 0,
    "relaxed_mode": false,
    "merged_from_retry": false
  }
}
```

### 6.4 Confidence-Gated Retry

Mirror Match 必须输出低置信信号，而不是静默返回弱结果。

触发条件：

- 最高候选置信度低于默认阈值。
- rerank 后有效候选少于 2 个。
- 用户 avoid 或历史 disliked 风格过滤导致候选过少。

宽松重试规则：

- `relaxed_mode = true`。
- 降低低置信判断阈值。
- avoid tag 惩罚从强过滤改为弱降权。
- 保留第一轮高质量候选，第二轮只补足召回，不覆盖第一轮解释。

重试只能触发一次。若第二轮仍低置信，最终结果应明确标注“更偏风格方向参考，不建议解读为强相似博主”。

### 6.5 表达规则

允许：

- “这位博主适合参考的是眉眼结构和色彩浓度。”
- “她的通勤妆面处理方式对你更省力。”

禁止：

- “你长得像她。”
- “你的脸型缺点是。”
- “你应该修正某个部位。”

## 7. Style & Outfit Agent

### 7.1 职责

- 判断用户适合什么风格。
- 将风格判断转化为可执行穿搭方案。
- 把 Mirror Match 的可学习点转化为服装颜色、版型、材质和场景建议。
- 处理预算、场景、改变程度和历史偏好之间的冲突。

### 7.2 输入

```json
{
  "feature_summary": {
    "contrast": "low",
    "softness": "soft",
    "structure": "balanced"
  },
  "creator_matches": ["creator_001", "creator_002"],
  "scenario": "daily_work",
  "style_goal": "清透自然，但不要太甜",
  "avoid": ["too_sweet", "too_influencer"],
  "memory": {
    "liked_styles": ["retro_hongkong"]
  }
}
```

### 7.3 输出 Schema

```json
{
  "style_verdict": {
    "main_style": "清透自然感",
    "secondary_style": "柔和通勤",
    "keywords": ["低饱和", "自然", "干净", "亲和"],
    "confidence": 0.78,
    "notes": "更适合用低饱和颜色和清晰轮廓建立稳定气质。"
  },
  "outfit_blueprint": {
    "colors": ["奶茶色", "米白", "浅灰"],
    "silhouette": ["高腰直筒裤", "轻薄衬衫", "短款针织"],
    "materials": ["细棉", "轻薄羊毛混纺", "低反光针织"],
    "avoid": ["大面积高饱和粉色", "过度蓬松裙摆", "强网红感套装"]
  },
  "seven_day_plan": [
    {
      "day": 1,
      "task": "用米白上衣和直筒裤建立干净比例",
      "success_signal": "整体看起来更利落，不需要明显换风格"
    }
  ]
}
```

## 8. Creator Beauty Agent

### 8.1 职责

Creator Beauty Agent 不是普通 Beauty Agent。它从 Mirror Match 的博主候选出发，判断用户最适合学习博主的哪一部分，再反推出妆容学习卡和美妆产品建议。

### 8.2 工具

| 工具 | 输入 | 输出 |
|---|---|---|
| `creator_makeup_parser` | creator_id、reference_posts | makeup_patterns |
| `beauty_product_search` | category、budget、skin_type | product_candidates |
| `product_safety_filter` | candidates、skin_type、risk_flags | filtered_products |
| `makeup_step_generator` | skill_level、makeup_patterns | learning_steps |

### 8.3 输出 Schema

```json
{
  "beauty_playbooks": [
    {
      "title": "低饱和通勤清透妆",
      "based_on_creator_ids": ["creator_001"],
      "why_this_route": "适合学习博主的低对比眼妆和克制腮红，不照搬她的高亮底妆。",
      "beginner_steps": [
        "先用轻薄底妆统一肤色，不追求强遮瑕",
        "眼影只用一个低饱和棕灰色打底",
        "腮红位置略低，减少甜美感"
      ],
      "advanced_steps": [
        "用细眼线加强眼尾结构",
        "唇色选择低饱和豆沙，保持通勤稳定感"
      ],
      "product_suggestions": [
        {
          "product_id": "product_001",
          "category": "base_makeup",
          "price_cny": 159,
          "why_fit": "预算内，适合轻薄底妆方向",
          "risk_note": "敏感肌先局部试用"
        }
      ]
    }
  ]
}
```

### 8.4 产品推荐硬约束

- 超过预算上限的产品不得进入主推荐。
- 与肤质风险冲突的产品必须移除或标记为谨慎。
- 护肤建议只做日常护理，不做疾病诊断和治疗承诺。
- 如果产品库候选不足，优先推荐产品类型和选择标准，不硬凑商品。

## 9. Critic & Memory Agent

### 9.1 职责

- 审核所有 Agent 输出是否安全。
- 修正冒犯、绝对化、焦虑制造和医疗化表达。
- 检查预算、肤质、场景、历史偏好是否被违反。
- 生成最终用户可见结果。
- 将用户反馈转化为长期记忆。

### 9.2 输入

```json
{
  "mirror_match": {},
  "style_outfit": {},
  "creator_beauty": {},
  "hard_constraints": {
    "budget_max": 300,
    "skin_type": "sensitive"
  },
  "memory": {
    "disliked_styles": ["sweet_cute"]
  }
}
```

### 9.3 输出 Schema

```json
{
  "critic_verdict": "PASS",
  "reject_target": null,
  "reject_reason": null,
  "critic_report": {
    "status": "corrected",
    "blocked_items": [
      {
        "target": "product_009",
        "reason": "超出预算上限",
        "action": "removed"
      }
    ],
    "rewrites": [
      {
        "before": "你长得像这位博主",
        "after": "这位博主的妆容结构有部分可参考",
        "reason": "避免绝对化相似面容表达"
      }
    ]
  },
  "memory_updates": [
    {
      "event_type": "disliked_style",
      "target": "sweet_cute",
      "weight_delta": -0.35,
      "source": "explicit_feedback"
    }
  ],
  "final_result_ready": true
}
```

### 9.4 Adversarial Critic

Critic 可以返回三种判决：

| verdict | 含义 | 后续动作 |
|---|---|---|
| `PASS` | 结果可信，只需正常融合 | 进入最终结果 |
| `CORRECTED` | 有表达、预算、肤质等局部修正 | 使用修正结果进入最终结果 |
| `REJECT` | 当前关键模块不可信 | 按 `reject_target` 局部重跑一次 |

典型 `REJECT` 条件：

- style confidence 低于 0.6 且 creator matches 少于 2 个。
- 所有产品均超出预算或与肤质冲突。
- 风格结论与用户显式 avoid 或历史 disliked 风格冲突。

防循环规则：Critic 触发重跑后，第二次审校不得再次发起同一目标的 `REJECT`，只能返回 `CORRECTED` 或降级 partial result。

## 10. Trace 记录规则

每个 Agent 至少写入一条 Trace step。工具调用必须写入摘要，不写敏感原始数据。

```json
{
  "step_id": "step_002",
  "task_id": "task_001",
  "agent": "Mirror Match Agent",
  "status": "completed",
  "summary": "检索到 6 个相似风格博主，保留 3 个高可学习性候选",
  "tools": [
    {
      "name": "face_embedding_tool",
      "status": "completed",
      "duration_ms": 420
    },
    {
      "name": "creator_vector_search",
      "status": "completed",
      "duration_ms": 880
    }
  ],
  "duration_ms": 3200
}
```

状态枚举：

- `pending`
- `running`
- `completed`
- `corrected`
- `skipped`
- `failed`

## 11. 失败与降级

| 失败点 | 处理方式 |
|---|---|
| 照片不可分析 | 停止强结论，返回补拍建议 |
| 某个 Agent schema 校验失败 | 重试一次，仍失败则降级为部分结果 |
| 博主候选不足 | 输出风格方向，不硬凑相似博主 |
| Mirror Match 低置信 | 自动宽松检索一次，仍不足则降级说明 |
| 产品候选全部被过滤 | 输出产品选择原则，不推荐具体商品 |
| Critic REJECT | 局部重跑一次，Trace 标记 reject reason |
| Critic 拦截高风险表达 | 修改表达并在 Trace 中记录修正 |
| Memory 写入失败 | 不阻塞结果展示，但 Trace 标记 memory_failed |

## 12. 和当前 MVP 的迁移关系

当前代码中的 `ProfileAgent`、`StyleAgent`、`RetrievalAgent`、`ProductAgent`、`QAWriterAgent` 是第一版固定流水线。新版架构建议迁移为：

| 当前 MVP | 新版目标 |
|---|---|
| ProfileAgent | Orchestrator 的输入整理 + Style & Outfit 的部分能力 |
| RetrievalAgent | Mirror Match Agent 的 creator 检索能力 |
| ProductAgent | Creator Beauty Agent 的产品检索与过滤能力 |
| QAWriterAgent | Critic & Memory Agent 的表达修正与融合能力 |
| trace list | AgentTrace 独立结构，支持 Trace 页面 |

MVP 不需要一次性重写全部 Agent。推荐先新增 `OrchestratorAgent` 和 `AgentTrace` 数据结构，再逐步替换固定边为条件路由。
