"use client";

import { DragEvent, FormEvent, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  BadgeCheck,
  CheckCircle2,
  ChevronDown,
  ClipboardList,
  FileImage,
  Heart,
  Loader2,
  Package,
  Palette,
  RefreshCcw,
  Save,
  Search,
  Send,
  ShieldAlert,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Trash2,
  Upload,
  User,
  XCircle,
} from "lucide-react";
import {
  getMirrorResult,
  getMirrorTrace,
  startMirrorAnalysis,
  submitMirrorFeedback,
} from "@/lib/api";
import type {
  AnalyzeResponse,
  MirrorCreatorMatch,
  MirrorResult,
  MirrorResultResponse,
  MirrorTraceResponse,
  ProductRecommendation,
  Questionnaire,
} from "@/lib/types";

const MAX_IMAGE_BYTES = 8 * 1024 * 1024;
const ACCEPTED_IMAGE_TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);
const TERMINAL_STATUSES = new Set<AnalyzeResponse["status"]>([
  "completed",
  "partial",
  "failed",
  "expired",
]);

const defaultQuestionnaire: Questionnaire = {
  age_range: "25-30",
  skin_type: "combination",
  budget_min: 50,
  budget_max: 300,
  scenario: "daily_work",
  style_goal: "希望日常通勤看起来更清爽、可信、低维护",
  avoid: ["太甜美", "太网红"],
  makeup_experience: "beginner",
  hair_preference: "低维护，容易打理",
  color_preference: "低饱和、清透自然",
};

const scenarioLabel: Record<Questionnaire["scenario"], string> = {
  daily_work: "日常通勤",
  interview: "面试/见客户",
  date: "约会拍照",
  travel: "旅行出游",
  formal: "正式场合",
  school: "校园",
  other: "其他",
};

const skinLabel: Record<Questionnaire["skin_type"], string> = {
  dry: "干皮",
  oily: "油皮",
  combination: "混合皮",
  sensitive: "敏感皮",
  normal: "中性皮",
};

const ageRanges: Questionnaire["age_range"][] = ["18-24", "25-30", "31-40", "40+", "unknown"];
const makeupExperienceLabel: Record<Questionnaire["makeup_experience"], string> = {
  beginner: "几乎不会/刚入门",
  intermediate: "会基础步骤",
  advanced: "能完成完整妆容",
};

const planningSteps = [
  {
    key: "orchestrator",
    label: "整理需求",
    agentAliases: ["orchestrator"],
    icon: ClipboardList,
  },
  {
    key: "mirror",
    label: "匹配参考",
    agentAliases: ["mirror", "match", "retrieval", "creator"],
    icon: Search,
  },
  {
    key: "style",
    label: "建立坐标",
    agentAliases: ["style", "outfit"],
    icon: Palette,
  },
  {
    key: "product",
    label: "筛选产品",
    agentAliases: ["product", "beauty"],
    icon: Package,
  },
  {
    key: "critic",
    label: "校对档案",
    agentAliases: ["critic", "memory", "qa", "writer"],
    icon: BadgeCheck,
  },
] as const;

type RunPhase = "idle" | "submitting" | "polling" | "completed" | "partial" | "failed" | "expired";
type FeedbackKey = string;

type FeedbackState = {
  pending: boolean;
  sent: boolean;
  error?: string;
};

