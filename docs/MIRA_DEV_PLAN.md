# MIRA 组件树与实施计划

版本：v0.4  
日期：2026-05-12  
前置文档：`docs/MIRA_UI_PANORAMA.md`

---

## 第一部分：开屏动画的 AI 工具方案

### 你问的两个问题

> **Q1：需要先让 image-2 画出静态 png 吗？**
> **Q2：如果需要，要画哪些内容？如果不需要，用什么工具？**

### 回答

**推荐方案：先用图像 AI 生成 5 张概念帧（静态 PNG），再用 AI 动画工具转成 Lottie 动画。**

理由：纯文本→动画（OmniLottie text mode）的质量不稳定，尤其在密林、城堡等需要特定风格一致性的场景。有参考图的情况下，AI 动画工具生成的画面风格更统一、构图更可控。

### 推荐的工具链

```
图像生成（概念帧）             动画生成                 web 集成
──────────────────────────────────────────────────────────────
Midjourney / DALL-E 3       OmniLottie（复旦开源）     Lottie-Web
Stable Diffusion            LottieFiles Prompt        react-lottie
通义万相/即梦(Jimeng)         to Vector 2.0             + 粒子效果
                            Runway Gen-4（视频）       补帧
```

### 需要生成的 5 张概念 PNG

你不需要一张张画出精细插画——AI 图像工具根据 prompt 即可生成。建议按场景顺序生成：

| # | 场景 | 画面描述 | Prompt 关键词 |
|---|------|---------|-------------|
| 1 | **密林深处** | 幽暗密林，晨雾缭绕，苔藓绿与深褐色调，斑驳光线从树缝透入 | `dark mysterious forest, morning mist, moss green, deep brown, ray of light, cinematic, atmospheric` |
| 2 | **城堡远景** | 月光下宫殿城堡浮现，深蓝夜空，暖黄窗光，有护城河/石桥 | `moonlit palace castle, Gothic architecture, warm yellow windows, dark blue night sky, drawbridge, misty, cinematic wide shot` |
| 3 | **城堡大门** | 两扇巨大的拱形门正在打开，门内透出幽暗暖光 | `massive arched castle gate opening, warm glow from inside, ornate stone carvings, dark ambiance, cinematic` |
| 4 | **镜中大厅** | 幽暗圆形大厅，中央一面巨大的宫廷风落地镜，金色雕花椭圆镜框，镜面模糊 | `circular hall, giant ornate floor mirror, golden carved oval frame, foggy mirror surface, candlelight, dark royal interior, baroque` |
| 5 | **镜面特写** | 镜子局部特写，金色雕花镜框细节，镜面朦胧有光晕 | `close-up ornate mirror frame, golden baroque carvings, foggy mirror surface, soft warm glow, detailed, cinematic` |

> **关于"image-2"**：如果你指的是某个具体的图像生成工具，上述 prompt 直接输入即可。如果没有特定工具，推荐使用 **Midjourney**（效果最好）或 **Stable Diffusion WebUI**（开源免费）。如果你能告诉我"image-2"具体是哪个工具，我可以把 prompt 调成适配该工具的格式。

### OmniLottie 使用流程

```text
Step 1  ─ 用图像 AI 生成 5 张概念 PNG
Step 2  ─ 将每张图 + 动作描述输入 OmniLottie：
            "Scene 1: camera slowly moving forward through the forest, mist particles floating"
            "Scene 2: leaves parting to both sides, castle appearing in distance"
            ...
Step 3  ─ OmniLottie 输出每段场景的 Lottie JSON
Step 4  ─ 用 Lottie-Web 在页面中串联播放（5 段连播）
Step 5  ─ 在转场处叠加 Canvas 粒子系统增强氛围
```

OmniLottie 在线体验：https://huggingface.co/spaces/OmniLottie/OmniLottie  
本地部署：需 8GB+ VRAM，支持 50 系显卡，有一键整合包。

**备选方案（不需要 GPU）**：LottieFiles Prompt to Vector 2.0  
网页端直接使用，输入 prompt + 参考图 → 输出 Lottie JSON。  
链接：https://www.lottiefiles.com/ai

