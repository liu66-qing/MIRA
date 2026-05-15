import Link from "next/link";
import type { ComponentType, ReactNode } from "react";
import {
  Archive,
  ArrowRight,
  Camera,
  Check,
  Clipboard,
  Eye,
  FileImage,
  Lock,
  Search,
  Sparkles,
  WandSparkles,
} from "lucide-react";

type IconType = ComponentType<{ className?: string; "aria-hidden"?: boolean }>;

const navItems = [
  { href: "/", label: "Home" },
  { href: "/mirror-studio", label: "Mirror Studio" },
  { href: "/ui-lab", label: "UI Lab" },
  { href: "/my-mirror", label: "Archive" },
  { href: "/agent-trace", label: "Trace" },
];

const styleTags = [
  "清透自然",
  "松弛慵懒",
  "高智通勤",
  "复古港风",
  "粉彩柔雾",
  "格雷系",
];

const agentSteps = [
  { label: "Profile", icon: Eye, state: "done" },
  { label: "Style", icon: WandSparkles, state: "done" },
  { label: "Search", icon: Search, state: "active" },
  { label: "Products", icon: Archive, state: "idle" },
  { label: "Report", icon: Clipboard, state: "idle" },
] as const;

const palette = [
  { name: "Night Hall", value: "#0d0a08" },
  { name: "Mirror Gold", value: "#c9a96e" },
  { name: "Ivory Glow", value: "#f5efe6" },
  { name: "Candle", value: "#f0d5a8" },
  { name: "Moss", value: "#4a5d4e" },
  { name: "Seal Red", value: "#8b2f3a" },
];

export function MiraStage({ children, eyebrow, title }: { children: ReactNode; eyebrow: string; title: string }) {
  return (
    <main className="relative min-h-screen overflow-hidden bg-[#0d0a08] text-[#f5efe6]">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_18%_18%,rgba(240,213,168,0.16),transparent_28%),radial-gradient(circle_at_82%_8%,rgba(74,93,78,0.28),transparent_24%),linear-gradient(180deg,#15100d_0%,#0d0a08_48%,#080605_100%)]" />
      <div className="pointer-events-none absolute inset-0 opacity-[0.16] [background-image:linear-gradient(90deg,rgba(245,239,230,0.08)_1px,transparent_1px),linear-gradient(0deg,rgba(245,239,230,0.06)_1px,transparent_1px)] [background-size:64px_64px]" />
      <MiraNav />
      <section className="relative mx-auto w-full max-w-7xl px-6 pb-16 pt-28">
        <div className="mb-8 flex flex-col gap-3 border-b border-[#c9a96e]/20 pb-6 md:flex-row md:items-end md:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.24em] text-[#c9a96e]">{eyebrow}</p>
            <h1 className="mt-3 max-w-3xl font-serif text-4xl font-medium leading-tight text-[#f5efe6] md:text-6xl">
              {title}
            </h1>
          </div>
          <p className="max-w-md text-sm leading-6 text-[#d8c7a5]">
            第一批组件先覆盖导航、镜框入口、表单控件、Agent 进度、结果信封与基础视觉基元。
          </p>
        </div>
        {children}
      </section>
    </main>
  );
}

export function MiraNav() {
  return (
    <nav
      aria-label="MIRA primary navigation"
      className="fixed left-5 right-5 top-4 z-30 flex min-h-14 items-center justify-between gap-4 border border-[#c9a96e]/28 bg-[#0d0a08]/72 px-4 text-sm shadow-[0_18px_50px_rgba(0,0,0,0.35)] backdrop-blur-xl"
    >
      <Link href="/" className="flex items-center gap-3 text-[#f5efe6] no-underline">
        <span className="grid size-8 place-items-center border border-[#c9a96e]/50 bg-[#c9a96e]/10 font-serif text-lg text-[#c9a96e]">
          M
        </span>
        <span className="font-serif text-xl tracking-[0.16em]">MIRA</span>
      </Link>
      <div className="hidden items-center gap-1 md:flex">
        {navItems.map((item) => (
          <Link
            key={item.href}
            href={item.href}
            className="rounded-sm px-3 py-2 text-[#d8c7a5] no-underline transition-colors hover:bg-[#f0d5a8]/10 hover:text-[#f5efe6] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#c9a96e]"
          >
            {item.label}
          </Link>
        ))}
      </div>
      <MiraButton href="/mirror-studio" size="sm" icon={Camera}>
        Enter Studio
      </MiraButton>
    </nav>
  );
}

