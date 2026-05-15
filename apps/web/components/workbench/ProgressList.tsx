"use client";

import Image from "next/image";
export type ProgressStepStatus = "idle" | "running" | "done" | "error";

export interface ProgressStep {
  key: string;
  label: string;
  status: ProgressStepStatus;
  progress: number; // 0-1
}

const STEP_ICON_INDEX: Record<string, number> = {
  reading: 1, analyzing: 2, matching: 3, styling: 4, report: 5,
};

export function ProgressList({ steps }: { steps: ProgressStep[] }) {
  return (
    <div className="relative w-full h-full">
      {/* Border frame stretched to fill */}
      <img
        src="/assets/mira/cards/progress-border.png"
        alt=""
        className="absolute inset-0 w-full h-full object-fill pointer-events-none select-none"
        draggable={false}
      />
      <div className="relative z-10 px-4 py-3 space-y-2 h-full flex flex-col justify-around">
        {steps.map((step) => (
          <ProgressRow key={step.key} step={step} />
        ))}
      </div>
    </div>
  );
}

function ProgressRow({ step }: { step: ProgressStep }) {
  const iconIdx = STEP_ICON_INDEX[step.key] ?? 1;
  const isRunning = step.status === "running";
  const isDone = step.status === "done";

  return (
    <div className="flex items-center gap-2.5">
      {/* Icon */}
      <div className={`relative w-7 h-7 rounded shrink-0 flex items-center justify-center
        border ${isDone || isRunning ? "border-[var(--color-gold)]/50" : "border-[var(--color-gold-dim)]/20"}
        ${isRunning ? "bg-[var(--color-gold)]/10" : "bg-[var(--color-mira-green-deep)]/60"}
      `}>
        <Image
          src={`/assets/mira/progress/icons/icon-${iconIdx}.png`}
          alt={step.label}
          width={18}
          height={18}
          className={`object-contain select-none ${step.status === "idle" ? "opacity-35" : "opacity-85"}`}
          draggable={false}
        />
      </div>

      {/* Label */}
      <span className={`text-xs w-20 shrink-0 font-medium
        ${isDone ? "text-[var(--color-gold)]" : isRunning ? "text-[var(--color-parchment)]" : "text-[var(--color-gold-dim)]/50"}
      `}>
        {step.label}
      </span>

      {/* Progress bar track */}
      <div className="flex-1 h-1.5 rounded-full bg-[var(--color-gold-dim)]/15 overflow-hidden">
        {step.status !== "idle" && (
          <div
            className={`h-full rounded-full transition-all duration-700
              ${isRunning ? "animate-gold-flow" : "bg-[var(--color-gold)]"}
              ${step.status === "error" ? "bg-red-500/60" : ""}
            `}
            style={{ width: `${Math.round(step.progress * 100)}%` }}
          />
        )}
      </div>

      {/* Status indicator */}
      <div className={`w-5 h-5 rounded-full border shrink-0 flex items-center justify-center
        ${isDone ? "border-[var(--color-gold)] bg-[var(--color-gold)]/15" : "border-[var(--color-gold-dim)]/30"}
        ${isRunning ? "border-[var(--color-gold)]/60 animate-node-pulse" : ""}
        ${step.status === "error" ? "border-red-500/60" : ""}
      `}>
        {isDone && <span className="text-[8px] text-[var(--color-gold)]">✓</span>}
        {step.status === "error" && <span className="text-[8px] text-red-400">!</span>}
        {isRunning && <span className="w-1.5 h-1.5 rounded-full bg-[var(--color-gold)] animate-pulse" />}
      </div>
    </div>
  );
}