---

## 第二部分：完整组件树

### 2.1 组件层级总览

```
apps/web/
├── app/
│   ├── layout.tsx                    ← 根布局（字体、全局样式）
│   ├── page.tsx                      ← 首页入口（含 Splash + Home）
│   ├── studio/
│   │   └── page.tsx                  ← Mirror Studio 入口
│   ├── archive/
│   │   ├── page.tsx                  ← 档案馆列表
│   │   └── [id]/
│   │       └── page.tsx              ← 档案详情
│   ├── trace/
│   │   └── [taskId]/
│   │       └── page.tsx              ← Agent Trace
│   └── privacy/
│       └── page.tsx                  ← 隐私说明
│
├── components/
│   ├── shared/                       ← 全局复用组件
│   │   ├── NavBar.tsx                ← 导航栏（全站共用）
│   │   ├── MirrorFrame.tsx           ← 金色椭圆镜框（多处复用）
│   │   ├── ProgressBar.tsx           ← 金色渐变进度条
│   │   ├── WaxSeal.tsx               ← 蜡封印章组件
│   │   ├── GoldenButton.tsx          ← 金色按钮
│   │   ├── ParticleCanvas.tsx        ← Canvas 粒子系统
│   │   ├── Modal.tsx                 ← 通用弹窗
│   │   └── ConfirmDialog.tsx         ← 确认对话框
│   │
│   ├── splash/                       ← 开屏动画（单独目录）
│   │   ├── SplashContainer.tsx       ← 动画容器，管理 5 场景切换
│   │   ├── SceneForest.tsx           ← 密林场景
│   │   ├── SceneLeaves.tsx           ← 树叶退去
│   │   ├── SceneCastle.tsx           ← 城堡浮现
│   │   ├── SceneGate.tsx             ← 大门打开
│   │   ├── SceneMirrorHall.tsx       ← 镜中大厅
│   │   └── SplashToHomeTransition.tsx ← 镜右滑+字左入 过渡
│   │
│   ├── home/                         ← 首页组件
│   │   ├── HeroSection.tsx           ← 首屏主视觉区
│   │   ├── BrandTitle.tsx            ← "MIRA" + "see yourself"
│   │   ├── StartGlow.tsx             ← 镜面发光跳动点击入口
│   │   ├── BrandCopy.tsx             ← 品牌文案段落
│   │   ├── ScrollSection.tsx         ← 下半屏容器
│   │   ├── ProductIntro.tsx          ← 产品介绍卡片组
│   │   ├── SamplePreview.tsx         ← 样例风格档案
│   │   └── FooterSection.tsx         ← 底部入口 + 版权
│   │
│   ├── studio/                       ← Studio 组件
│   │   ├── StudioLayout.tsx          ← 整体布局（上/中/底分区）
│   │   ├── UploadSection.tsx         ← ① 上传照片区
│   │   ├── MirrorPreview.tsx         ← 上传后的镜框预览
│   │   ├── UploadProgress.tsx        ← 上传+检索双进度条
│   │   ├── OccasionSection.tsx       ← ② 适用场合区
│   │   ├── OccasionTag.tsx           ← 单个场合标签
│   │   ├── PreferenceSection.tsx     ← ③ 风格偏好区
│   │   ├── StyleTag.tsx              ← 风格标签（可选/自定义）
│   │   ├── BudgetSlider.tsx          ← 预算滑条
│   │   ├── BottomProgressBar.tsx     ← 底部全宽进度条
│   │   ├── ResultEnvelope.tsx        ← 结果信封容器
│   │   ├── WaxSealGlow.tsx           ← 蜡封发光动画
│   │   ├── LetterContent.tsx         ← 信件展开内容
│   │   ├── CreatorCards.tsx          ← 相似博主封面墙
│   │   ├── CreatorCard.tsx           ← 单个博主卡片（封面+链接+复制+理由）
│   │   ├── StyleAnalysis.tsx         ← 风格分析面板
│   │   ├── ProductRecommendations.tsx ← 产品推荐面板
│   │   ├── AvoidList.tsx             ← 避雷清单面板
│   │   └── SaveButton.tsx            ← 保存档案按钮
│   │
│   ├── archive/                      ← 档案馆组件
│   │   ├── ArchiveHeader.tsx         ← 页头
│   │   ├── ArchiveGrid.tsx           ← 档案卡片网格
│   │   ├── ProfileCard.tsx           ← 单个档案卡片（镜框风格）
│   │   └── ArchiveEmptyState.tsx     ← 空状态
│   │
│   ├── trace/                        ← Trace 组件
│   │   ├── TraceLayout.tsx           ← 左右分栏布局
│   │   ├── TaskSummary.tsx           ← 任务摘要
│   │   ├── AgentTimeline.tsx         ← Agent 时间线（左侧）
│   │   ├── AgentStepCard.tsx         ← 单 Agent 步骤节点
│   │   ├── AgentDetail.tsx           ← Agent 详情（右侧）
│   │   ├── ToolCallList.tsx          ← 工具调用列表
│   │   ├── CriticCorrections.tsx     ← Critic 修正展示
│   │   └── MemoryUpdates.tsx         ← 记忆更新展示
│   │
│   └── privacy/                      ← 隐私组件
│       └── PrivacyContent.tsx        ← 隐私说明内容
│
├── lib/
│   ├── api.ts                        ← API 调用
│   ├── types.ts                      ← 类型定义
│   ├── validators.ts                 ← 校验函数
│   ├── lottieScenes.ts               ← Lottie 动画配置
│   └── storage.ts                    ← localStorage 封装
│
└── public/
    ├── lottie/                       ← Lottie JSON 文件
    │   ├── scene-forest.json
    │   ├── scene-leaves.json
    │   ├── scene-castle.json
    │   ├── scene-gate.json
    │   └── scene-mirror-hall.json
    └── images/                       ← 静态图片资源
        └── concept-frames/           ← 概念帧 PNG
```

