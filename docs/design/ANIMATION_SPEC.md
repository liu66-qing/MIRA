# Animation Spec

## Principles

动画用于解释状态，不用于炫技。基础反馈控制在 `150ms-300ms`，大型状态转换控制在 `450ms-800ms`。所有动画必须支持 `prefers-reduced-motion: reduce`，降级为无位移的淡入淡出或即时切换。

## Timing Tokens

`--motion-fast: 150ms` 用于按钮 hover、焦点、图标颜色。

`--motion-base: 240ms` 用于卡片状态、进度行点亮、抽屉把手反馈。

`--motion-slow: 520ms` 用于抽屉滑出、信封到信纸转换、镜面内容切换。

`--ease-out: cubic-bezier(0.16, 1, 0.3, 1)` 用于进入。

`--ease-in-out: cubic-bezier(0.65, 0, 0.35, 1)` 用于往返与状态切换。

## Mirror

`mirror-fog-idle`：镜面雾气用低透明度径向渐变缓慢漂移，周期 `8s-12s`，不影响文字可读性。

`mirror-prompt-in`：NPC 文本淡入并上移 `6px`，`240ms`。

`mirror-submit`：提交按钮金边加亮 `150ms`，镜面内容淡出 `240ms`，运行提示淡入 `240ms`。

## Progress

`progress-fill`：当前步骤金色填充从左到右，持续时间由真实进度决定；未知进度时使用循环高光扫过轨道，周期 `1.8s`。

`step-complete`：完成时状态圆环从 idle 到 done，缩放只允许 `0.98 -> 1`，避免布局跳动。

`step-error`：失败时红色描边闪烁一次 `240ms`，随后保持静态错误状态。

## Envelope

`seal-ready-pulse`：ready 状态下火漆印章外圈白金光晕脉冲，周期 `1.6s`，透明度 `0.22 -> 0.55 -> 0.22`。

`seal-flash`：点击印章后白光从印章中心向外扩散，`360ms`，覆盖信封局部，不全屏刺眼。

`envelope-open`：闭合信封淡出并轻微下移 `10px`，信纸淡入并上移 `14px`，总时长 `620ms`。

## Drawer

`drawer-slide-in`：右抽屉从 `translateX(100%)` 到 `0`，`520ms var(--ease-out)`。

`drawer-slide-out`：右抽屉从 `0` 到 `translateX(100%)`，`360ms var(--ease-in-out)`。

`agent-current-glow`：当前智能体节点金色外发光周期 `1.4s`。完成或失败后停止循环，保持静态图标。

## Reduced Motion

减少动态时，所有 transform 位移归零，循环动画关闭。保留颜色、边框和文本变化，以保证状态仍然清楚。