function sleep(ms: number) {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

function clampScore(score: number) {
  return Math.round(score * 100);
}

function splitAvoidText(value: string) {
  return value
    .split(/[,，、\n]/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function getStatusTone(status: AnalyzeResponse["status"] | RunPhase | string | undefined) {
  if (status === "completed") return "text-success";
  if (status === "partial") return "text-warning";
  if (status === "failed" || status === "expired") return "text-danger";
  if (status === "running" || status === "polling" || status === "submitting" || status === "queued") {
    return "text-primary";
  }
  return "text-muted";
}

function normalizeAgentName(agent: string) {
  return agent.replace(/[_-]/g, " ").toLowerCase();
}

function stepState(
  step: (typeof planningSteps)[number],
  trace: MirrorTraceResponse | null,
  result: MirrorResultResponse | null,
  phase: RunPhase,
): "idle" | "running" | "completed" | "failed" | "degraded" {
  const matchingSteps =
    trace?.steps.filter((traceStep) => {
      const agent = normalizeAgentName(traceStep.agent);
      return step.agentAliases.some((alias) => agent.includes(alias));
    }) ?? [];

  if (matchingSteps.some((traceStep) => traceStep.status === "failed")) return "failed";
  if (matchingSteps.some((traceStep) => traceStep.status === "degraded" || traceStep.status === "corrected")) {
    return "degraded";
  }
  if (matchingSteps.some((traceStep) => traceStep.status === "completed")) return "completed";

  const currentAgent = normalizeAgentName(result?.current_agent ?? "");
  if (step.agentAliases.some((alias) => currentAgent.includes(alias))) return "running";
  if (phase === "submitting" && step.key === "orchestrator") return "running";
  if (phase === "polling" && !trace?.steps.length && step.key === "orchestrator") return "running";
  if ((phase === "completed" || phase === "partial") && step.key === "critic") return "completed";
  if (phase === "failed" || phase === "expired") return "failed";
  return "idle";
}

function progressPercent(result: MirrorResultResponse | null, phase: RunPhase) {
  if (phase === "completed" || phase === "partial") return 100;
  if (phase === "failed" || phase === "expired") return 100;
  const progress = result?.progress;
  if (!progress || !progress.total) return phase === "submitting" ? 8 : 0;
  return Math.min(95, Math.round((progress.completed / progress.total) * 100));
}

function phaseFromStatus(status: AnalyzeResponse["status"]): RunPhase {
  if (status === "completed") return "completed";
  if (status === "partial") return "partial";
  if (status === "failed") return "failed";
  if (status === "expired") return "expired";
  return "polling";
}

export function MiraWorkbench() {
  const [questionnaire, setQuestionnaire] = useState<Questionnaire>(defaultQuestionnaire);
  const [avoidText, setAvoidText] = useState(defaultQuestionnaire.avoid.join("、"));
  const [image, setImage] = useState<File | null>(null);
  const [imagePreview, setImagePreview] = useState<string | null>(null);
  const [phase, setPhase] = useState<RunPhase>("idle");
  const [analyzeResponse, setAnalyzeResponse] = useState<AnalyzeResponse | null>(null);
  const [resultResponse, setResultResponse] = useState<MirrorResultResponse | null>(null);
  const [traceResponse, setTraceResponse] = useState<MirrorTraceResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [traceOpen, setTraceOpen] = useState(false);
  const [feedback, setFeedback] = useState<Record<FeedbackKey, FeedbackState>>({});
  const runIdRef = useRef(0);

  useEffect(() => {
    return () => {
      if (imagePreview) URL.revokeObjectURL(imagePreview);
      runIdRef.current += 1;
    };
  }, [imagePreview]);

  const validationError = useMemo(() => {
    if (!image) return "请先上传 JPEG、PNG 或 WEBP 图片。";
    if (!ACCEPTED_IMAGE_TYPES.has(image.type)) return "图片格式不支持，请上传 JPEG、PNG 或 WEBP。";
    if (image.size > MAX_IMAGE_BYTES) return "图片超过 8MB，请压缩或重新上传。";
    if (questionnaire.budget_min > questionnaire.budget_max) return "预算下限不能高于预算上限。";
    if (!questionnaire.style_goal.trim()) return "请填写你想解决的风格目标。";
    return null;
  }, [image, questionnaire.budget_max, questionnaire.budget_min, questionnaire.style_goal]);

  const isRunning = phase === "submitting" || phase === "polling";
  const canRun = !validationError && !isRunning;
  const taskId = resultResponse?.task_id ?? analyzeResponse?.task_id ?? null;
  const finalResult = resultResponse?.result ?? null;
  const currentProgress = progressPercent(resultResponse, phase);

  function updateQuestionnaire<K extends keyof Questionnaire>(key: K, value: Questionnaire[K]) {
    setQuestionnaire((current) => ({ ...current, [key]: value }));
  }

  function resetRunState() {
    setPhase("idle");
    setAnalyzeResponse(null);
    setResultResponse(null);
    setTraceResponse(null);
    setFeedback({});
    setError(null);
    setTraceOpen(false);
  }

  function handleImage(file: File | null) {
    if (imagePreview) URL.revokeObjectURL(imagePreview);
    setImagePreview(null);
    setImage(null);
    setError(null);

    if (!file) return;
    if (!ACCEPTED_IMAGE_TYPES.has(file.type)) {
      setError("图片格式不支持，请上传 JPEG、PNG 或 WEBP。");
      return;
    }
    if (file.size > MAX_IMAGE_BYTES) {
      setError("图片超过 8MB，请压缩到 8MB 以内后重新上传。");
      return;
    }

    setImage(file);
    setImagePreview(URL.createObjectURL(file));
  }

  async function refreshTrace(task: string, activeRunId: number) {
    try {
      const trace = await getMirrorTrace(task);
      if (runIdRef.current === activeRunId) {
        setTraceResponse(trace);
      }
    } catch (err) {
      if (runIdRef.current === activeRunId) {
        setError(err instanceof Error ? err.message : "Trace 获取失败");
      }
    }
  }

  async function pollResult(task: string, firstDelay: number, activeRunId: number) {
    let delay = Math.max(firstDelay || 1200, 400);
    while (runIdRef.current === activeRunId) {
      await sleep(delay);
      if (runIdRef.current !== activeRunId) return;

      const [nextResult] = await Promise.all([
        getMirrorResult(task),
        refreshTrace(task, activeRunId),
      ]);

      if (runIdRef.current !== activeRunId) return;
      setResultResponse(nextResult);
      delay = Math.max(nextResult.next_poll_after_ms || 1200, 400);

      if (TERMINAL_STATUSES.has(nextResult.status)) {
        setPhase(phaseFromStatus(nextResult.status));
        await refreshTrace(task, activeRunId);
        return;
      }

      setPhase("polling");
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (validationError) {
      setError(validationError);
      return;
    }
    if (!image) return;

    const activeRunId = runIdRef.current + 1;
    runIdRef.current = activeRunId;
    setPhase("submitting");
    setError(null);
    setAnalyzeResponse(null);
    setResultResponse(null);
    setTraceResponse(null);
    setFeedback({});
    setTraceOpen(false);

    const payload: Questionnaire = {
      ...questionnaire,
      style_goal: questionnaire.style_goal.trim(),
      hair_preference: questionnaire.hair_preference.trim(),
      color_preference: questionnaire.color_preference.trim(),
      avoid: splitAvoidText(avoidText),
    };

    try {
      const created = await startMirrorAnalysis(image, payload);
      if (runIdRef.current !== activeRunId) return;
      setAnalyzeResponse(created);
      setPhase(phaseFromStatus(created.status));

      await Promise.all([
        getMirrorResult(created.task_id).then((nextResult) => {
          if (runIdRef.current === activeRunId) {
            setResultResponse(nextResult);
            if (TERMINAL_STATUSES.has(nextResult.status)) {
              setPhase(phaseFromStatus(nextResult.status));
            }
          }
        }),
        refreshTrace(created.task_id, activeRunId),
      ]);

      if (runIdRef.current !== activeRunId) return;
      const currentStatus = resultResponse?.status ?? created.status;
      if (!TERMINAL_STATUSES.has(currentStatus)) {
        await pollResult(created.task_id, created.next_poll_after_ms, activeRunId);
      }
    } catch (err) {
      if (runIdRef.current !== activeRunId) return;
      setPhase("failed");
      setError(err instanceof Error ? err.message : "生成失败，请稍后重试。");
    }
  }

  async function handleFeedback(params: {
    key: FeedbackKey;
    targetType: "creator" | "product" | "overall";
    eventType: "like" | "dislike" | "save" | "too_expensive" | "wrong_skin_type" | "not_me";
    targetId?: string;
    reason: string;
  }) {
    if (!taskId) return;
    setFeedback((current) => ({
      ...current,
      [params.key]: { pending: true, sent: false },
    }));

    try {
      await submitMirrorFeedback({
        task_id: taskId,
        profile_id: resultResponse?.profile_id ?? null,
        target_type: params.targetType,
        target_id: params.targetId,
        event_type: params.eventType,
        reason: params.reason,
        metadata: {
          source: "mirror-studio",
          result_status: resultResponse?.status,
        },
      });
      setFeedback((current) => ({
        ...current,
        [params.key]: { pending: false, sent: true },
      }));
    } catch (err) {
      setFeedback((current) => ({
        ...current,
        [params.key]: {
          pending: false,
          sent: false,
          error: err instanceof Error ? err.message : "反馈提交失败",
        },
      }));
    }
  }

  return (
    <main className="min-h-screen bg-bg text-foreground">
      <div
        className="pointer-events-none fixed inset-0 z-0 opacity-40"
        style={{
          background:
            "radial-gradient(ellipse 58% 40% at 18% 10%, oklch(64% 0.18 200 / 0.10), transparent 70%), radial-gradient(ellipse 50% 45% at 85% 16%, oklch(74% 0.14 82 / 0.12), transparent 68%)",
        }}
      />

      <div className="relative z-10 mx-auto grid w-full max-w-7xl gap-5 px-4 py-5 lg:grid-cols-[360px_1fr] lg:px-7">
        <aside className="space-y-4">
          <HeaderPanel />

          <form onSubmit={handleSubmit} className="space-y-3">
            <ImageUploadZone preview={imagePreview} onFile={handleImage} disabled={isRunning} />
            <QuestionnairePanel
              questionnaire={questionnaire}
              avoidText={avoidText}
              setAvoidText={setAvoidText}
              update={updateQuestionnaire}
              disabled={isRunning}
            />

            {(error || validationError) && (
              <InlineNotice tone="danger" icon={AlertCircle}>
                {error ?? validationError}
              </InlineNotice>
            )}

            <div className="grid grid-cols-[1fr_auto] gap-2">
              <button className="btn-primary min-w-0" type="submit" disabled={!canRun}>
                {isRunning ? (
                  <Loader2 className="size-4 animate-spin" aria-hidden={true} />
                ) : (
                  <Send className="size-4" aria-hidden={true} />
                )}
                {isRunning ? "主流程运行中" : "生成 MIRA 分析"}
              </button>
              <button className="btn-ghost px-3" type="button" onClick={resetRunState} disabled={isRunning}>
                <RefreshCcw className="size-4" aria-hidden={true} />
                重置
              </button>
            </div>
          </form>
        </aside>

        <section className="space-y-4">
          <TaskStatusPanel
            analyze={analyzeResponse}
            result={resultResponse}
            trace={traceResponse}
            phase={phase}
            progress={currentProgress}
          />

          {phase === "idle" && !finalResult ? <EmptyState /> : null}

          {(phase === "failed" || phase === "expired") && !finalResult ? (
            <TerminalStateCard phase={phase} reason={resultResponse?.degraded_reason ?? error} />
          ) : null}

          {finalResult ? (
            <ResultDashboard
              taskId={taskId}
              result={finalResult}
              status={resultResponse?.status ?? phase}
              degradedReason={resultResponse?.degraded_reason}
              feedback={feedback}
              onFeedback={handleFeedback}
            />
          ) : null}

          <TracePanel trace={traceResponse} open={traceOpen} setOpen={setTraceOpen} />
        </section>
      </div>
    </main>
  );
}

function HeaderPanel() {
  return (
    <header className="glass p-4">
      <div className="flex items-center justify-between gap-2.5">
        <div className="flex items-center gap-2.5">
          <div className="flex size-9 items-center justify-center rounded-md bg-primary/15 text-primary">
            <Sparkles className="size-4" aria-hidden={true} />
          </div>
          <div>
            <p className="text-lg font-semibold leading-none tracking-tight">MIRA Studio</p>
            <p className="mt-1 text-xs text-muted">真实 /api/analyze 主流程</p>
          </div>
        </div>
        <a
          href="/my-mirror"
          className="btn-ghost text-xs px-2.5 py-1.5"
          title="查看风格档案"
        >
          <User className="size-3.5" aria-hidden={true} />
          My Mirror
        </a>
      </div>
      <p className="mt-3 text-sm leading-6 text-muted">
        上传照片和偏好，创建 task，轮询结果，同步展示 Trace，并把反馈写回 /api/feedback。
      </p>
    </header>
  );
}

function ImageUploadZone({
  preview,
  onFile,
  disabled,
}: {
  preview: string | null;
  onFile: (file: File | null) => void;
  disabled: boolean;
}) {
  const [isDragOver, setIsDragOver] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setIsDragOver(false);
    if (disabled) return;
    onFile(event.dataTransfer.files?.[0] ?? null);
  }

  return (
    <div
      className={[
        "glass-card cursor-pointer p-3 transition-colors",
        isDragOver ? "border-primary ring-2 ring-primary/20" : "",
        disabled ? "pointer-events-none opacity-60" : "",
      ].join(" ")}
      onDragOver={(event) => {
        event.preventDefault();
        setIsDragOver(true);
      }}
      onDragLeave={() => setIsDragOver(false)}
      onDrop={handleDrop}
      onClick={() => inputRef.current?.click()}
      role="button"
      tabIndex={0}
      aria-label="上传分析图片"
      onKeyDown={(event) => {
        if (event.key === "Enter" || event.key === " ") inputRef.current?.click();
      }}
    >
      <span className="label-sm mb-2 flex items-center gap-1.5">
        <FileImage className="size-3.5" aria-hidden={true} />
        图片输入
      </span>

      <input
        ref={inputRef}
        type="file"
        accept="image/png,image/jpeg,image/webp"
        className="hidden"
        tabIndex={-1}
        onChange={(event) => onFile(event.target.files?.[0] ?? null)}
      />

      {preview ? (
        <div className="relative overflow-hidden rounded-md border border-border">
          <img className="aspect-[4/3] w-full object-cover" src={preview} alt="上传图片预览" />
          <button
            type="button"
            className="absolute right-2 top-2 inline-flex size-8 cursor-pointer items-center justify-center rounded-md border border-white/20 bg-black/55 text-white transition-colors hover:bg-black/75"
            onClick={(event) => {
              event.stopPropagation();
              onFile(null);
            }}
            aria-label="删除图片"
          >
            <Trash2 className="size-4" aria-hidden={true} />
          </button>
        </div>
      ) : (
        <div className="flex aspect-[4/3] flex-col items-center justify-center gap-2 rounded-md border border-dashed border-border bg-bg/40 text-center text-muted transition-colors hover:border-primary/60 hover:text-primary">
          <Upload className="size-7" aria-hidden={true} />
          <span className="text-sm">拖放或点击上传</span>
          <span className="text-xs text-muted-deep">JPEG / PNG / WEBP，最大 8MB</span>
        </div>
      )}
    </div>
  );
}

function QuestionnairePanel({
  questionnaire,
  avoidText,
  setAvoidText,
  update,
  disabled,
}: {
  questionnaire: Questionnaire;
  avoidText: string;
  setAvoidText: (value: string) => void;
  update: <K extends keyof Questionnaire>(key: K, value: Questionnaire[K]) => void;
  disabled: boolean;
}) {
  return (
    <div className="glass-card space-y-3 p-3">
      <span className="label-sm">问卷参数</span>

      <div className="grid grid-cols-2 gap-2">
        <Field label="年龄段">
          <select
            className="select-dark"
            value={questionnaire.age_range}
            onChange={(event) => update("age_range", event.target.value as Questionnaire["age_range"])}
            disabled={disabled}
          >
            {ageRanges.map((value) => (
              <option key={value} value={value}>
                {value === "unknown" ? "不确定" : value}
              </option>
            ))}
          </select>
        </Field>

        <Field label="肤质">
          <select
            className="select-dark"
            value={questionnaire.skin_type}
            onChange={(event) => update("skin_type", event.target.value as Questionnaire["skin_type"])}
            disabled={disabled}
          >
            {Object.entries(skinLabel).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </Field>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <Field label="预算下限">
          <input
            className="input-dark"
            type="number"
            min={0}
            value={questionnaire.budget_min}
            onChange={(event) => update("budget_min", Number(event.target.value))}
            disabled={disabled}
          />
        </Field>
        <Field label="预算上限">
          <input
            className="input-dark"
            type="number"
            min={0}
            value={questionnaire.budget_max}
            onChange={(event) => update("budget_max", Number(event.target.value))}
            disabled={disabled}
          />
        </Field>
      </div>

      <Field label="适用场景">
        <select
          className="select-dark"
          value={questionnaire.scenario}
          onChange={(event) => update("scenario", event.target.value as Questionnaire["scenario"])}
          disabled={disabled}
        >
          {Object.entries(scenarioLabel).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </Field>

      <Field label="妆容熟练度">
        <select
          className="select-dark"
          value={questionnaire.makeup_experience}
          onChange={(event) =>
            update("makeup_experience", event.target.value as Questionnaire["makeup_experience"])
          }
          disabled={disabled}
        >
          {Object.entries(makeupExperienceLabel).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </Field>

      <Field label="风格目标">
        <textarea
          className="textarea-dark min-h-20"
          value={questionnaire.style_goal}
          onChange={(event) => update("style_goal", event.target.value)}
          disabled={disabled}
          placeholder="例如：希望日常通勤看起来更清爽可信"
        />
      </Field>

      <Field label="避雷项">
        <input
          className="input-dark"
          value={avoidText}
          onChange={(event) => setAvoidText(event.target.value)}
          disabled={disabled}
          placeholder="用逗号或顿号分隔，例如：太甜美、太贵"
        />
      </Field>

      <Field label="发型偏好">
        <input
          className="input-dark"
          value={questionnaire.hair_preference}
          onChange={(event) => update("hair_preference", event.target.value)}
          disabled={disabled}
        />
      </Field>

      <Field label="颜色偏好">
        <input
          className="input-dark"
          value={questionnaire.color_preference}
          onChange={(event) => update("color_preference", event.target.value)}
          disabled={disabled}
        />
      </Field>
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="grid gap-1">
      <span className="label-sm">{label}</span>
      {children}
    </label>
  );
}

function InlineNotice({
  tone,
  icon: Icon,
  children,
}: {
  tone: "danger" | "warning" | "success";
  icon: typeof AlertCircle;
  children: React.ReactNode;
}) {
  const className =
    tone === "danger"
      ? "border-danger/40 bg-danger-soft text-danger"
      : tone === "warning"
        ? "border-warning/40 bg-warning/10 text-warning"
        : "border-success/40 bg-success-soft text-success";

  return (
    <div className={`flex gap-2 rounded-md border px-3 py-2 text-sm ${className}`}>
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden={true} />
      <span className="break-words">{children}</span>
    </div>
  );
}

function TaskStatusPanel({
  analyze,
  result,
  trace,
  phase,
  progress,
}: {
  analyze: AnalyzeResponse | null;
  result: MirrorResultResponse | null;
  trace: MirrorTraceResponse | null;
  phase: RunPhase;
  progress: number;
}) {
  return (
    <section className="glass p-4">
      <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
        <div>
          <p className="label-sm">任务状态</p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight">Mirror Analysis Task</h1>
          <p className="mt-1 text-sm text-muted">
            {analyze?.task_id ?? result?.task_id ?? "尚未创建 task"}
          </p>
        </div>
        <div className={`rounded-md border border-border bg-bg/45 px-3 py-2 text-sm ${getStatusTone(result?.status ?? phase)}`}>
          {result?.status ?? phase}
        </div>
      </div>

      <div className="mt-4 grid gap-3 md:grid-cols-3">
        <Metric label="当前 Agent" value={result?.current_agent ?? "等待中"} />
        <Metric label="进度信息" value={result?.progress?.message ?? "等待提交或后端返回"} />
        <Metric label="Trace Steps" value={trace ? `${trace.steps.length}` : "0"} />
      </div>

      <div className="mt-4">
        <div className="mb-2 flex items-center justify-between text-xs text-muted">
          <span>分析进度</span>
          <span className="tabular-nums">{progress}%</span>
        </div>
        <div className="h-2 overflow-hidden rounded-sm border border-border bg-bg/70">
          <div className="h-full rounded-sm bg-primary transition-all duration-300" style={{ width: `${progress}%` }} />
        </div>
      </div>

      <div className="mt-4 grid gap-2 md:grid-cols-5">
        {planningSteps.map((step) => {
          const state = stepState(step, trace, result, phase);
          const Icon = step.icon;
          return (
            <div key={step.key} className="rounded-md border border-border bg-bg/35 p-3">
              <div className="flex items-center gap-2">
                <StepIcon state={state} icon={Icon} />
                <span className="text-sm font-medium">{step.label}</span>
              </div>
              <p className={`mt-2 text-xs ${getStatusTone(state)}`}>{state}</p>
            </div>
          );
        })}
      </div>

      {result?.status === "partial" && result.degraded_reason ? (
        <div className="mt-3">
          <InlineNotice tone="warning" icon={ShieldAlert}>
            Partial result: {result.degraded_reason}
          </InlineNotice>
        </div>
      ) : null}
    </section>
  );
}

function StepIcon({
  state,
  icon: Icon,
}: {
  state: "idle" | "running" | "completed" | "failed" | "degraded";
  icon: typeof Search;
}) {
  if (state === "running") return <Loader2 className="size-4 animate-spin text-primary" aria-hidden={true} />;
  if (state === "completed") return <CheckCircle2 className="size-4 text-success" aria-hidden={true} />;
  if (state === "failed") return <XCircle className="size-4 text-danger" aria-hidden={true} />;
  if (state === "degraded") return <AlertCircle className="size-4 text-warning" aria-hidden={true} />;
  return <Icon className="size-4 text-muted-deep" aria-hidden={true} />;
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-border bg-bg/35 p-3">
      <p className="text-xs uppercase tracking-wide text-muted-deep">{label}</p>
      <p className="mt-1 truncate text-sm text-foreground" title={value}>
        {value}
      </p>
    </div>
  );
}

function EmptyState() {
  return (
    <section className="glass border-dashed p-8 text-center">
      <div className="mx-auto mb-3 flex size-12 items-center justify-center rounded-full bg-bg-strong">
        <Sparkles className="size-5 text-muted" aria-hidden={true} />
      </div>
      <h2 className="text-lg font-semibold">等待创建真实分析任务</h2>
      <p className="mx-auto mt-2 max-w-xl text-sm leading-6 text-muted">
        上传图片并提交问卷后，页面会调用 POST /api/analyze，随后轮询结果并展示 Agent trace。
      </p>
    </section>
  );
}

function TerminalStateCard({ phase, reason }: { phase: RunPhase; reason?: string | null }) {
  return (
    <section className="glass p-4">
      <InlineNotice tone="danger" icon={XCircle}>
        Task {phase}: {reason ?? "后端任务失败或已过期，请重新生成。"}
      </InlineNotice>
    </section>
  );
}

function ResultDashboard({
  taskId,
  result,
  status,
  degradedReason,
  feedback,
  onFeedback,
}: {
  taskId: string | null;
  result: MirrorResult;
  status: string;
  degradedReason?: string | null;
  feedback: Record<FeedbackKey, FeedbackState>;
  onFeedback: (params: {
    key: FeedbackKey;
    targetType: "creator" | "product" | "overall";
    eventType: "like" | "dislike" | "save" | "too_expensive" | "wrong_skin_type" | "not_me";
    targetId?: string;
    reason: string;
  }) => void;
}) {
  return (
    <div className="space-y-4">
      {status === "partial" ? (
        <InlineNotice tone="warning" icon={ShieldAlert}>
          这是 partial result。{degradedReason ?? "部分模块降级，但可用内容已展示。"}
        </InlineNotice>
      ) : null}

      <section className="glass-strong p-4">
        <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
          <StyleVerdictCard result={result} />
          <div className="flex shrink-0 flex-wrap gap-2">
            <FeedbackButton
              state={feedback.overall_like}
              icon={ThumbsUp}
              label="整体有用"
              onClick={() =>
                onFeedback({
                  key: "overall_like",
                  targetType: "overall",
                  eventType: "like",
                  reason: "整体结果有帮助",
                })
              }
            />
            <FeedbackButton
              state={feedback.overall_dislike}
              icon={ThumbsDown}
              label="不太像我"
              onClick={() =>
                onFeedback({
                  key: "overall_dislike",
                  targetType: "overall",
                  eventType: "dislike",
                  reason: "整体方向不准确",
                })
              }
            />
          </div>
        </div>
        {taskId ? <p className="mt-3 text-xs text-muted-deep">Feedback target task: {taskId}</p> : null}
      </section>

      <CreatorMatches matches={result.creator_matches} feedback={feedback} onFeedback={onFeedback} />
      <OutfitBlueprint blueprint={result.outfit_blueprint} />
      <Products products={result.product_recommendations} feedback={feedback} onFeedback={onFeedback} />
      <SafetyMemory warnings={result.safety_warnings} memory={result.memory_summary} />
    </div>
  );
}

function StyleVerdictCard({ result }: { result: MirrorResult }) {
  const verdict = result.style_verdict;
  if (!verdict) {
    return (
      <div>
        <p className="label-sm">Style Verdict</p>
        <p className="mt-2 text-sm text-muted">后端没有返回 style_verdict。</p>
      </div>
    );
  }

  return (
    <div className="min-w-0">
      <p className="label-sm">Style Verdict</p>
      <h2 className="mt-1 text-2xl font-semibold">
        {verdict.main_style}
        {verdict.secondary_style ? <span className="text-muted"> / {verdict.secondary_style}</span> : null}
      </h2>
      {verdict.summary ? <p className="mt-2 max-w-3xl text-sm leading-6 text-muted">{verdict.summary}</p> : null}
      <div className="mt-3 flex flex-wrap gap-2">
        {verdict.keywords.map((keyword) => (
          <span key={keyword} className="rounded-sm border border-border bg-bg/45 px-2 py-1 text-xs text-muted">
            {keyword}
          </span>
        ))}
        <span className="rounded-sm border border-primary/35 bg-primary/10 px-2 py-1 text-xs text-primary">
          confidence {clampScore(verdict.confidence)}%
        </span>
      </div>
    </div>
  );
}

function CreatorMatches({
  matches,
  feedback,
  onFeedback,
}: {
  matches: MirrorCreatorMatch[];
  feedback: Record<FeedbackKey, FeedbackState>;
  onFeedback: (params: {
    key: FeedbackKey;
    targetType: "creator";
    eventType: "save" | "not_me";
    targetId: string;
    reason: string;
  }) => void;
}) {
  return (
    <section className="glass-card p-4">
      <h2 className="label-sm mb-3">Creator Matches</h2>
      {matches.length === 0 ? <p className="text-sm text-muted">暂无 creator matches。</p> : null}
      <div className="grid gap-3 xl:grid-cols-2">
        {matches.map((match) => (
          <article key={match.creator_id} className="rounded-md border border-border bg-bg/45 p-3">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="text-base font-semibold">{match.name}</h3>
                <p className="mt-1 text-xs uppercase tracking-wide text-muted-deep">
                  {match.platform} · {match.match_type ?? "reference"} · confidence {clampScore(match.confidence)}%
                </p>
              </div>
              <div className="text-right text-xs text-muted">
                <p>final {clampScore(match.final_score)}%</p>
                <p>face {clampScore(match.face_similarity)}%</p>
                <p>style {clampScore(match.style_similarity)}%</p>
              </div>
            </div>

            <MiniList title="推荐理由" items={match.match_reasons} />
            <MiniList title="可学习" items={match.reference_directions} />
            <MiniList title="不要照搬" items={match.do_not_copy} />

            {match.representative_videos.length > 0 ? (
              <div className="mt-3">
                <p className="text-xs font-medium text-muted">代表视频</p>
                <div className="mt-2 grid gap-2">
                  {match.representative_videos.map((video) => (
                    <div key={video.video_id} className="rounded-sm border border-border bg-bg/50 p-2 text-xs text-muted">
                      {video.title}
                    </div>
                  ))}
                </div>
              </div>
            ) : null}

            <div className="mt-3 flex flex-wrap gap-2">
              <FeedbackButton
                state={feedback[`creator_${match.creator_id}_save`]}
                icon={Save}
                label="收藏博主"
                onClick={() =>
                  onFeedback({
                    key: `creator_${match.creator_id}_save`,
                    targetType: "creator",
                    targetId: match.creator_id,
                    eventType: "save",
                    reason: "想保存这个博主参考",
                  })
                }
              />
              <FeedbackButton
                state={feedback[`creator_${match.creator_id}_not_me`]}
                icon={ThumbsDown}
                label="不像我"
                onClick={() =>
                  onFeedback({
                    key: `creator_${match.creator_id}_not_me`,
                    targetType: "creator",
                    targetId: match.creator_id,
                    eventType: "not_me",
                    reason: "这个博主方向不适合我",
                  })
                }
              />
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

function OutfitBlueprint({ blueprint }: { blueprint: MirrorResult["outfit_blueprint"] }) {
  return (
    <section className="glass-card p-4">
      <h2 className="label-sm mb-3">Outfit Blueprint</h2>
      {!blueprint ? <p className="text-sm text-muted">后端没有返回 outfit_blueprint。</p> : null}
      {blueprint ? (
        <div className="grid gap-3 md:grid-cols-4">
          <TagList title="Colors" items={blueprint.colors} />
          <TagList title="Silhouette" items={blueprint.silhouette} />
          <TagList title="Materials" items={blueprint.materials} />
          <TagList title="Avoid" items={blueprint.avoid} danger />
        </div>
      ) : null}
    </section>
  );
}

function Products({
  products,
  feedback,
  onFeedback,
}: {
  products: ProductRecommendation[];
  feedback: Record<FeedbackKey, FeedbackState>;
  onFeedback: (params: {
    key: FeedbackKey;
    targetType: "product";
    eventType: "too_expensive" | "wrong_skin_type";
    targetId: string;
    reason: string;
  }) => void;
}) {
  return (
    <section className="glass-card p-4">
      <h2 className="label-sm mb-3">Product Recommendations</h2>
      {products.length === 0 ? <p className="text-sm text-muted">暂无 product recommendations。</p> : null}
      <div className="grid gap-3 lg:grid-cols-3">
        {products.map((product) => (
          <article key={product.product_id} className="rounded-md border border-border bg-bg/45 p-3">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="text-sm font-semibold">{product.name}</h3>
                <p className="mt-1 text-xs uppercase tracking-wide text-muted-deep">{product.category}</p>
              </div>
              <span className="shrink-0 text-sm font-semibold tabular-nums text-primary">
                ¥{product.price_cny}
              </span>
            </div>
            <p className="mt-3 text-sm leading-6 text-muted">{product.why_fit}</p>
            {product.risk_note ? (
              <p className="mt-2 rounded-sm border border-warning/25 bg-warning/10 p-2 text-xs leading-5 text-warning">
                {product.risk_note}
              </p>
            ) : null}
            <div className="mt-3 flex flex-wrap gap-2">
              <FeedbackButton
                state={feedback[`product_${product.product_id}_too_expensive`]}
                icon={ThumbsDown}
                label="太贵"
                onClick={() =>
                  onFeedback({
                    key: `product_${product.product_id}_too_expensive`,
                    targetType: "product",
                    targetId: product.product_id,
                    eventType: "too_expensive",
                    reason: "这个产品超出预算预期",
                  })
                }
              />
              <FeedbackButton
                state={feedback[`product_${product.product_id}_wrong_skin_type`]}
                icon={ShieldAlert}
                label="肤质不合"
                onClick={() =>
                  onFeedback({
                    key: `product_${product.product_id}_wrong_skin_type`,
                    targetType: "product",
                    targetId: product.product_id,
                    eventType: "wrong_skin_type",
                    reason: "这个产品不适合我的肤质",
                  })
                }
              />
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

function SafetyMemory({
  warnings,
  memory,
}: {
  warnings: string[];
  memory: MirrorResult["memory_summary"];
}) {
  return (
    <section className="grid gap-4 lg:grid-cols-2">
      <div className="glass-card p-4">
        <h2 className="label-sm mb-3">Safety Warnings</h2>
        {warnings.length ? <MiniList items={warnings} /> : <p className="text-sm text-muted">暂无安全警告。</p>}
      </div>
      <div className="glass-card p-4">
        <h2 className="label-sm mb-3">Memory Summary</h2>
        <p className="text-sm text-muted">used_memory: {memory.used_memory ? "true" : "false"}</p>
        <MiniList items={memory.applied_preferences} />
      </div>
    </section>
  );
}

function TracePanel({
  trace,
  open,
  setOpen,
}: {
  trace: MirrorTraceResponse | null;
  open: boolean;
  setOpen: (open: boolean) => void;
}) {
  return (
    <section className="glass p-4">
      <button
        type="button"
        className="flex w-full cursor-pointer items-center justify-between gap-3 text-left"
        onClick={() => setOpen(!open)}
      >
        <div>
          <p className="label-sm">Agent Trace</p>
          <p className="mt-1 text-sm text-muted">
            {trace ? `${trace.steps.length} steps · ${trace.critic_corrections.length} corrections · ${trace.memory_updates.length} memory updates` : "等待 trace"}
          </p>
        </div>
        <ChevronDown className={`size-5 transition-transform ${open ? "rotate-180" : ""}`} aria-hidden={true} />
      </button>

      {open ? (
        <div className="mt-4 space-y-4">
          {!trace ? <p className="text-sm text-muted">任务创建后会展示 trace。</p> : null}
          {trace?.orchestrator_plan ? (
            <pre className="max-h-64 overflow-auto rounded-md border border-border bg-bg/60 p-3 text-xs leading-5 text-muted">
              {JSON.stringify(trace.orchestrator_plan, null, 2)}
            </pre>
          ) : null}
          <div className="space-y-3">
            {trace?.steps.map((step) => (
              <article key={step.step_id} className="rounded-md border border-border bg-bg/45 p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold">{step.agent}</h3>
                  <span className={`text-xs ${getStatusTone(step.status)}`}>{step.status}</span>
                </div>
                <p className="mt-2 text-sm leading-6 text-muted">{step.summary}</p>
                {step.error ? <p className="mt-2 text-xs text-danger">{step.error}</p> : null}
                {step.warnings.length ? <MiniList title="Warnings" items={step.warnings} /> : null}
                {step.tool_calls.length ? (
                  <div className="mt-3 grid gap-2 md:grid-cols-2">
                    {step.tool_calls.map((toolCall, index) => (
                      <div key={`${toolCall.tool_name}-${index}`} className="rounded-sm border border-border bg-bg/55 p-2">
                        <div className="flex items-center justify-between gap-2">
                          <p className="text-xs font-semibold">{toolCall.tool_name}</p>
                          <span className="text-xs text-muted">{toolCall.status}</span>
                        </div>
                        {toolCall.input_summary ? (
                          <p className="mt-1 text-xs leading-5 text-muted">in: {toolCall.input_summary}</p>
                        ) : null}
                        {toolCall.output_summary ? (
                          <p className="mt-1 text-xs leading-5 text-muted">out: {toolCall.output_summary}</p>
                        ) : null}
                      </div>
                    ))}
                  </div>
                ) : null}
              </article>
            ))}
          </div>

          {trace?.critic_corrections.length ? (
            <TraceList title="Critic Corrections">
              {trace.critic_corrections.map((correction, index) => (
                <div key={`${correction.target}-${index}`} className="rounded-md border border-border bg-bg/45 p-3 text-sm">
                  <p className="font-medium">{correction.target}</p>
                  <p className="mt-2 text-muted">Before: {correction.before_summary}</p>
                  <p className="mt-1 text-muted">After: {correction.after_summary}</p>
                  <p className="mt-1 text-xs text-muted-deep">Reason: {correction.reason}</p>
                </div>
              ))}
            </TraceList>
          ) : null}

          {trace?.memory_updates.length ? (
            <TraceList title="Memory Updates">
              {trace.memory_updates.map((memoryUpdate, index) => (
                <div key={`${memoryUpdate.memory_type}-${index}`} className="rounded-md border border-border bg-bg/45 p-3 text-sm">
                  <p className="font-medium">{memoryUpdate.memory_type}</p>
                  <p className="mt-1 text-muted">
                    {memoryUpdate.target} · delta {memoryUpdate.weight_delta} · {memoryUpdate.source}
                  </p>
                </div>
              ))}
            </TraceList>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}

function FeedbackButton({
  state,
  icon: Icon,
  label,
  onClick,
}: {
  state?: FeedbackState;
  icon: typeof Heart;
  label: string;
  onClick: () => void;
}) {
  return (
    <button className="btn-ghost text-xs" type="button" onClick={onClick} disabled={state?.pending || state?.sent}>
      {state?.pending ? (
        <Loader2 className="size-3.5 animate-spin" aria-hidden={true} />
      ) : state?.sent ? (
        <CheckCircle2 className="size-3.5 text-success" aria-hidden={true} />
      ) : (
        <Icon className="size-3.5" aria-hidden={true} />
      )}
      {state?.sent ? "已提交" : label}
      {state?.error ? <span className="text-danger">失败</span> : null}
    </button>
  );
}

function MiniList({ title, items }: { title?: string; items: string[] }) {
  if (!items.length) return null;
  return (
    <div className="mt-3">
      {title ? <p className="text-xs font-medium text-muted">{title}</p> : null}
      <ul className="mt-1 space-y-1">
        {items.map((item, index) => (
          <li key={`${item}-${index}`} className="text-sm leading-6 text-muted">
            {item}
          </li>
        ))}
      </ul>
    </div>
  );
}

function TagList({ title, items, danger }: { title: string; items: string[]; danger?: boolean }) {
  return (
    <div>
      <p className="text-xs font-medium uppercase tracking-wide text-muted-deep">{title}</p>
      <div className="mt-2 flex flex-wrap gap-2">
        {items.length ? (
          items.map((item) => (
            <span
              key={item}
              className={`rounded-sm border px-2 py-1 text-xs ${
                danger ? "border-danger/30 bg-danger-soft text-danger" : "border-border bg-bg/45 text-muted"
              }`}
            >
              {item}
            </span>
          ))
        ) : (
          <span className="text-sm text-muted">暂无</span>
        )}
      </div>
    </div>
  );
}

function TraceList({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <h3 className="label-sm mb-2">{title}</h3>
      <div className="grid gap-2">{children}</div>
    </div>
  );
}