export function MiraButton({
  children,
  href,
  icon: Icon = ArrowRight,
  variant = "gold",
  size = "md",
}: {
  children: ReactNode;
  href?: string;
  icon?: IconType;
  variant?: "gold" | "ghost";
  size?: "sm" | "md";
}) {
  const className = [
    "inline-flex cursor-pointer items-center justify-center gap-2 rounded-sm border font-semibold no-underline transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#c9a96e]",
    size === "sm" ? "min-h-9 px-3 text-xs" : "min-h-11 px-5 text-sm",
    variant === "gold"
      ? "border-[#c9a96e]/70 bg-[#c9a96e] text-[#17110c] hover:bg-[#f0d5a8]"
      : "border-[#c9a96e]/35 bg-transparent text-[#f5efe6] hover:border-[#c9a96e]/70 hover:bg-[#f0d5a8]/10",
  ].join(" ");

  const content = (
    <>
      <Icon className="size-4" aria-hidden />
      <span>{children}</span>
    </>
  );

  if (href) {
    return (
      <Link href={href} className={className}>
        {content}
      </Link>
    );
  }

  return (
    <button type="button" className={className}>
      {content}
    </button>
  );
}

export function MiraPanel({ children, title, action }: { children: ReactNode; title: string; action?: ReactNode }) {
  return (
    <section className="border border-[#c9a96e]/24 bg-[#120d0a]/78 p-4 shadow-[0_16px_44px_rgba(0,0,0,0.28)] backdrop-blur-md">
      <div className="mb-4 flex min-h-8 items-center justify-between gap-3 border-b border-[#c9a96e]/16 pb-3">
        <h2 className="text-sm font-semibold uppercase tracking-[0.16em] text-[#c9a96e]">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}

export function MirrorFrame() {
  return (
    <Link
      href="/mirror-studio"
      aria-label="进入 Mirror Studio"
      className="group relative mx-auto grid aspect-[0.72] min-h-[360px] w-full max-w-[280px] place-items-center overflow-hidden rounded-t-[140px] border border-[#c9a96e]/70 bg-[#17110c] p-4 no-underline shadow-[0_0_40px_rgba(201,169,110,0.16)]"
    >
      <span className="absolute inset-3 rounded-t-[120px] border border-[#f0d5a8]/20" aria-hidden />
      <span className="absolute inset-8 rounded-t-[100px] border border-[#c9a96e]/24 bg-[radial-gradient(circle_at_50%_38%,rgba(245,239,230,0.18),transparent_22%),linear-gradient(145deg,rgba(245,239,230,0.14),rgba(74,93,78,0.1)_44%,rgba(13,10,8,0.7))] blur-[0.2px]" />
      <span className="absolute left-1/2 top-[44%] size-5 -translate-x-1/2 rounded-full bg-[#f0d5a8] shadow-[0_0_0_12px_rgba(240,213,168,0.08),0_0_34px_rgba(240,213,168,0.72)] transition-transform group-hover:scale-110" />
      <span className="relative mt-28 flex items-center gap-2 border border-[#c9a96e]/35 bg-[#0d0a08]/62 px-3 py-2 text-xs font-semibold uppercase tracking-[0.18em] text-[#f5efe6]">
        Touch Mirror
        <ArrowRight className="size-3.5" aria-hidden />
      </span>
    </Link>
  );
}

export function UploadMirrorTile() {
  return (
    <div className="grid gap-3">
      <div className="grid aspect-[4/3] place-items-center border border-dashed border-[#c9a96e]/40 bg-[#0d0a08]/55">
        <div className="grid size-28 place-items-center rounded-t-[56px] border border-[#c9a96e]/55 bg-[#f0d5a8]/8">
          <FileImage className="size-8 text-[#c9a96e]" aria-hidden />
        </div>
      </div>
      <div className="grid grid-cols-2 gap-2">
        <MiraButton icon={FileImage}>上传照片</MiraButton>
        <MiraButton icon={Camera} variant="ghost">
          打开相机
        </MiraButton>
      </div>
    </div>
  );
}

export function StyleTagGrid() {
  return (
    <div className="flex flex-wrap gap-2">
      {styleTags.map((tag, index) => (
        <button
          key={tag}
          type="button"
          className={[
            "min-h-9 cursor-pointer rounded-sm border px-3 text-sm transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#c9a96e]",
            index < 3
              ? "border-[#c9a96e]/60 bg-[#c9a96e]/14 text-[#f5efe6]"
              : "border-[#c9a96e]/24 bg-[#0d0a08]/40 text-[#d8c7a5] hover:border-[#c9a96e]/55 hover:text-[#f5efe6]",
          ].join(" ")}
        >
          {tag}
        </button>
      ))}
    </div>
  );
}

export function ScenarioSegment() {
  return (
    <div className="grid grid-cols-3 gap-2">
      {["通勤", "面试", "约会", "旅行", "正式", "居家"].map((item, index) => (
        <button
          key={item}
          type="button"
          className={[
            "min-h-10 cursor-pointer rounded-sm border text-sm transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#c9a96e]",
            index === 0
              ? "border-[#c9a96e] bg-[#c9a96e] text-[#17110c]"
              : "border-[#c9a96e]/22 bg-[#0d0a08]/44 text-[#d8c7a5] hover:border-[#c9a96e]/60 hover:text-[#f5efe6]",
          ].join(" ")}
        >
          {item}
        </button>
      ))}
    </div>
  );
}

export function AgentProgress() {
  return (
    <div className="grid gap-4">
      <div className="grid grid-cols-5 gap-2">
        {agentSteps.map((step) => {
          const Icon = step.icon;
          return (
            <div key={step.label} className="grid justify-items-center gap-2 text-center">
              <div
                className={[
                  "grid size-11 place-items-center rounded-full border transition-colors",
                  step.state === "done" && "border-[#5a7a5a] bg-[#5a7a5a]/18 text-[#bfe4bf]",
                  step.state === "active" &&
                    "border-[#c9a96e] bg-[#c9a96e]/16 text-[#f0d5a8] shadow-[0_0_22px_rgba(201,169,110,0.24)]",
                  step.state === "idle" && "border-[#c9a96e]/20 bg-[#0d0a08]/50 text-[#8a8580]",
                ]
                  .filter(Boolean)
                  .join(" ")}
              >
                {step.state === "done" ? <Check className="size-4" aria-hidden /> : <Icon className="size-4" aria-hidden />}
              </div>
              <span className="text-xs text-[#d8c7a5]">{step.label}</span>
            </div>
          );
        })}
      </div>
      <MiraProgress value={68} label="正在密林中寻找与你相似的风格" />
    </div>
  );
}

export function MiraProgress({ value, label }: { value: number; label: string }) {
  return (
    <div className="grid gap-2">
      <div className="flex items-center justify-between gap-3 text-xs text-[#d8c7a5]">
        <span>{label}</span>
        <span className="tabular-nums text-[#f0d5a8]">{value}%</span>
      </div>
      <div className="h-2 overflow-hidden rounded-sm border border-[#c9a96e]/24 bg-[#0d0a08]/70">
        <div
          className="h-full rounded-sm bg-[linear-gradient(90deg,#8b2f3a,#c9a96e,#f0d5a8)]"
          style={{ width: `${value}%` }}
        />
      </div>
    </div>
  );
}

export function ResultEnvelope() {
  return (
    <div className="relative mx-auto grid min-h-56 w-full max-w-md place-items-center border border-[#c9a96e]/34 bg-[#f5efe6] p-6 text-[#17110c] shadow-[0_18px_50px_rgba(0,0,0,0.32)]">
      <div className="absolute inset-x-0 top-0 h-1/2 bg-[linear-gradient(145deg,transparent_49.5%,rgba(201,169,110,0.36)_50%,transparent_50.5%),linear-gradient(215deg,transparent_49.5%,rgba(201,169,110,0.36)_50%,transparent_50.5%)]" />
      <button
        type="button"
        className="relative z-10 grid size-20 cursor-pointer place-items-center rounded-full border border-[#f0d5a8] bg-[#8b2f3a] font-serif text-3xl text-[#f5efe6] shadow-[0_0_26px_rgba(139,47,58,0.36)] transition-colors hover:bg-[#a94550] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#8b2f3a]"
        aria-label="打开风格档案"
      >
        M
      </button>
      <p className="relative z-10 mt-5 text-center text-sm font-semibold">你的风格档案已抵达，轻启蜡封。</p>
    </div>
  );
}

export function ResultCardPreview() {
  return (
    <article className="grid gap-4 border border-[#c9a96e]/24 bg-[#0d0a08]/56 p-4">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-[0.16em] text-[#c9a96e]">Style Profile</p>
          <h3 className="mt-2 font-serif text-2xl text-[#f5efe6]">清透自然 · 高智通勤</h3>
        </div>
        <Lock className="size-5 text-[#c9a96e]" aria-hidden />
      </div>
      <p className="text-sm leading-6 text-[#d8c7a5]">
        低饱和底妆、柔和眉眼结构与轻量唇色更贴近你的目标场景，适合先做减法，再用一点金棕色建立气色。
      </p>
      <div className="grid grid-cols-3 gap-2">
        {["相似博主 5 位", "产品 4 件", "避雷 3 条"].map((item) => (
          <div key={item} className="border border-[#c9a96e]/16 bg-[#120d0a] p-3 text-center text-xs text-[#d8c7a5]">
            {item}
          </div>
        ))}
      </div>
    </article>
  );
}

export function PaletteSwatches() {
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
      {palette.map((color) => (
        <div key={color.value} className="border border-[#c9a96e]/18 bg-[#0d0a08]/46 p-3">
          <div className="mb-3 h-14 border border-white/10" style={{ background: color.value }} />
          <p className="text-sm font-semibold text-[#f5efe6]">{color.name}</p>
          <p className="mt-1 text-xs text-[#8a8580]">{color.value}</p>
        </div>
      ))}
    </div>
  );
}

export function PrivacyNotice() {
  return (
    <div className="flex gap-3 border border-[#c9a96e]/20 bg-[#4a5d4e]/20 p-4 text-sm leading-6 text-[#d8c7a5]">
      <Lock className="mt-1 size-4 shrink-0 text-[#c9a96e]" aria-hidden />
      <p>
        默认不做人脸身份识别。MVP 阶段上传图片仅用于生成风格档案，并在 72 小时删除；组件保留清晰的隐私提示位。
      </p>
    </div>
  );
}
