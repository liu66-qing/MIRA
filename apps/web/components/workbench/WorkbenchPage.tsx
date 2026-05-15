"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Image from "next/image";
import { getMirrorResult, getMirrorTrace, startMirrorAnalysis } from "@/lib/api";
import type { AnalyzeResponse, MirrorResult } from "@/lib/types";
import { MirrorDialog, type MirrorFormPayload } from "./MirrorDialog";
import { ResultEnvelope, ResultPaper } from "./EnvelopeSystem";
import { AgentDrawer, DrawerHandle, type AgentNode, type AgentNodeStatus } from "./AgentDrawer";
import { ProgressList, type ProgressStep, type ProgressStepStatus } from "./ProgressList";
import { UploadCard, PreferenceCard } from "./InputCards";
import { WorkbenchTopbar } from "./WorkbenchTopbar";

// ── Constants ──────────────────────────────────────────────────────────────

const POLL_INTERVAL_MS = 2000;

const TERMINAL_STATUSES = new Set<AnalyzeResponse["status"]>(["completed", "partial", "failed", "expired"]);

const INITIAL_PROGRESS_STEPS: ProgressStep[] = [
  { key: "reading",   label: "Reading",   status: "idle", progress: 0 },
  { key: "analyzing", label: "Analyzing", status: "idle", progress: 0 },
  { key: "matching",  label: "Matching",  status: "idle", progress: 0 },
  { key: "styling",   label: "Styling",   status: "idle", progress: 0 },
  { key: "report",    label: "Report",    status: "idle", progress: 0 },
];

const INITIAL_AGENT_NODES: AgentNode[] = [
  { key: "orchestrator", label: "整理需求", status: "idle" },
  { key: "vision",       label: "视觉分析", status: "idle" },
  { key: "style",        label: "风格匹配", status: "idle" },
  { key: "beauty",       label: "美妆建议", status: "idle" },
  { key: "report",       label: "生成档案", status: "idle" },
];

// ── Helpers ────────────────────────────────────────────────────────────────

function deriveProgressFromTrace(
  traceSteps: string[],
  currentStatus: AnalyzeResponse["status"],
): ProgressStep[] {
  const stepKeys = ["reading", "analyzing", "matching", "styling", "report"];
  const stepLabels = ["Reading", "Analyzing", "Matching", "Styling", "Report"];
  const agentToStep: Record<string, number> = {
    orchestrator: 0, vision: 1, style: 2, beauty: 3, report: 4,
  };

  const maxDone = traceSteps.reduce((max, agent) => {
    const idx = agentToStep[agent] ?? -1;
    return Math.max(max, idx);
  }, -1);

  return stepKeys.map((key, i) => {
    let status: ProgressStepStatus = "idle";
    let progress = 0;
    if (i < maxDone) { status = "done"; progress = 1; }
    else if (i === maxDone) {
      status = TERMINAL_STATUSES.has(currentStatus) ? "done" : "running";
      progress = TERMINAL_STATUSES.has(currentStatus) ? 1 : 0.6;
    }
    if (currentStatus === "failed" && i === maxDone) { status = "error"; }
    return { key, label: stepLabels[i], status, progress };
  });
}

function deriveAgentNodes(
  traceSteps: string[],
  currentStatus: AnalyzeResponse["status"],
): AgentNode[] {
  const order = ["orchestrator", "vision", "style", "beauty", "report"];
  const labels: Record<string, string> = {
    orchestrator: "整理需求", vision: "视觉分析", style: "风格匹配", beauty: "美妆建议", report: "生成档案",
  };
  const doneSet = new Set(traceSteps);
  const lastDone = order.reduce((last, key, i) => doneSet.has(key) ? i : last, -1);

  return order.map((key, i) => {
    let status: AgentNodeStatus = "idle";
    if (doneSet.has(key)) status = "done";
    else if (i === lastDone + 1 && !TERMINAL_STATUSES.has(currentStatus)) status = "running";
    if (currentStatus === "failed" && i === lastDone + 1) status = "error";
    return { key, label: labels[key], status };
  });
}