### 2.2 组件依赖关系（关键路径）

```
首页加载
  └── SplashContainer
        ├── SceneForest (Lottie)
        ├── SceneLeaves (Lottie)
        ├── SceneCastle (Lottie)
        ├── SceneGate (Lottie)
        ├── SceneMirrorHall (Lottie)
        └── SplashToHomeTransition (CSS anim)
              └── HomePage
                    ├── HeroSection
                    │     ├── BrandTitle
                    │     ├── MirrorFrame + StartGlow
                    │     └── BrandCopy
                    └── ScrollSection
                          ├── ProductIntro
                          ├── SamplePreview
                          └── FooterSection

Studio 页面
  └── StudioLayout
        ├── NavBar
        ├── UploadSection           ①
        │     ├── MirrorPreview
        │     └── UploadProgress
        ├── OccasionSection         ②
        ├── PreferenceSection       ③
        │     ├── StyleTag (×N)
        │     ├── BudgetSlider
        │     └── ...
        ├── BottomProgressBar       底部固定
        └── ResultEnvelope          中区
              ├── WaxSealGlow
              └── LetterContent
                    ├── CreatorCards → CreatorCard (×N)
                    ├── StyleAnalysis
                    ├── ProductRecommendations
                    └── AvoidList
```

---

## 第三部分：实施计划与模型分工

### 3.1 模型能力定位

| 模型 | 擅长方向 | 本项目中适合的任务 |
|------|---------|------------------|
| **DeepSeek v4** | 复杂推理、结构化输出、代码精度高、大上下文 | • 后端 API 实现<br>• Agent 编排逻辑（LangGraph）<br>• 数据层（repository + schema）<br>• 需要精确逻辑判断的组件 |
| **Codex 5.5** | 全栈开发、前端组件、UI 实现 | • 前端 React 组件<br>• Lottie 集成与动画控制<br>• 样式与视觉实现<br>• 交互逻辑 |
| **Claude（当前）** | 架构设计、文档、协调 | • 架构规划<br>• 代码审查与衔接<br>• 文档维护<br>• 复杂问题诊断 |

### 3.2 Phase 0：环境与设计资源准备

**预估：2-3 天（可并行）**

