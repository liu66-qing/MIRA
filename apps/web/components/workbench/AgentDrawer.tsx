"use client";

import Image from "next/image";
import { X } from "lucide-react";

// ── Types ──────────────────────────────────────────────────────────────────

export type AgentNodeStatus = "idle" | "running" | "done" | "error";

export interface AgentNode {
  key: string;
  label: string;
  status: AgentNodeStatus;
  detail?: string;
  elapsed_ms?: number;
}

// ── Node icon mapping (uses progress icons 1-8 by index) ──────────────────

const NODE_ICON_INDEX: Record<string, number> = {
  orchestrator: 1,
  vision: 2,
  style: 3,
  beauty: 4,
  report: 5,
};

const STATUS_COLOR: Record<AgentNodeStatus, string> = {
  idle:    "border-[var(--color-gold-dim)]/30 bg-[var(--color-mira-green-deep)]",
  running: "border-[var(--color-gold)] bg-[var(--color-gold)]/10 animate-node-pulse",
  done:    "border-[var(--color-gold)] bg-[var(--color-gold)]/15",
  error:   "border-red-500/60 bg-red-900/20",
};

const STATUS_LABEL: Record<AgentNodeStatus, string> = {
  idle: "等待", running: "进行中", done: "完成", error: "失败",
};

// ── AgentNodeItem ──────────────────────────────────────────────────────────

function AgentNodeItem({
  node,
  isLast,
}: {
  node: AgentNode;
  isLast: boolean;
}) {
  const iconIdx = NODE_ICON_INDEX[node.key] ?? 1;

  return (
    <div className="flex flex-col items-center">
      {/* Node circle */}
      <div
        className={`relative w-12 h-12 rounded-full border-2 flex items-center justify-center
          transition-all duration-500 ${STATUS_COLOR[node.status]}`}
      >
        <Image
          src={`/assets/mira/progress/icons/icon-${iconIdx}.png`}
          alt={node.label}
          width={28}
          height={28}
          className={`object-contain select-none
            ${node.status === "idle" ? "opacity-40" : "opacity-90"}
            ${node.status === "running" ? "animate-mirror-fog" : ""}
          `}
          draggable={false}
        />
        {/* Done checkmark */}
        {node.status === "done" && (
          <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-[var(--color-gold)] flex items-center justify-center text-[8px] text-[var(--color-mira-green-deep)] font-bold">
            ✓
          </span>
        )}
        {/* Error indicator */}
        {node.status === "error" && (
          <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-red-500 flex items-center justify-center text-[8px] text-white font-bold">
            !
          </span>
        )}
      </div>

      {/* Label + detail */}
      <div className="mt-1.5 text-center max-w-[72px]">
        <div className={`text-[10px] font-medium leading-tight
          ${node.status === "idle" ? "text-[var(--color-gold-dim)]/50" : "text-[var(--color-gold-dim)]"}
          ${node.status === "running" ? "text-[var(--color-gold)]" : ""}
          ${node.status === "done" ? "text-[var(--color-gold)]" : ""}
        `}>
          {node.label}
        </div>
        <div className={`text-[9px] mt-0.5
          ${node.status === "running" ? "text-[var(--color-gold)]/70" : "text-[var(--color-gold-dim)]/40"}
        `}>
          {node.status === "running" && node.detail
            ? node.detail
            : STATUS_LABEL[node.status]}
        </div>
        {node.elapsed_ms !== undefined && node.status === "done" && (
          <div className="text-[9px] text-[var(--color-gold-dim)]/40">
            {(node.elapsed_ms / 1000).toFixed(1)}s
          </div>
        )}
      </div>

      {/* Connector line */}
      {!isLast && (
        <div className={`w-px mt-2 mb-1 transition-all duration-700
          ${node.status === "done" ? "h-6 bg-[var(--color-gold)]/60" : "h-6 bg-[var(--color-gold-dim)]/20"}
        `} />
      )}
    </div>
  );
}

// ── DrawerHandle ───────────────────────────────────────────────────────────

export function DrawerHandle({
  open,
  onClick,
}: {
  open: boolean;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={open ? "收起工作流" : "展开工作流"}
      className="relative w-8 h-24 focus-visible:outline-2 focus-visible:outline-[var(--color-gold)]
        hover:scale-105 transition-transform duration-200"
    >
      <Image
        src="/assets/mira/drawer/drawer-handle.png"
        alt=""
        fill
        className="object-contain select-none"
        draggable={false}
      />
      {/* Arrow indicator */}
      <span className={`absolute inset-0 flex items-center justify-center text-[var(--color-gold)] text-xs
        transition-transform duration-300 ${open ? "rotate-180" : ""}`}
      >
        ›
      </span>
    </button>
  );
}

// ── AgentDrawer ────────────────────────────────────────────────────────────

export function AgentDrawer({
  open,
  onClose,
  nodes,
}: {
  open: boolean;
  onClose: () => void;
  nodes: AgentNode[];
}) {
  return (
    <>
      {/* Panel */}
      <div
        className="absolute top-0 right-0 h-full w-[120px] z-30"
        style={{
          transform: open ? "translateX(0)" : "translateX(100%)",
          transition: open
            ? "transform 320ms cubic-bezier(0.22, 1, 0.36, 1)"
            : "transform 260ms ease-in",
          willChange: "transform",
        }}
      >
        {/* Drawer background image */}
        <div className="relative w-full h-full">
          <Image
            src="/assets/mira/drawer/agent-drawer-panel.png"
            alt="智能体工作流"
            fill
            className="object-fill select-none"
            draggable={false}
          />

          {/* Close button */}
          <button
            type="button"
            onClick={onClose}
            aria-label="关闭工作流"
            className="absolute top-3 right-3 z-10 w-6 h-6 flex items-center justify-center
              rounded-full border border-[var(--color-gold-dim)]/40 text-[var(--color-gold-dim)]
              hover:border-[var(--color-gold)] hover:text-[var(--color-gold)] transition-colors
              focus-visible:outline-2 focus-visible:outline-[var(--color-gold)]"
          >
            <X size={12} />
          </button>

          {/* Workflow nodes */}
          <div className="absolute inset-0 z-10 flex flex-col items-center justify-center pt-10 pb-4 gap-0">
            {nodes.map((node, i) => (
              <AgentNodeItem key={node.key} node={node} isLast={i === nodes.length - 1} />
            ))}
          </div>
        </div>
      </div>
    </>
  );
}
