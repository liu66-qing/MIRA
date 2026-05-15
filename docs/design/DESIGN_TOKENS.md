# Design Tokens

## Color

```css
:root {
  --mira-ink: #0b1510;
  --mira-ink-soft: #102019;
  --mira-forest: #152b20;
  --mira-forest-2: #21372a;
  --mira-gold: #c99a45;
  --mira-gold-bright: #f1d58a;
  --mira-parchment: #f3dfbd;
  --mira-parchment-deep: #d3ad72;
  --mira-wax: #8a3a2d;
  --mira-wax-bright: #b85a3e;
  --mira-ivory: #fff4dc;
  --mira-danger: #b84a3b;
  --mira-success: #8fb878;
  --mira-shadow: rgba(0, 0, 0, 0.45);
}
```

## Typography

品牌与大标题：优先使用高对比衬线字体，例如 `Cormorant Garamond`、`Cinzel` 或本地可用 serif fallback。

正文与控件：使用系统中文字体栈 `system-ui, "Microsoft YaHei", "PingFang SC", sans-serif`。不要用 viewport 宽度缩放字体；使用明确的 token。

```css
:root {
  --font-display: "Cormorant Garamond", "Times New Roman", serif;
  --font-body: system-ui, "Microsoft YaHei", "PingFang SC", sans-serif;
  --text-xs: 12px;
  --text-sm: 14px;
  --text-md: 16px;
  --text-lg: 20px;
  --text-xl: 28px;
}
```

## Radius And Border

工作台主体以直角和轻微圆角为主。卡片最大 `8px` 圆角；图像资产自己的雕花圆角不由 CSS 强行覆盖。

```css
:root {
  --radius-xs: 2px;
  --radius-sm: 4px;
  --radius-md: 8px;
  --border-gold: 1px solid rgba(201, 154, 69, 0.55);
  --border-paper: 1px solid rgba(126, 82, 34, 0.32);
}
```

## Shadow And Glow

```css
:root {
  --shadow-panel: 0 20px 56px rgba(0, 0, 0, 0.38);
  --shadow-paper: 0 16px 40px rgba(61, 36, 12, 0.22);
  --glow-gold: 0 0 22px rgba(241, 213, 138, 0.46);
  --glow-seal: 0 0 34px rgba(255, 244, 220, 0.62);
}
```

## Spacing

```css
:root {
  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 24px;
  --space-6: 32px;
}
```

## Z Index

```css
:root {
  --z-background: 0;
  --z-stage: 10;
  --z-mirror-overlay: 20;
  --z-drawer-handle: 40;
  --z-drawer: 50;
  --z-modal: 80;
  --z-toast: 90;
}
```

## Asset Sizing

背景使用 `cover`，以 `center` 对齐。镜子、信封、抽屉这类固定比例资产必须用 `aspect-ratio` 和 `max-width/max-height` 约束。按钮文本、表单文本和进度数字不得参与图像缩放，必须由 HTML 单独渲染。