| 任务 | 执行者 | 产出 |
|------|--------|------|
| **A. 生成概念帧** | 你用 Midjourney / Image-2 / SD | 5 张 PNG（密林/城堡远景/城堡大门/镜中大厅/镜面特写） |
| **B. 生成 Lottie 动画** | 你用 OmniLottie / LottieFiles AI | 5 个 Lottie JSON 文件 |
| **C. 前端脚手架** | Codex 5.5 | Next.js 路由搭建，全局样式（宫廷暗色调配色），字体配置 |
| **D. 后端脚手架** | DeepSeek v4 | FastAPI 项目结构，新 API 端点骨架（analyze/result/trace/feedback/profile） |

### 3.3 Phase 1：首页（优先级 P0-1）

**预估：3-4 天**

| 任务 | 执行者 | 说明 |
|------|--------|------|
| 1.1 SplashContainer | Codex 5.5 | Lottie 5 场景串联播放 + 加载状态 + 跳过按钮 |
| 1.2 各 Scene 组件 | Codex 5.5 | Lottie JSON 的 React 封装，每段 ≈2-3s |
| 1.3 Splash→Home 过渡 | Codex 5.5 | 镜右滑+字左入 CSS animation |
| 1.4 NavBar（全局） | Codex 5.5 | 复用组件，宫廷风格导航 |
| 1.5 HeroSection | Codex 5.5 | BrandTitle + MirrorFrame + StartGlow |
| 1.6 StartGlow | Codex 5.5 | CSS 脉动发光动画 + 涟漪过渡 |
| 1.7 品牌文案 / 下半屏 | Codex 5.5 | ScrollSection + ProductIntro + Privacy |
| 1.8 页面集成测试 | Claude | 路由连通、Splash→Home 动画链、导航 |

### 3.4 Phase 2：Mirror Studio（优先级 P0-2）

**预估：5-7 天**

| 任务 | 执行者 | 说明 |
|------|--------|------|
| 2.1 StudioLayout + NavBar | Codex 5.5 | 上下三区布局（填写区/结果区/底栏） |
| 2.2 UploadSection | Codex 5.5 | 上传+摄像头入口，MirrorPreview |
| 2.3 UploadProgress | Codex 5.5 | 上传+检索双进度条（金色渐变） |
| 2.4 OccasionSection | Codex 5.5 | 标签组 + 自定义输入 |
| 2.5 PreferenceSection | Codex 5.5 | 所有偏好标签 + BudgetSlider + 多选组 |
| 2.6 BottomProgressBar | Codex 5.5 | 全宽固定进度条 + 宫廷风文案 |
| 2.7 ResultEnvelope + WaxSealGlow | Codex 5.5 | 信封从封闭到蜡封发光的动画 |
| 2.8 LetterContent | Codex 5.5 | 信件展开动画 + 全部内容面板 |
| 2.9 CreatorCards | Codex 5.5 | 封面墙 + 抖音链接 + 复制 + 理由 |
| 2.10 状态管理 | DeepSeek v4 | Studio 页面状态定义：上传→填写→分析→结果 |
| 2.11 后端分析 API | DeepSeek v4 | POST /api/analyze + GET /api/result/{task_id} |
| 2.12 前端 API 对接 | Codex 5.5 | api.ts 封装 + 轮询逻辑 + 错误状态 |
| 2.13 集成联调 | Claude | 全流程 e2e：上传→填写→分析→结果→保存 |

### 3.5 Phase 3：档案馆 & 隐私页（优先级 P1）

**预估：2-3 天（可与 Phase 2 并行）**

| 任务 | 执行者 | 说明 |
|------|--------|------|
| 3.1 ArchiveGrid + ProfileCard | Codex 5.5 | 镜框卡片、空状态、删除确认 |
| 3.2 ArchiveDetailPage | Codex 5.5 | 复用 LetterContent，独立路由 |
| 3.3 档案存储逻辑 | DeepSeek v4 | localStorage 封装 + 72h 过期判断 |
| 3.4 PrivacyPage | Codex 5.5 | 隐私说明静态页 |
| 3.5 登录/注册占位组件 | Codex 5.5 | 导航栏置灰组件 |

