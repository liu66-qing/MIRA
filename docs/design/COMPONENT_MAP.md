# Component Map

## Page Shell

`WorkbenchPage`：页面根组件，负责布局、任务状态、抽屉开关和结果状态路由。使用 `/assets/mira/background/workbench-bg.png` 作为全屏背景。

`WorkbenchTopbar`：顶部登录/注册与罗盘入口。登录图标目前待导出；罗盘可暂用 `/assets/mira/topbar/compass-icon.png`。

`LeftNav`：左导航。短期可渲染 `/assets/mira/nav/nav-drawer-composite.png`，并在按钮热区上叠透明 link/button。长期应拆为 `nav-button-active.png`、`nav-button-normal.png` 与四个导航图标。

## Mirror

`MirrorDialog`：独立组件，叠放在背景上，不属于背景图。使用 `/assets/mira/mirror/mirror-full-empty.png`。内部包含 `MirrorPrompt`, `MirrorOptionGroup`, `MirrorCustomInput`, `MirrorActions`。

`MirrorPrompt`：NPC 对话文本区域，承载如“告诉我今天想解决的风格问题”。文本不应超出镜面安全区。

`MirrorOptionGroup`：选项按钮组，用于场景、预算、风格目标、妆容经验等。

`MirrorCustomInput`：自定义填写框，支持多行输入。

`MirrorActions`：提交/取消按钮。提交后进入 running 状态；取消中断本轮任务。

## Workbench Cards

`UploadCard`：使用 `/assets/mira/cards/upload-card.png` 作为边框/底纹，HTML 覆盖上传控件、文件名、格式说明和错误状态。

`PreferenceCard`：使用 `/assets/mira/cards/preference-card.png` 作为边框/底纹，HTML 覆盖偏好记录入口、已保存偏好摘要和编辑按钮。

`ProgressList`：五行流程状态：Reading、Analyzing、Matching、Styling、Report。当前 `/assets/mira/cards/progress-row.png` 和 `/assets/mira/progress/progress-icons-composite.png` 是复合参考，真实进度条建议用 CSS 绘制，方便绑定任务百分比。

## Envelope And Paper

`ResultEnvelope`：闭合信封组件，使用 `/assets/mira/envelope/envelope-closed.png`。

`WaxSealButton`：火漆印章按钮，使用 `/assets/mira/envelope/wax-seal.png`。只有 `resultReady === true` 时可点击。

`ResultPaper`：打开信纸页面，使用 `/assets/mira/envelope/paper-open-blank.png`。内部渲染 `StyleSummary`, `CreatorMatchCard`, `ProductRecommendationCard`, `ReportActions`。

`CreatorMatchCard`：博主卡片，使用 `/assets/mira/paper/creator-card-frame.png`。

`ReportActions`：复制和存档按钮。对应图像按钮仍待导出，短期用 HTML 按钮加金边样式。

## Agent Drawer

`AgentDrawer`：右侧抽屉容器，使用 `/assets/mira/drawer/agent-drawer-panel.png`。

`DrawerHandle`：抽屉把手，使用 `/assets/mira/drawer/drawer-handle.png`。收起时固定在右侧中部，展开时随抽屉左缘移动。

`AgentWorkflowRail`：智能体纵向节点流。节点包括 `agent-orchestrator`, `agent-vision`, `agent-style`, `agent-beauty`, `agent-report`。当前独立节点图标待导出，短期可用 lucide 图标或 CSS 圆形图标保持功能。

`AgentTraceItem`：展示每个智能体的当前状态、工具调用摘要、耗时、错误和产物链接。