// ── Main component ─────────────────────────────────────────────────────────

export function WorkbenchPage() {
  // Layout state
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [envelopeOpen, setEnvelopeOpen] = useState(false);

  // Task state
  const [taskId, setTaskId] = useState<string | null>(null);
  const [taskStatus, setTaskStatus] = useState<AnalyzeResponse["status"] | null>(null);
  const [result, setResult] = useState<MirrorResult | null>(null);
  const [progressSteps, setProgressSteps] = useState<ProgressStep[]>(INITIAL_PROGRESS_STEPS);
  const [agentNodes, setAgentNodes] = useState<AgentNode[]>(INITIAL_AGENT_NODES);
  const [uploadedFileName, setUploadedFileName] = useState<string | null>(null);

  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // ── Polling ──────────────────────────────────────────────────────────────

  const stopPolling = useCallback(() => {
    if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null; }
  }, []);

  const startPolling = useCallback((id: string) => {
    stopPolling();
    pollRef.current = setInterval(async () => {
      try {
        const trace = await getMirrorTrace(id);
        const completedAgents = trace.steps?.map((s: { agent: string }) => s.agent) ?? [];
        const traceStatus = (trace.status ?? "pending") as AnalyzeResponse["status"];
        setProgressSteps(deriveProgressFromTrace(completedAgents, traceStatus));
        setAgentNodes(deriveAgentNodes(completedAgents, traceStatus));
        setTaskStatus(traceStatus);

        if (TERMINAL_STATUSES.has(traceStatus)) {
          stopPolling();
          if (traceStatus === "completed" || traceStatus === "partial") {
            const res = await getMirrorResult(id);
            setResult(res.result ?? null);
          }
        }
      } catch {
        // silently retry
      }
    }, POLL_INTERVAL_MS);
  }, [stopPolling]);

  useEffect(() => () => stopPolling(), [stopPolling]);

  // ── Submit handler ───────────────────────────────────────────────────────

  async function handleMirrorSubmit(payload: MirrorFormPayload) {
    if (!payload.photo_file) return;
    setUploadedFileName(payload.photo_file.name);
    setProgressSteps(INITIAL_PROGRESS_STEPS.map((s, i) => i === 0 ? { ...s, status: "running", progress: 0.1 } : s));
    setAgentNodes(INITIAL_AGENT_NODES.map((n, i) => i === 0 ? { ...n, status: "running" } : n));

    try {
      const res = await startMirrorAnalysis(
        payload.photo_file,
        {
          age_range: "25-30",
          skin_type: (payload.skin_type as "dry" | "oily" | "combination" | "sensitive" | "normal") || "combination",
          budget_min: 100,
          budget_max: 600,
          scenario: "daily_work",
          style_goal: payload.style_preferences.join("、") || payload.style_note || "自然清透",
          avoid: payload.avoid_list,
          makeup_experience: "beginner",
          hair_preference: "",
          color_preference: payload.style_preferences.join("、"),
        },
      );
      setTaskId(res.task_id);
      setTaskStatus(res.status);
      startPolling(res.task_id);
    } catch (err) {
      setProgressSteps((prev) => prev.map((s, i) => i === 0 ? { ...s, status: "error" } : s));
    }
  }

  const resultReady = taskStatus === "completed" || taskStatus === "partial";

  return (
    <div
      className="relative w-full h-screen overflow-hidden select-none"
      style={{ minWidth: 900 }}
    >
      {/* ── Full-screen background ── */}
      <Image
        src="/assets/mira/background/workbench-bg.png"
        alt=""
        fill
        priority
        className="object-cover object-center"
        draggable={false}
      />

      {/* ── Topbar ── */}
      <WorkbenchTopbar />

      {/* ── Left navigation ── */}
      <div className="absolute top-0 left-0 h-full z-10" style={{ width: 120 }}>
        <Image
          src="/assets/mira/nav/nav-drawer-composite.png"
          alt="导航"
          fill
          className="object-cover object-left select-none"
          draggable={false}
        />
        {/* Transparent hit areas for nav items */}
        <nav className="absolute inset-0 flex flex-col items-center pt-16 gap-8" aria-label="主导航">
          {[
            { label: "首页", href: "/" },
            { label: "工作台", href: "/mirror-studio", active: true },
            { label: "档案室", href: "/my-mirror" },
            { label: "设置", href: "#" },
          ].map(({ label, href, active }) => (
            <a
              key={label}
              href={href}
              className={`w-16 h-12 flex items-end justify-center pb-1 text-[10px] tracking-wide
                focus-visible:outline-2 focus-visible:outline-[var(--color-gold)]
                ${active ? "text-[var(--color-gold)]" : "text-transparent hover:text-[var(--color-gold-dim)]/60"}`}
            >
              {label}
            </a>
          ))}
        </nav>
      </div>

      {/* ── Mirror (NPC dialog) ── */}
      <div
        className="absolute top-0 bottom-0 z-10 flex items-center"
        style={{ left: 120, width: "30%" }}
      >
        <div className="relative w-full h-[88%]">
          {/* Mirror frame image */}
          <Image
            src="/assets/mira/mirror/mirror-full-empty.png"
            alt="魔法镜"
            fill
            className="object-contain select-none"
            draggable={false}
          />
          {/* NPC dialog safe zone — matches mirror arch shape */}
          <div
            className="absolute z-10 overflow-hidden"
            style={{
              top: "11%", bottom: "9%",
              left: "20%", right: "20%",
              borderRadius: "48% 48% 48% 48% / 6% 6% 6% 6%",
            }}
          >
            {/* Fog overlay */}
            <div className="absolute inset-0 bg-[var(--color-mira-green-deep)]/40 animate-mirror-fog" />
            {/* Dialog content */}
            <div className="absolute inset-0 z-10 flex flex-col p-4 pt-6">
              <MirrorDialog onSubmit={handleMirrorSubmit} />
            </div>
          </div>
        </div>
      </div>

      {/* ── Right work area ── */}
      <div
        className="absolute top-0 bottom-0 right-0 z-10 flex flex-col overflow-hidden"
        style={{
          left: "calc(120px + 30%)",
          right: drawerOpen ? 120 : 0,
          transition: "right 320ms cubic-bezier(0.22, 1, 0.36, 1)",
        }}
      >
        {/* Top cards row — fixed height */}
        <div className="flex gap-3 px-4 pt-14 pb-0 shrink-0" style={{ height: 110 }}>
          <div className="flex-1 relative">
            <UploadCard
              fileName={uploadedFileName}
              onFileSelect={(f) => setUploadedFileName(f.name)}
            />
          </div>
          <div className="w-44 relative">
            <PreferenceCard summary={null} onEdit={() => {}} />
          </div>
        </div>

        {/* Progress list — fixed height */}
        <div className="px-4 pt-1 pb-0 shrink-0" style={{ height: 190 }}>
          <ProgressList steps={progressSteps} />
        </div>

        {/* Envelope / Result paper — fills remaining space */}
        <div className="flex-1 min-h-0 px-4 pb-3 flex flex-col">
          {envelopeOpen ? (
            <ResultPaper result={result} onClose={() => setEnvelopeOpen(false)} />
          ) : (
            <ResultEnvelope ready={resultReady} onOpen={() => setEnvelopeOpen(true)} />
          )}
        </div>
      </div>

      {/* ── Agent drawer handle ── */}
      <div
        className="absolute z-20 flex items-center"
        style={{
          right: drawerOpen ? 120 : 0,
          top: "50%",
          transform: "translateY(-50%)",
          transition: "right 320ms cubic-bezier(0.22, 1, 0.36, 1)",
        }}
      >
        <DrawerHandle open={drawerOpen} onClick={() => setDrawerOpen((v) => !v)} />
      </div>

      {/* ── Agent drawer panel ── */}
      <AgentDrawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        nodes={agentNodes}
      />
    </div>
  );
}