### 3.6 Phase 4：Trace 页面（优先级 P1）

**预估：2-3 天（可与 Phase 3 并行）**

| 任务 | 执行者 | 说明 |
|------|--------|------|
| 4.1 TraceLayout + TaskSummary | Codex 5.5 | 左右分栏 + 摘要卡片 |
| 4.2 AgentTimeline | DeepSeek v4 | 时间线数据结构 + 状态管理（需理解 Agent 流程） |
| 4.3 AgentStepCard | Codex 5.5 | 单个节点渲染（金色圆点+连线） |
| 4.4 AgentDetail | Codex 5.5 | 工具调用列表 + Critic 修正 + Memory 更新 |
| 4.5 后端 Trace API | DeepSeek v4 | GET /api/trace/{task_id} |
| 4.6 前端数据对接 | Claude | 数据流：API → Timeline → Detail |

### 3.7 各模型工作总量估算

| 模型 | 主要任务 | 估算工时 |
|------|---------|---------|
| **Codex 5.5** | 全部前端组件（约 45 个组件）+ 样式 + 动画 + API 对接 | 10-12 天 |
| **DeepSeek v4** | 后端 API（4 个 endpoint）+ Agent Trace 数据结构 + 状态逻辑 + 存储层 | 4-5 天 |
| **Claude** | 架构规划 + 代码审查 + 集成联调 + 文档 | 贯穿全程 |
| **你（图像/动画工具）** | 5 张概念 PNG + 5 段 Lottie JSON | 1-2 天 |
| **你（部署/测试）** | 本地运行 + build 检查 + e2e 验证 | 1 天 |

---

## 第四部分：开发顺序图

```mermaid
gantt
    title MIRA 开发甘特图
    dateFormat  YYYY-MM-DD
    axisFormat  %m-%d
    
    section Phase 0 - 准备
    概念帧 PNG           :a0, 2026-05-13, 1d
    Lottie JSON 生成     :a1, 2026-05-13, 1d
    前后端脚手架         :a2, 2026-05-13, 1d

    section Phase 1 - 首页
    Splash + 过渡动画     :b1, 2026-05-14, 2d
    首页 Hero + 下半屏   :b2, 2026-05-15, 2d
    页面集成测试          :b3, 2026-05-16, 1d

    section Phase 2 - Studio
    布局 + 上传区         :c1, 2026-05-16, 2d
    场合 + 偏好区         :c2, 2026-05-17, 2d
    信封 + 结果内容       :c3, 2026-05-18, 2d
    后端 Analyze API     :c4, 2026-05-17, 2d
    前端对接 + 联调       :c5, 2026-05-19, 1d

    section Phase 3 - 档案+隐私
    档案馆列表+详情       :d1, 2026-05-20, 2d
    隐私页 + 登录占位     :d2, 2026-05-20, 1d

    section Phase 4 - Trace
    Trace 前后端          :e1, 2026-05-21, 2d

    section Phase 5 - 打磨
    E2E 测试 + Bug 修复   :f1, 2026-05-22, 1d
    README + 文档         :f2, 2026-05-22, 1d
```

---

## 第五部分：你需要的具体行动

### 你需要做的

1. **生成 5 张概念 PNG**（用你手头的 image-2 或 Midjourney）
2. **生成 5 段 Lottie JSON**（用 OmniLottie 在线版或 LottieFiles AI）
3. **把 PNG 和 JSON 文件放到项目目录**，后续开发直接引用

如果你不确定 OmniLottie 怎么用，或者 image-2 具体是哪个工具，告诉我名称，我可以把 prompt 调成适配格式。

### 我（Claude）来做的

- 制定好这份计划后，协调 Codex 5.5 和 DeepSeek v4 的分工
- 从 **首页 Splash 容器 + HeroSection** 开始落地
- 代码审查、集成联调、文档维护

### 运行时调用方式参考

```powershell
# 前端组件用 Codex 5.5
claude --model deepseek-v4    ← DeepSeek v4（后端/逻辑）
claude --model codex-5.5      ← Codex 5.5（前端/组件）
# 或者你配置好的对应调用方式
```
