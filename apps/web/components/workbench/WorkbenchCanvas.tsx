"use client";

// Fixed 1536x960 design coordinates, scaled to fit fully inside the viewport.
// All coordinates are in design-space pixels.
// Assets are RGB (no alpha). White-background assets use mix-blend-mode: multiply.

import { useCallback, useEffect, useRef, useState } from "react";
import type { CSSProperties } from "react";
import {
  Archive,
  Check,
  Compass,
  Home,
  ImagePlus,
  LoaderCircle,
  PanelRightOpen,
  Settings,
  SlidersHorizontal,
  Upload,
  User,
  X,
} from "lucide-react";
import { MirrorDialog, type MirrorFormPayload } from "./MirrorDialog";
import { ResultPaper } from "./EnvelopeSystem";
import { type AgentNode } from "./AgentDrawer";
import { type ProgressStep } from "./ProgressList";
import {
  startMirrorAnalysis,
  getMirrorResult,
  getMirrorTrace,
} from "@/lib/api";
import type {
  Questionnaire,
  MirrorResult,
  MirrorResultResponse,
  MirrorTraceResponse,
} from "@/lib/types";

// ── Canvas constants ────────────────────────────────────────────────────────

const DW = 1536;
const DH = 960;
const HANDLE_GAP_PX = 72;
const NARROW_HANDLE_GAP_PX = 86;

const RIGHT_PANEL = { left: 584, top: 54, width: 944, height: 890 };
const UPLOAD_CARD = { left: RIGHT_PANEL.left + 8, top: RIGHT_PANEL.top + 4, width: 624, height: 178 };
const PREFERENCE_CARD = {
  left: UPLOAD_CARD.left + UPLOAD_CARD.width,
  top: UPLOAD_CARD.top,
  width: RIGHT_PANEL.width - UPLOAD_CARD.width - 16,
  height: UPLOAD_CARD.height,
};
const PROGRESS_CONTENT = {
  left: RIGHT_PANEL.left + 42,
  top: RIGHT_PANEL.top + 228,
  width: RIGHT_PANEL.width - 84,
  height: 212,
};
const SEAL_HITBOX = {
  left: RIGHT_PANEL.left + RIGHT_PANEL.width / 2 - 60,
  top: RIGHT_PANEL.top + RIGHT_PANEL.height * 0.742 - 60,
  size: 120,
};
const LETTER_AREA = {
  left: RIGHT_PANEL.left + 28,
  top: RIGHT_PANEL.top + 470,
  width: RIGHT_PANEL.width - 56,
  height: 412,
};

// ── Phase ───────────────────────────────────────────────────────────────────

type WorkbenchPhase = "idle" | "form" | "submitting" | "polling" | "done" | "error";

// ── Default step / node state ───────────────────────────────────────────────

const STEP_KEYS = ["reading", "analyzing", "matching", "beauty", "styling", "report"] as const;
const STEP_LABELS_MAP: Record<string, string> = {
  reading: "读取图片", analyzing: "检索博主", matching: "分析风格",
  beauty: "美妆建议", styling: "生成方案", report: "安全审校",
};

const DEMO_RESULT: MirrorResult = {
  style_verdict: {
    main_style: "清透通勤 · 轻复古",
    secondary_style: "低饱和法式感",
    keywords: ["干净轮廓", "雾面底妆", "低饱和玫瑰", "精致但不费力"],
    confidence: 0.86,
    summary: "你的五官线条更适合把重点放在干净底妆、柔和眉眼和低饱和唇色上。建议走“清透通勤 + 轻复古”的路线：保留自然亲和感，同时用更明确的眉形、腮红位置和配色统一度提升精致感。",
  },
  creator_matches: [
    {
      creator_id: "demo_creator_1",
      name: "林小鹿",
      platform: "小红书",
      confidence: 0.88,
      match_type: "makeup_style",
      final_score: 0.91,
      face_similarity: 0.78,
      style_similarity: 0.94,
      content_tag_similarity: 0.86,
      feedback_score: 0.84,
      match_reasons: ["清透底妆", "低饱和通勤", "眉眼自然放大"],
      reference_directions: ["学习她的腮红边界和唇颊同色", "参考通勤眼影的消肿范围"],
      representative_videos: [],
      do_not_copy: ["不要照搬过浅发色", "避免过度卧蚕提亮"],
    },
    {
      creator_id: "demo_creator_2",
      name: "Mina日常妆",
      platform: "抖音",
      confidence: 0.82,
      match_type: "daily_outfit",
      final_score: 0.87,
      face_similarity: 0.74,
      style_similarity: 0.9,
      content_tag_similarity: 0.8,
      feedback_score: 0.82,
      match_reasons: ["松弛通勤", "米灰色系", "配饰克制"],
      reference_directions: ["参考她的针织和衬衫叠穿", "保留小面积金色配饰"],
      representative_videos: [],
      do_not_copy: ["避免整体过灰", "不要把廓形放得太宽"],
    },
  ],
  outfit_blueprint: {
    colors: ["奶油白", "雾玫瑰", "苔藓绿", "柔灰棕"],
    silhouette: ["短上衣 + 高腰直筒", "微收腰外套", "轻量针织叠穿"],
    materials: ["细纹针织", "哑光皮革", "垂感西装料"],
    avoid: ["高荧光色", "厚重全黑", "过甜蕾丝"],
  },
  beauty_playbooks: [
    {
      title: "15 分钟清透通勤妆",
      based_on_creator_ids: ["demo_creator_1"],
      why_this_route: "这条路线能先统一肤色和面部明暗，再用低饱和颜色提高气色，适合上班、面试和日常拍照。",
      skill_level: "beginner",
      steps: [
        { order: 1, instruction: "薄涂保湿妆前，粉底只上在面中和泛红处。", tip: "边缘用海绵余粉带过，保留皮肤质感。" },
        { order: 2, instruction: "眉尾稍拉长，眉峰不要太尖。", tip: "用灰棕色眉粉比纯黑更柔和。" },
        { order: 3, instruction: "眼影选奶茶棕打底，眼尾轻压一层灰玫瑰。", tip: "亮片只点在眼中，不铺满卧蚕。" },
        { order: 4, instruction: "腮红从眼下外侧向太阳穴轻扫，和唇色保持同色系。", tip: "低饱和玫瑰色比橘粉更稳。" },
      ],
      product_suggestions: [
        { product_id: "demo_p1", category: "底妆", name: "轻雾持妆粉底液", price_cny: 189, why_fit: "薄涂不厚重，适合通勤场景。" },
        { product_id: "demo_p2", category: "唇颊", name: "雾玫瑰双用膏", price_cny: 89, why_fit: "唇颊同色能快速统一风格。" },
      ],
    },
  ],
  representative_videos: [],
  product_recommendations: [
    { product_id: "demo_p1", category: "底妆", name: "轻雾持妆粉底液", price_cny: 189, why_fit: "修饰泛红但不压皮肤质感，适合清透通勤路线。" },
    { product_id: "demo_p2", category: "唇颊", name: "雾玫瑰双用膏", price_cny: 89, why_fit: "一支完成腮红和唇色，降低新手配色难度。" },
    { product_id: "demo_p3", category: "眼影", name: "奶茶灰棕四色盘", price_cny: 129, why_fit: "低饱和消肿色，适合自然放大眼睛。" },
    { product_id: "demo_p4", category: "配饰", name: "细金边小耳扣", price_cny: 79, why_fit: "和页面金色气质一致，提升精致度但不抢脸。" },
  ],
  safety_warnings: ["示例结果仅用于演示产品流程；真实建议会基于你上传的照片和偏好生成。"],
  memory_summary: {
    used_memory: true,
    applied_preferences: ["预算 300 元内", "通勤优先", "避开过甜妆感"],
  },
};

function makeIdleSteps(): ProgressStep[] {
  return STEP_KEYS.map(k => ({ key: k, label: STEP_LABELS_MAP[k], status: "idle", progress: 0 }));
}

const NODE_KEYS = ["orchestrator", "vision", "style", "beauty", "critic", "report"] as const;
const NODE_LABELS_MAP: Record<string, string> = {
  orchestrator: "整理需求", vision: "博主检索", style: "风格匹配",
  beauty: "美妆建议", critic: "安全审校", report: "生成档案",
};

function makeIdleNodes(): AgentNode[] {
  return NODE_KEYS.map(k => ({ key: k, label: NODE_LABELS_MAP[k], status: "idle" }));
}

// ── Mapping helpers ─────────────────────────────────────────────────────────

function parseBudget(range: string): [number, number] {
  if (range === "100 内") return [0, 100];
  if (range === "100-300") return [100, 300];
  if (range === "300-600") return [300, 600];
  if (range === "600+") return [600, 3000];
  // Legacy values (keep for safety)
  if (range === "0-200") return [0, 200];
  if (range === "200-500") return [200, 500];
  if (range === "500-1000") return [500, 1000];
  if (range === "1000-3000") return [1000, 3000];
  if (range === "3000+") return [3000, 9999];
  return [0, 500];
}

function mapPayloadToQuestionnaire(p: MirrorFormPayload): Questionnaire {
  const [bMin, bMax] = parseBudget(p.budget_range);

  // Chinese form labels → English API enum values
  const skinMap: Record<string, Questionnaire["skin_type"]> = {
    "干皮": "dry", "油皮": "oily", "混干": "combination", "混油": "combination",
    "敏感": "sensitive", "不确定": "normal",
    // English fallbacks
    dry: "dry", oily: "oily", combination: "combination",
    sensitive: "sensitive", normal: "normal",
  };
  const skillMap: Record<string, Questionnaire["makeup_experience"]> = {
    "新手": "beginner", "只会底妆": "beginner",
    "日常妆 OK": "intermediate", "眼妆不熟": "intermediate",
    "会完整妆": "advanced", "想进阶": "advanced",
    // English fallbacks
    beginner: "beginner", intermediate: "intermediate", advanced: "advanced",
  };
  const sceneMap: Record<string, Questionnaire["scenario"]> = {
    "通勤": "daily_work", "面试": "interview", "约会": "date",
    "拍照": "date", "校园": "school", "聚会": "formal",
    "旅行": "travel", "正式场合": "formal",
    "想换风格": "other", "随便看看": "other",
    // English fallbacks
    daily_work: "daily_work", interview: "interview", date: "date",
    travel: "travel", formal: "formal", school: "school", other: "other",
  };

  return {
    age_range: "25-30",
    skin_type: skinMap[p.skin_type] ?? "normal",
    budget_min: bMin,
    budget_max: bMax,
    scenario: sceneMap[p.scene_goals[0]] ?? "other",
    style_goal: p.style_preferences.join(", ") || p.style_note || "自然日常",
    avoid: p.avoid_list.length ? p.avoid_list : p.avoid_note ? [p.avoid_note] : [],
    makeup_experience: skillMap[p.makeup_skill_level] ?? "beginner",
    hair_preference: "",
    color_preference: p.style_preferences.includes("清透") ? "low_saturation"
      : p.style_preferences.includes("明艳") ? "bright" : "",
  };
}

const AGENT_TO_STEP: Record<string, string> = {
  orchestrator: "reading",
  mirror_match: "analyzing", vision_agent: "analyzing", vision: "analyzing",
  style_outfit: "matching", style_agent: "matching", style: "matching",
  beauty_agent: "beauty", beauty: "beauty",
  creator_reference: "styling",
  critic_memory: "report", report_agent: "report", report: "report",
};

function mapResultToSteps(res: MirrorResultResponse): ProgressStep[] {
  const steps = makeIdleSteps();
  const total = res.progress?.total ?? STEP_KEYS.length;
  const completed = res.progress?.completed ?? 0;
  const currentAgent = res.current_agent ?? null;
  const currentStepKey = currentAgent ? (AGENT_TO_STEP[currentAgent] ?? null) : null;

  let doneCount = 0;
  for (const step of steps) {
    if (doneCount < completed) {
      step.status = "done";
      step.progress = 1;
      doneCount++;
    } else if (step.key === currentStepKey) {
      step.status = "running";
      step.progress = completed / Math.max(total, 1);
      break;
    }
  }

  if (res.status === "completed" || res.status === "partial") {
    for (const step of steps) { step.status = "done"; step.progress = 1; }
  }
  if (res.status === "failed" || res.status === "expired") {
    for (const step of steps) {
      if (step.status === "running") step.status = "error";
    }
  }
  return steps;
}

function traceStatusToNode(s: string): AgentNode["status"] {
  if (s === "running") return "running";
  if (s === "completed" || s === "degraded" || s === "corrected") return "done";
  if (s === "failed") return "error";
  return "idle";
}

const AGENT_TO_NODE: Record<string, string> = {
  orchestrator: "orchestrator",
  mirror_match: "vision", vision_agent: "vision", vision: "vision",
  style_outfit: "style", style_agent: "style", style: "style",
  creator_reference: "report",
  beauty_agent: "beauty", beauty: "beauty",
  critic_memory: "critic", report_agent: "critic", report: "critic",
};

function mapTraceToNodes(trace: MirrorTraceResponse): AgentNode[] {
  const nodes = makeIdleNodes();
  for (const step of trace.steps) {
    const key = AGENT_TO_NODE[step.agent] ?? step.agent;
    const node = nodes.find(n => n.key === key);
    if (node) {
      node.status = traceStatusToNode(step.status);
      node.detail = step.summary ?? undefined;
      node.elapsed_ms = step.duration_ms ?? undefined;
    }
  }
  return nodes;
}

// ── useCanvasScale ──────────────────────────────────────────────────────────

function useCanvasScale() {
  const [viewport, setViewport] = useState({ scale: 1, left: 0, top: 0, extraDesignWidth: 0, compact: false });
  useEffect(() => {
    function update() {
      const vw = window.innerWidth || document.documentElement.clientWidth || DW;
      const vh = window.innerHeight || document.documentElement.clientHeight || DH;
      const compact = vw < 980 || vw / Math.max(vh, 1) < 1.05;
      const handleGap = vw < 700 ? NARROW_HANDLE_GAP_PX : HANDLE_GAP_PX;
      const availableWidth = Math.max(vw - handleGap, 220);
      const scale = Math.min(availableWidth / DW, vh / DH);
      const renderedWidth = DW * scale;
      const extraDesignWidth = Math.max((availableWidth - renderedWidth) / scale, 0);
      setViewport({
        scale,
        left: 0,
        top: (vh - DH * scale) / 2,
        extraDesignWidth,
        compact,
      });
    }
    update();
    window.addEventListener("resize", update);
    return () => window.removeEventListener("resize", update);
  }, []);
  return viewport;
}

// ── WorkbenchCanvas ─────────────────────────────────────────────────────────

export function WorkbenchCanvas() {
  const { scale, left: stageLeft, top: stageTop, extraDesignWidth, compact } = useCanvasScale();
  const stageWidth = DW + extraDesignWidth;
  const rightShift = extraDesignWidth;
  const rx = (value: number) => value + rightShift;

  const [drawerOpen, setDrawerOpen] = useState(false);
  const [letterOpen, setLetterOpen] = useState(false);
  const [sealFlashing, setSealFlashing] = useState(false);
  const [uploadedFile, setUploadedFile] = useState<File | null>(null);
  const [phase, setPhase] = useState<WorkbenchPhase>("idle");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [steps, setSteps] = useState<ProgressStep[]>(makeIdleSteps);
  const [nodes, setNodes] = useState<AgentNode[]>(makeIdleNodes);
  const [result, setResult] = useState<MirrorResult | null>(null);
  const [degradedReason, setDegradedReason] = useState<string | null>(null);

  const pollRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const demoTimersRef = useRef<ReturnType<typeof setTimeout>[]>([]);

  const clearDemoTimers = useCallback(() => {
    for (const timer of demoTimersRef.current) clearTimeout(timer);
    demoTimersRef.current = [];
  }, []);

  useEffect(() => () => {
    if (pollRef.current) clearTimeout(pollRef.current);
    clearDemoTimers();
  }, [clearDemoTimers]);

  const setDemoStep = useCallback((activeIndex: number, done = false) => {
    setSteps(makeIdleSteps().map((step, index) => {
      if (done || index < activeIndex) return { ...step, status: "done", progress: 1 };
      if (index === activeIndex) return { ...step, status: "running", progress: 0.68 };
      return step;
    }));
    setNodes(makeIdleNodes().map((node, index) => {
      if (done || index < Math.min(activeIndex, NODE_KEYS.length)) return { ...node, status: "done" };
      if (index === Math.min(activeIndex, NODE_KEYS.length - 1)) return { ...node, status: "running" };
      return node;
    }));
  }, []);

  const startDemoFlow = useCallback(() => {
    if (phase === "submitting" || phase === "polling") return;
    if (pollRef.current) clearTimeout(pollRef.current);
    clearDemoTimers();
    setUploadedFile(null);
    setResult(null);
    setDegradedReason(null);
    setErrorMsg(null);
    setLetterOpen(false);
    setDrawerOpen(false);
    setPhase("polling");
    setDemoStep(0);

    STEP_KEYS.forEach((_, index) => {
      demoTimersRef.current.push(setTimeout(() => setDemoStep(index), index * 720));
    });
    demoTimersRef.current.push(setTimeout(() => {
      setDemoStep(STEP_KEYS.length - 1, true);
      setResult(DEMO_RESULT);
      setPhase("done");
    }, STEP_KEYS.length * 720 + 360));
  }, [clearDemoTimers, phase, setDemoStep]);

  const doPoll = useCallback(async (id: string) => {
    try {
      const res = await getMirrorResult(id);
      setSteps(mapResultToSteps(res));

      if (res.status === "running" || res.status === "completed" || res.status === "partial") {
        getMirrorTrace(id).then(trace => setNodes(mapTraceToNodes(trace))).catch(() => {});
      }

      if (res.status === "completed" || res.status === "partial") {
        setResult(res.result ?? null);
        setDegradedReason(res.degraded_reason ?? null);
        setPhase("done");
      } else if (res.status === "failed" || res.status === "expired") {
        setPhase("error");
        setErrorMsg("分析失败，请重试");
      } else {
        const delay = Math.max(res.next_poll_after_ms ?? 3000, 1500);
        pollRef.current = setTimeout(() => doPoll(id), delay);
      }
    } catch (e) {
      setPhase("error");
      setErrorMsg(e instanceof Error ? e.message : "网络错误，请重试");
    }
  }, []);

  async function handleSubmit(payload: MirrorFormPayload) {
    const file = payload.photo_file ?? uploadedFile;
    if (!file) return;
    if (phase === "submitting" || phase === "polling") return;

    if (pollRef.current) clearTimeout(pollRef.current);
    clearDemoTimers();
    setPhase("submitting");
    setErrorMsg(null);
    setSteps(makeIdleSteps());
    setNodes(makeIdleNodes());
    setResult(null);
    setDegradedReason(null);
    setLetterOpen(false);

    try {
      const questionnaire = mapPayloadToQuestionnaire(payload);
      const res = await startMirrorAnalysis(file, questionnaire);
      setPhase("polling");
      const delay = Math.max(res.next_poll_after_ms ?? 2000, 1000);
      pollRef.current = setTimeout(() => doPoll(res.task_id), delay);
    } catch (e) {
      setPhase("error");
      setErrorMsg(e instanceof Error ? e.message : "提交失败，请重试");
    }
  }

  function handleSealClick() {
    if (phase !== "done" || sealFlashing) return;
    setSealFlashing(true);
    setDrawerOpen(false);
    setTimeout(() => { setSealFlashing(false); setLetterOpen(true); }, 420);
  }

  const sealReady = phase === "done";
  const isForm = phase === "form";
  const isAnalyzing = phase === "submitting" || phase === "polling";
  const mirrorFormVisible = isForm || isAnalyzing;
  const drawerAvailable = !isForm && !isAnalyzing && !sealFlashing && !letterOpen;
  const rightPanelOpacity = isForm ? 0.54 : 1;
  const topCardContentOpacity = isForm ? 0.14 : isAnalyzing ? 0.44 : 0.96;
  const progressContentOpacity = isForm ? 0.14 : 1;
  const progressIsPrimary = isAnalyzing || phase === "error";

  useEffect(() => {
    if (!drawerAvailable && drawerOpen) setDrawerOpen(false);
  }, [drawerAvailable, drawerOpen]);

  if (compact) {
    return (
      <CompactWorkbench
        phase={phase}
        steps={steps}
        nodes={nodes}
        result={result}
        degradedReason={degradedReason}
        uploadedFile={uploadedFile}
        errorMsg={errorMsg}
        letterOpen={letterOpen}
        sealFlashing={sealFlashing}
        isAnalyzing={isAnalyzing}
        mirrorFormVisible={mirrorFormVisible}
        onSubmit={handleSubmit}
        onStartDemo={startDemoFlow}
        onSealClick={handleSealClick}
        onCloseLetter={() => setLetterOpen(false)}
        onOpenForm={() => setPhase("form")}
        onFileSelected={(file) => {
          setUploadedFile(file);
          setPhase("form");
        }}
      />
    );
  }

  return (
    <div style={{ position: "relative", width: "100vw", height: "100vh", background: "#111a0f", overflow: "hidden" }}>
      <img
        src="/assets/mira/background/ornate-stage-bg.png"
        alt=""
        style={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover", objectPosition: "center", zIndex: 0 }}
        draggable={false}
      />
      <div style={{ position: "absolute", top: 18, right: 28, zIndex: 200, display: "flex", alignItems: "center", pointerEvents: "none" }}>
        <button title="登录功能即将上线" style={{ display: "flex", alignItems: "center", gap: 9, height: 34, padding: "0 14px", background: "rgba(17,26,15,0.28)", border: "1px solid rgba(210,180,117,0.34)", borderRadius: 18, cursor: "default", color: "#d8bd7d", fontSize: 14, fontWeight: 600, lineHeight: 1, pointerEvents: "auto", boxShadow: "0 3px 14px rgba(14,20,10,0.22), inset 0 1px 0 rgba(255,241,194,0.12)", backdropFilter: "blur(4px)", opacity: 0.7 }}>
          <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><circle cx="12" cy="8" r="4"/><path d="M4 20c0-4 3.6-7 8-7s8 3 8 7"/></svg>
          登录 / 注册
        </button>
      </div>
      <button
        onClick={() => drawerAvailable && setDrawerOpen(v => !v)}
        disabled={!drawerAvailable}
        aria-label={drawerOpen ? "收起工作流" : "展开工作流"}
        style={{
          position: "absolute",
          right: 0,
          top: "50%",
          transform: "translateY(-50%)",
          width: 32,
          height: 96,
          background: "none",
          border: "none",
          cursor: drawerAvailable ? "pointer" : "default",
          zIndex: 190,
          padding: 0,
          opacity: drawerAvailable ? 1 : 0,
          pointerEvents: drawerAvailable ? "auto" : "none",
          transition: "opacity 220ms ease",
        }}
      >
        <img src="/assets/mira/drawer/drawer-handle.png" alt="" style={{ width: "100%", height: "100%", objectFit: "contain" }} draggable={false} />
        <span style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center", color: "#c9a84c", fontSize: 16, transform: drawerOpen ? "rotate(180deg)" : "none", transition: "transform 300ms" }}>›</span>
      </button>
      <div style={{ position: "absolute", left: stageLeft, top: stageTop, width: stageWidth, height: DH, transform: `scale(${scale})`, transformOrigin: "top left", overflow: "hidden", zIndex: 1 }}>

        {/* z=0 Background */}
        <img src="/assets/mira/background/ornate-stage-bg.png" alt="" style={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover", objectPosition: "center", zIndex: 0 }} draggable={false} />
        <div aria-hidden="true" style={{ position: "absolute", left: 172, top: 50, width: 408, height: 1, background: "linear-gradient(90deg, transparent, rgba(202,171,89,0.42), transparent)", boxShadow: "0 0 10px rgba(202,171,89,0.14)", zIndex: 2 }} />
        <div aria-hidden="true" style={{ position: "absolute", left: rx(RIGHT_PANEL.left - 58), top: 50, width: 178, height: 1, background: "linear-gradient(90deg, transparent, rgba(202,171,89,0.38), transparent)", boxShadow: "0 0 10px rgba(202,171,89,0.12)", zIndex: 2 }} />
        <div aria-hidden="true" style={{ position: "absolute", left: rx(RIGHT_PANEL.left - 72), bottom: 54, width: 218, height: 1, background: "linear-gradient(90deg, transparent, rgba(202,171,89,0.34), transparent)", zIndex: 2 }} />

        {/* z=10 Left nav image */}
        <img src="/assets/mira/nav/nav-drawer-composite.png" alt="" style={{ position: "absolute", left: 0, top: 0, width: 155, height: DH, objectFit: "cover", objectPosition: "left center", zIndex: 10 }} draggable={false} />

        {/* z=20 Nav links */}
        <nav aria-label="主导航" style={{ position: "absolute", left: 0, top: 0, width: 155, height: DH, zIndex: 20, display: "flex", flexDirection: "column", alignItems: "center", paddingTop: 120, gap: 48 }}>
          {[{ label: "首页", href: "/" }, { label: "工作台", href: "/mirror-studio", active: true }, { label: "档案室", href: "/my-mirror" }, { label: "设置", href: "#" }].map(({ label, href, active }) => (
            <a key={label} href={href} style={{ width: 80, height: 48, display: "flex", alignItems: "flex-end", justifyContent: "center", paddingBottom: 4, fontSize: 11, letterSpacing: "0.08em", color: active ? "#c9a84c" : "transparent", textDecoration: "none" }}>{label}</a>
          ))}
        </nav>

        {/* z=10 Mirror frame */}
        <img src="/assets/mira/mirror/mirror-full-empty.png" alt="魔法镜" style={{ position: "absolute", left: 176, top: 4, width: 434, height: 952, objectFit: "contain", zIndex: 10 }} draggable={false} />

        {/* z=20 Mirror NPC safe zone */}
        <div style={{ position: "absolute", left: 228, top: 124, width: 330, height: 690, zIndex: 34, overflow: "hidden", borderRadius: "50% 50% 46% 46% / 14% 14% 8% 8%", border: "1px solid rgba(230,192,110,0.12)", background: "radial-gradient(circle at 50% 12%, rgba(238,205,132,0.13), transparent 40%), radial-gradient(circle at 50% 52%, rgba(221,232,211,0.06), transparent 46%), linear-gradient(180deg, rgba(16,31,22,0.18), rgba(8,18,13,0.08))", boxShadow: "inset 0 0 22px rgba(238,205,132,0.08), inset 0 0 44px rgba(0,0,0,0.16), 0 0 18px rgba(230,192,110,0.08)", opacity: isAnalyzing ? 0.46 : 1, transition: "opacity 220ms ease" }}>
          <div style={{ position: "absolute", inset: 8, zIndex: 1, pointerEvents: "none", borderRadius: "50% 50% 46% 46% / 14% 14% 8% 8%", border: "1px solid rgba(230,192,110,0.1)", background: "repeating-linear-gradient(45deg, rgba(230,192,110,0.03) 0 1px, transparent 1px 14px), repeating-linear-gradient(135deg, rgba(255,238,184,0.02) 0 1px, transparent 1px 18px), linear-gradient(115deg, transparent 0 24%, rgba(255,255,232,0.1) 35%, transparent 48% 100%)", mixBlendMode: "screen" }} />
          {mirrorFormVisible && (
            <div style={{ position: "absolute", inset: 0, zIndex: 10, padding: "42px 26px 34px", display: "flex", flexDirection: "column" }}>
              <MirrorDialog onSubmit={handleSubmit} disabled={isAnalyzing} initialPhotoFile={uploadedFile} />
            </div>
          )}
          {!mirrorFormVisible && (
            <div style={{ position: "absolute", inset: 0, zIndex: 9, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", padding: "0 42px", textAlign: "center", pointerEvents: "none" }}>
              <div style={{ color: "#c9a84c", fontSize: 13, letterSpacing: "0.24em", marginBottom: 0, opacity: 0.72 }}>MIRA</div>
            </div>
          )}
        </div>

        {/* z=7 Right decorative composite: no text, no wax seal. */}
        <img
          src="/assets/mira/cards/right-workbench-composite-clean.png"
          alt=""
          style={{
            position: "absolute",
            left: rx(RIGHT_PANEL.left),
            top: RIGHT_PANEL.top,
            width: RIGHT_PANEL.width,
            height: RIGHT_PANEL.height,
            objectFit: "fill",
            zIndex: 7,
            pointerEvents: "none",
            opacity: rightPanelOpacity,
            filter: isForm ? "brightness(0.96) saturate(0.94)" : "brightness(1.02)",
            transition: "opacity 220ms ease, filter 220ms ease",
          }}
          draggable={false}
        />
        <div
          aria-hidden="true"
          style={{
            position: "absolute",
            left: rx(PROGRESS_CONTENT.left - 10),
            top: PROGRESS_CONTENT.top - 12,
            width: PROGRESS_CONTENT.width + 20,
            height: PROGRESS_CONTENT.height + 22,
            zIndex: 18,
            pointerEvents: "none",
            border: "1px solid rgba(159,130,71,0.18)",
            borderRadius: 14,
            background: isForm
              ? "rgba(18,28,15,0.34)"
              : "linear-gradient(180deg, rgba(245,222,171,0.18), rgba(26,42,18,0.1))",
            boxShadow: progressIsPrimary
              ? "0 0 28px rgba(201,168,76,0.13), inset 0 1px 0 rgba(255,240,196,0.16)"
              : "inset 0 1px 0 rgba(255,240,196,0.08)",
            backdropFilter: "blur(2px)",
            opacity: isForm ? 0.18 : 0.86,
            transition: "opacity 220ms ease, box-shadow 220ms ease",
          }}
        />
        {/* z=20 Upload card content */}
        <label style={{ position: "absolute", left: rx(UPLOAD_CARD.left), top: UPLOAD_CARD.top, width: UPLOAD_CARD.width, height: UPLOAD_CARD.height, zIndex: 20, display: "flex", alignItems: "center", gap: 22, padding: "0 36px 0 58px", cursor: isAnalyzing ? "not-allowed" : "pointer", opacity: topCardContentOpacity, pointerEvents: isAnalyzing ? "none" : "auto", transition: "opacity 220ms ease" }}>
          <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="#b8975a" strokeWidth="1.5"><polyline points="16 16 12 12 8 16"/><line x1="12" y1="12" x2="12" y2="21"/><path d="M20.39 18.39A5 5 0 0 0 18 9h-1.26A8 8 0 1 0 3 16.3"/></svg>
          <div>
            <div style={{ color: "#d4b483", fontSize: 15, fontWeight: 600, marginBottom: 4 }}>
              {uploadedFile ? uploadedFile.name : "上传图片 / 打开图像"}
            </div>
            {!uploadedFile && <div style={{ color: "#b8975a88", fontSize: 11, lineHeight: 1.6 }}>支持 JPG、PNG、WEBP 格式 · 单张不超过 20MB</div>}
          </div>
          <input type="file" accept="image/jpeg,image/png,image/webp" style={{ display: "none" }} disabled={isAnalyzing} onChange={(e) => { const f = e.target.files?.[0]; if (f) { setUploadedFile(f); setPhase("form"); } }} />
        </label>
        {!isForm && (
          <button
            type="button"
            onClick={startDemoFlow}
            disabled={isAnalyzing}
            style={{
              position: "absolute",
              left: rx(UPLOAD_CARD.left + 430),
              top: UPLOAD_CARD.top + 108,
              width: 132,
              height: 34,
              zIndex: 24,
              border: "1px solid rgba(154,119,55,0.48)",
              borderRadius: 18,
              background: isAnalyzing ? "rgba(84,67,37,0.16)" : "linear-gradient(180deg, rgba(242,216,152,0.34), rgba(128,93,42,0.18))",
              color: "#8d6a2e",
              fontSize: 13,
              fontWeight: 700,
              letterSpacing: 0,
              cursor: isAnalyzing ? "default" : "pointer",
              opacity: isAnalyzing ? 0.48 : 0.96,
              boxShadow: "inset 0 1px 0 rgba(255,244,201,0.32), 0 6px 16px rgba(78,54,20,0.08)",
            }}
          >
            体验示例
          </button>
        )}

        {/* z=20 Preference card content */}
        <a href="/my-mirror" style={{ position: "absolute", left: rx(PREFERENCE_CARD.left), top: PREFERENCE_CARD.top, width: PREFERENCE_CARD.width, height: PREFERENCE_CARD.height, zIndex: 20, display: "flex", alignItems: "center", gap: 16, padding: "0 28px", background: "none", border: "none", cursor: "pointer", opacity: topCardContentOpacity, pointerEvents: isAnalyzing ? "none" : "auto", transition: "opacity 220ms ease", textDecoration: "none" }}>
          <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="#b8975a" strokeWidth="1.5"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>
          <div>
            <div style={{ color: "#d4b483", fontSize: 14, fontWeight: 600, marginBottom: 3 }}>我的档案</div>
            <div style={{ color: "#b8975a88", fontSize: 11 }}>查看历史分析与风格记忆</div>
          </div>
        </a>
        {!isForm && (
          <div
            aria-hidden="true"
            style={{
              position: "absolute",
              left: rx(PREFERENCE_CARD.left + 68),
              top: PREFERENCE_CARD.top + 106,
              zIndex: 21,
              display: "flex",
              gap: 7,
              opacity: topCardContentOpacity,
              pointerEvents: "none",
            }}
          >
            {["历史分析", "风格记忆", "收藏博主"].map((item) => (
              <span
                key={item}
                style={{
                  height: 21,
                  padding: "0 8px",
                  border: "1px solid rgba(154,119,55,0.26)",
                  borderRadius: 11,
                  color: "#9b7736",
                  background: "rgba(247,225,174,0.18)",
                  fontSize: 10,
                  lineHeight: "19px",
                  fontWeight: 600,
                }}
              >
                {item}
              </span>
            ))}
          </div>
        )}

        {/* z=20 Progress rows */}
        <div style={{ position: "absolute", left: rx(PROGRESS_CONTENT.left), top: PROGRESS_CONTENT.top, width: PROGRESS_CONTENT.width, height: PROGRESS_CONTENT.height, zIndex: progressIsPrimary ? 32 : 20, opacity: progressContentOpacity, pointerEvents: isForm ? "none" : "auto", transition: "opacity 220ms ease", filter: progressIsPrimary ? "drop-shadow(0 0 16px rgba(201,168,76,0.16))" : "none" }}>
          {phase === "error" && errorMsg && (
            <div style={{ position: "absolute", top: 6, left: 32, right: 32, fontSize: 11, color: "#f87171", textAlign: "center" }}>{errorMsg}</div>
          )}
          {steps.map((step, i) => <ProgressRow key={step.key} step={step} iconIndex={i + 1} index={i} />)}
        </div>

        {/* z=30 Wax seal — hidden once letter is open */}
        {!letterOpen && sealReady && (
          <button
            onClick={handleSealClick}
            disabled={!sealReady}
            aria-label="打开风格档案"
            style={{
              position: "absolute",
              left: rx(SEAL_HITBOX.left),
              top: SEAL_HITBOX.top,
              width: SEAL_HITBOX.size, height: SEAL_HITBOX.size,
              background: "none", border: "none",
              cursor: sealReady ? "pointer" : "default",
              zIndex: sealFlashing ? 90 : sealReady ? 70 : 30, padding: 0,
              opacity: 1,
            }}
          >
            <img
              src="/assets/mira/envelope/wax-seal.png"
              alt="火漆印章"
              style={{
                width: "100%", height: "100%", objectFit: "contain",
                mixBlendMode: sealFlashing ? "normal" : "multiply",
                filter: sealFlashing
                  ? "brightness(6) saturate(0) drop-shadow(0 0 30px rgba(255,245,210,0.95))"
                  : sealReady
                    ? "drop-shadow(0 0 10px rgba(180,120,40,0.6))"
                    : "none",
                transition: sealFlashing ? "none" : "filter 0.2s",
              }}
              draggable={false}
            />
            {sealReady && !sealFlashing && (
              <span style={{ position: "absolute", inset: 0, borderRadius: "50%", animation: "node-pulse 1.8s ease infinite", pointerEvents: "none" }} />
            )}
          </button>
        )}

        {!sealReady && !letterOpen && (
          <div
            aria-hidden="true"
            style={{
              position: "absolute",
              left: rx(RIGHT_PANEL.left + RIGHT_PANEL.width / 2 - 48),
              top: RIGHT_PANEL.top + 480,
              width: 128,
              height: 96,
              zIndex: 21,
              pointerEvents: "none",
              background: "linear-gradient(135deg, rgba(231,200,144,0) 0 17%, rgba(231,200,144,0.72) 28% 56%, rgba(231,200,144,0) 74% 100%), linear-gradient(45deg, rgba(177,125,65,0.1), rgba(244,222,170,0.18), rgba(141,88,45,0.08)), repeating-linear-gradient(36deg, rgba(128,83,42,0.035) 0 1px, transparent 1px 9px)",
              clipPath: "polygon(8% 19%, 50% 2%, 92% 19%, 92% 80%, 50% 98%, 8% 80%)",
              backdropFilter: "blur(1.5px)",
              opacity: isForm ? 0.04 : 0.62,
              mixBlendMode: "normal",
            }}
          />
        )}

        {!sealReady && !letterOpen && !isForm && (
          <p style={{ position: "absolute", left: rx(RIGHT_PANEL.left), width: RIGHT_PANEL.width, bottom: 20, textAlign: "center", fontSize: 12, fontWeight: 600, color: isAnalyzing ? "#9f7836" : "#b8975a70", zIndex: 22 }}>
            {isAnalyzing ? "MIRA 正在整理你的风格档案…" : "点击“体验示例”可直接查看完整演示结果"}
          </p>
        )}

        {/* z=60 Letter overlay — unfolds over envelope area */}
        {letterOpen && (
          <div style={{ position: "absolute", left: rx(LETTER_AREA.left), top: LETTER_AREA.top, width: LETTER_AREA.width, height: LETTER_AREA.height, zIndex: 60 }}>
            <ResultPaper result={result} degradedReason={degradedReason} onClose={() => setLetterOpen(false)} />
          </div>
        )}

        {/* z=50 Drawer panel */}
        <div style={{
          position: "absolute", top: 0, right: 0, width: 200, height: DH, zIndex: 50,
          transform: drawerOpen && drawerAvailable ? "translateX(0)" : "translateX(100%)",
          transition: drawerOpen && drawerAvailable ? "transform 320ms cubic-bezier(0.22,1,0.36,1)" : "transform 260ms ease-in",
        }}>
          <img src="/assets/mira/drawer/agent-drawer-panel.png" alt="" style={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover" }} draggable={false} />
          <div style={{ position: "absolute", inset: 0, zIndex: 10, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", paddingTop: 48, paddingBottom: 24 }}>
            <button onClick={() => setDrawerOpen(false)} style={{ position: "absolute", top: 12, right: 12, background: "none", border: "1px solid #b8975a44", borderRadius: "50%", width: 22, height: 22, cursor: "pointer", color: "#b8975a", fontSize: 10, display: "flex", alignItems: "center", justifyContent: "center" }}>✕</button>
            {nodes.map((node, i) => <DrawerNode key={node.key} node={node} isLast={i === nodes.length - 1} iconIndex={i + 1} />)}
          </div>
        </div>

      </div>
    </div>
  );
}

type CompactWorkbenchProps = {
  phase: WorkbenchPhase;
  steps: ProgressStep[];
  nodes: AgentNode[];
  result: MirrorResult | null;
  degradedReason: string | null;
  uploadedFile: File | null;
  errorMsg: string | null;
  letterOpen: boolean;
  sealFlashing: boolean;
  isAnalyzing: boolean;
  mirrorFormVisible: boolean;
  onSubmit: (payload: MirrorFormPayload) => void;
  onStartDemo: () => void;
  onSealClick: () => void;
  onCloseLetter: () => void;
  onOpenForm: () => void;
  onFileSelected: (file: File) => void;
};

function CompactWorkbench({
  phase,
  steps,
  nodes,
  result,
  degradedReason,
  uploadedFile,
  errorMsg,
  letterOpen,
  sealFlashing,
  isAnalyzing,
  mirrorFormVisible,
  onSubmit,
  onStartDemo,
  onSealClick,
  onCloseLetter,
  onOpenForm,
  onFileSelected,
}: CompactWorkbenchProps) {
  const ready = phase === "done";
  const dimWorkbench = phase === "form" || phase === "submitting";
  const runningLabel = phase === "polling" ? "分析进行中" : ready ? "档案已生成" : phase === "error" ? "需要重试" : "等待开始";
  const activeNode = nodes.find((node) => node.status === "running") ?? nodes.find((node) => node.status === "done");

  return (
    <div style={{ position: "relative", minHeight: "100vh", overflowX: "hidden", background: "#10170d", color: "#ecd9a7" }}>
      <img
        src="/assets/mira/background/ornate-stage-bg.png"
        alt=""
        style={{ position: "fixed", inset: 0, width: "100%", height: "100%", objectFit: "cover", objectPosition: "center", opacity: 0.92 }}
        draggable={false}
      />
      <div aria-hidden="true" style={{ position: "fixed", inset: 0, background: "linear-gradient(90deg, rgba(8,13,8,0.72), rgba(8,13,8,0.18) 42%, rgba(8,13,8,0.38))" }} />

      <aside style={{ position: "fixed", left: 0, top: 0, bottom: 0, width: 58, zIndex: 30, borderRight: "1px solid rgba(213,178,99,0.24)", background: "rgba(8,15,8,0.62)", boxShadow: "10px 0 28px rgba(0,0,0,0.24)", backdropFilter: "blur(10px)", display: "flex", flexDirection: "column", alignItems: "center", paddingTop: 18, gap: 14 }}>
        <div style={{ width: 32, height: 32, borderRadius: 16, border: "1px solid rgba(226,194,117,0.48)", display: "grid", placeItems: "center", color: "#d7b86f", fontSize: 11, fontWeight: 800, letterSpacing: "0.06em" }}>M</div>
        {[
          { icon: Home, label: "首页", active: false },
          { icon: Compass, label: "工作台", active: true },
          { icon: Archive, label: "档案", active: false },
          { icon: Settings, label: "设置", active: false },
        ].map(({ icon: Icon, label, active }) => (
          <a
            key={label}
            href={active ? "/mirror-studio" : "#"}
            aria-label={label}
            title={label}
            style={{
              width: 38,
              height: 38,
              borderRadius: 12,
              display: "grid",
              placeItems: "center",
              color: active ? "#f0d68d" : "rgba(232,204,136,0.48)",
              background: active ? "rgba(214,177,91,0.16)" : "transparent",
              border: active ? "1px solid rgba(222,184,93,0.36)" : "1px solid transparent",
            }}
          >
            <Icon size={18} strokeWidth={1.7} />
          </a>
        ))}
      </aside>

      <main style={{ position: "relative", zIndex: 10, marginLeft: 58, minHeight: "100vh", padding: "16px 14px 28px" }}>
        <header style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 10, maxWidth: 720, margin: "0 auto 14px" }}>
          <div>
            <div style={{ fontSize: 18, fontWeight: 800, letterSpacing: "0.04em", color: "#f1d78c" }}>MIRA 风格镜</div>
            <div style={{ marginTop: 3, fontSize: 11, color: "rgba(237,216,162,0.64)" }}>上传照片，生成可落地的妆造与穿搭档案</div>
          </div>
          <button
            type="button"
            style={{ height: 34, padding: "0 12px", borderRadius: 17, border: "1px solid rgba(221,186,105,0.34)", background: "rgba(19,30,16,0.5)", color: "#dfc078", display: "inline-flex", alignItems: "center", gap: 7, fontSize: 12, fontWeight: 700, whiteSpace: "nowrap", backdropFilter: "blur(8px)" }}
          >
            <User size={15} strokeWidth={1.8} />
            登录
          </button>
        </header>

        <section style={{ maxWidth: 720, margin: "0 auto", display: "grid", gap: 14 }}>
          <div style={{ border: "1px solid rgba(221,184,97,0.28)", background: "linear-gradient(180deg, rgba(21,37,22,0.78), rgba(9,19,11,0.7))", borderRadius: 16, boxShadow: "0 20px 48px rgba(0,0,0,0.26), inset 0 1px 0 rgba(255,239,184,0.1)", overflow: "hidden" }}>
            <div style={{ minHeight: mirrorFormVisible ? 540 : 330, padding: mirrorFormVisible ? "18px 16px" : "26px 22px", position: "relative" }}>
              <div aria-hidden="true" style={{ position: "absolute", inset: 10, borderRadius: 14, border: "1px solid rgba(236,203,126,0.14)", background: "radial-gradient(circle at 50% 0%, rgba(230,196,119,0.18), transparent 34%), linear-gradient(120deg, transparent, rgba(255,255,236,0.08), transparent 62%)", pointerEvents: "none" }} />
              {mirrorFormVisible ? (
                <div style={{ position: "relative", zIndex: 2 }}>
                  <MirrorDialog onSubmit={onSubmit} disabled={isAnalyzing} initialPhotoFile={uploadedFile} />
                </div>
              ) : (
                <div style={{ position: "relative", zIndex: 2, minHeight: 278, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", textAlign: "center" }}>
                  <div style={{ width: 72, height: 72, borderRadius: 36, display: "grid", placeItems: "center", border: "1px solid rgba(231,195,111,0.42)", background: "rgba(228,196,116,0.08)", color: "#edcf82", boxShadow: "0 0 28px rgba(214,177,91,0.16)" }}>
                    <ImagePlus size={31} strokeWidth={1.55} />
                  </div>
                  <h1 style={{ margin: "18px 0 8px", fontSize: 25, lineHeight: 1.15, color: "#f5df9b", fontWeight: 800, letterSpacing: 0 }}>先把照片交给镜子</h1>
                  <p style={{ margin: 0, maxWidth: 390, color: "rgba(238,218,169,0.68)", fontSize: 13, lineHeight: 1.7 }}>MIRA 会读取面部和偏好信息，拆解出风格方向、相近创作者、妆造步骤和可购买单品。</p>
                  <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "center", gap: 10, marginTop: 22 }}>
                    <CompactFileButton uploadedFile={uploadedFile} disabled={isAnalyzing} onFileSelected={onFileSelected} />
                    <button type="button" onClick={onStartDemo} disabled={isAnalyzing} style={compactPrimaryButton(false, isAnalyzing)}>
                      体验示例
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>

          <div style={{ display: "grid", gap: 12, opacity: dimWorkbench ? 0.55 : 1, transition: "opacity 180ms ease" }}>
            <div style={{ display: "grid", gridTemplateColumns: "minmax(0,1fr) minmax(116px,0.42fr)", gap: 10 }}>
              <label style={{ minHeight: 92, borderRadius: 14, border: "1px solid rgba(217,181,99,0.28)", background: "rgba(241,220,169,0.1)", padding: 14, display: "flex", alignItems: "center", gap: 12, cursor: isAnalyzing ? "default" : "pointer", backdropFilter: "blur(8px)" }}>
                <span style={{ width: 38, height: 38, borderRadius: 12, display: "grid", placeItems: "center", color: "#e0bd72", background: "rgba(221,184,97,0.12)", border: "1px solid rgba(221,184,97,0.24)" }}>
                  <Upload size={20} strokeWidth={1.7} />
                </span>
                <span style={{ minWidth: 0 }}>
                  <span style={{ display: "block", color: "#f0d58c", fontSize: 14, fontWeight: 800, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{uploadedFile ? uploadedFile.name : "上传图片 / 打开图像"}</span>
                  <span style={{ display: "block", marginTop: 4, color: "rgba(237,215,160,0.56)", fontSize: 11, lineHeight: 1.5 }}>JPG、PNG、WEBP，单张不超过 20MB</span>
                </span>
                <input type="file" accept="image/jpeg,image/png,image/webp" disabled={isAnalyzing} style={{ display: "none" }} onChange={(e) => { const file = e.target.files?.[0]; if (file) onFileSelected(file); }} />
              </label>

              <button type="button" onClick={onOpenForm} disabled={isAnalyzing} style={{ minHeight: 92, borderRadius: 14, border: "1px solid rgba(217,181,99,0.28)", background: "rgba(241,220,169,0.1)", color: "#e7c77c", padding: 12, display: "flex", flexDirection: "column", alignItems: "flex-start", justifyContent: "center", gap: 7, cursor: isAnalyzing ? "default" : "pointer", backdropFilter: "blur(8px)" }}>
                <SlidersHorizontal size={20} strokeWidth={1.7} />
                <span style={{ fontSize: 13, fontWeight: 800 }}>偏好</span>
                <span style={{ color: "rgba(237,215,160,0.52)", fontSize: 10 }}>预算 / 场景 / 避雷</span>
              </button>
            </div>

            <div style={{ borderRadius: 16, border: "1px solid rgba(216,180,95,0.3)", background: "linear-gradient(180deg, rgba(20,32,16,0.78), rgba(11,20,9,0.74))", padding: 14, boxShadow: "inset 0 1px 0 rgba(255,239,184,0.08)", backdropFilter: "blur(10px)" }}>
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 12 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 9 }}>
                  <PanelRightOpen size={17} strokeWidth={1.7} color="#daba71" />
                  <span style={{ color: "#f0d58c", fontSize: 14, fontWeight: 800 }}>生成进度</span>
                </div>
                <span style={{ color: phase === "error" ? "#fca5a5" : "#d9b86e", fontSize: 11, fontWeight: 700 }}>{runningLabel}</span>
              </div>
              {errorMsg && <div style={{ marginBottom: 10, borderRadius: 10, border: "1px solid rgba(248,113,113,0.32)", background: "rgba(127,29,29,0.22)", color: "#fecaca", padding: "8px 10px", fontSize: 11 }}>{errorMsg}</div>}
              <div style={{ display: "grid", gap: 8 }}>
                {steps.map((step, index) => <CompactProgressRow key={step.key} step={step} index={index} />)}
              </div>
              {activeNode && (
                <div style={{ marginTop: 12, borderTop: "1px solid rgba(216,180,95,0.18)", paddingTop: 10, display: "flex", justifyContent: "space-between", gap: 10, color: "rgba(235,211,153,0.58)", fontSize: 11 }}>
                  <span>Agent Trace</span>
                  <span style={{ color: "#daba71", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{activeNode.label}</span>
                </div>
              )}
            </div>

            <div style={{ borderRadius: 16, border: ready ? "1px solid rgba(231,190,91,0.5)" : "1px solid rgba(216,180,95,0.24)", background: ready ? "linear-gradient(180deg, rgba(66,44,23,0.46), rgba(17,27,12,0.78))" : "rgba(18,29,14,0.62)", padding: 16, display: "grid", gap: 12, boxShadow: ready ? "0 0 34px rgba(218,172,71,0.14)" : "none" }}>
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12 }}>
                <div>
                  <div style={{ color: "#f0d58c", fontSize: 15, fontWeight: 850 }}>风格档案信封</div>
                  <div style={{ marginTop: 4, color: "rgba(237,215,160,0.56)", fontSize: 11 }}>{ready ? "点击火漆印打开完整报告" : "完成分析后会解锁结果信纸"}</div>
                </div>
                <button type="button" onClick={onSealClick} disabled={!ready || sealFlashing} style={{ width: 82, height: 82, border: "none", background: "transparent", padding: 0, cursor: ready ? "pointer" : "default", opacity: ready ? 1 : 0.42 }}>
                  <img src="/assets/mira/envelope/wax-seal.png" alt="火漆印章" style={{ width: "100%", height: "100%", objectFit: "contain", filter: ready ? "drop-shadow(0 0 18px rgba(224,183,80,0.55))" : "grayscale(1)" }} draggable={false} />
                </button>
              </div>
              <div aria-hidden="true" style={{ height: 76, borderRadius: 12, border: "1px solid rgba(214,177,91,0.2)", background: "linear-gradient(145deg, rgba(236,205,137,0.16), rgba(107,72,38,0.18)), repeating-linear-gradient(135deg, rgba(236,205,137,0.08) 0 1px, transparent 1px 12px)" }} />
            </div>
          </div>
        </section>
      </main>

      {letterOpen && (
        <div style={{ position: "fixed", inset: 0, zIndex: 80, padding: "20px 14px 20px 72px", background: "rgba(5,9,5,0.72)", backdropFilter: "blur(8px)" }}>
          <div style={{ position: "relative", width: "100%", maxWidth: 620, height: "calc(100vh - 40px)", margin: "0 auto" }}>
            <ResultPaper result={result} degradedReason={degradedReason} onClose={onCloseLetter} />
          </div>
          <button type="button" onClick={onCloseLetter} aria-label="关闭结果" style={{ position: "fixed", top: 12, right: 12, width: 34, height: 34, borderRadius: 17, border: "1px solid rgba(226,194,117,0.38)", background: "rgba(18,28,15,0.84)", color: "#e6c77b", display: "grid", placeItems: "center" }}>
            <X size={17} />
          </button>
        </div>
      )}
    </div>
  );
}

function CompactFileButton({
  uploadedFile,
  disabled,
  onFileSelected,
}: {
  uploadedFile: File | null;
  disabled: boolean;
  onFileSelected: (file: File) => void;
}) {
  return (
    <label style={compactPrimaryButton(true, disabled)}>
      <Upload size={16} strokeWidth={1.8} />
      <span>{uploadedFile ? "更换照片" : "上传照片"}</span>
      <input type="file" accept="image/jpeg,image/png,image/webp" disabled={disabled} style={{ display: "none" }} onChange={(e) => { const file = e.target.files?.[0]; if (file) onFileSelected(file); }} />
    </label>
  );
}

function compactPrimaryButton(primary: boolean, disabled: boolean): CSSProperties {
  return {
    minHeight: 38,
    padding: "0 15px",
    borderRadius: 19,
    border: primary ? "1px solid rgba(239,209,132,0.58)" : "1px solid rgba(219,181,95,0.34)",
    background: disabled
      ? "rgba(94,78,42,0.18)"
      : primary
        ? "linear-gradient(180deg, rgba(245,218,148,0.28), rgba(177,128,52,0.24))"
        : "rgba(221,184,97,0.12)",
    color: primary ? "#f6df9d" : "#e0bd72",
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
    fontSize: 13,
    fontWeight: 800,
    cursor: disabled ? "default" : "pointer",
    opacity: disabled ? 0.55 : 1,
    boxShadow: primary ? "inset 0 1px 0 rgba(255,244,201,0.22), 0 10px 24px rgba(0,0,0,0.18)" : "none",
  };
}

function CompactProgressRow({ step, index }: { step: ProgressStep; index: number }) {
  const isRunning = step.status === "running";
  const isDone = step.status === "done";
  const isError = step.status === "error";
  return (
    <div style={{ display: "grid", gridTemplateColumns: "34px minmax(72px,0.5fr) minmax(96px,1fr) 24px", alignItems: "center", gap: 10, minHeight: 38, borderRadius: 11, padding: "5px 8px", background: isRunning ? "rgba(218,184,99,0.12)" : "rgba(231,203,135,0.045)", border: `1px solid ${isRunning ? "rgba(226,190,102,0.3)" : "rgba(226,190,102,0.12)"}` }}>
      <div style={{ width: 28, height: 28, borderRadius: 9, display: "grid", placeItems: "center", border: `1px solid ${isDone || isRunning ? "rgba(222,184,93,0.5)" : "rgba(222,184,93,0.18)"}`, background: "rgba(7,16,8,0.44)" }}>
        <img src={`/assets/mira/progress/icons/icon-${index + 1}.png`} alt="" style={{ width: 17, height: 17, objectFit: "contain", opacity: step.status === "idle" ? 0.38 : 0.92, mixBlendMode: "multiply" }} draggable={false} />
      </div>
      <span style={{ color: isDone ? "#e2c275" : isRunning ? "#f4dc93" : isError ? "#fca5a5" : "rgba(230,203,137,0.48)", fontSize: 12, fontWeight: 800, whiteSpace: "nowrap" }}>{step.label}</span>
      <div style={{ height: 7, borderRadius: 4, background: "rgba(7,16,8,0.56)", boxShadow: "inset 0 1px 2px rgba(0,0,0,0.38)", overflow: "hidden" }}>
        <div style={{ height: "100%", width: `${Math.round(step.progress * 100)}%`, borderRadius: 4, background: isError ? "#f87171" : "linear-gradient(90deg, #b88838, #f1d58a)", transition: "width 420ms ease", boxShadow: isRunning ? "0 0 14px rgba(238,202,103,0.64)" : "none" }} />
      </div>
      <div style={{ width: 22, height: 22, borderRadius: 11, display: "grid", placeItems: "center", border: `1px solid ${isDone ? "#daba71" : isRunning ? "rgba(218,186,113,0.72)" : isError ? "#f87171" : "rgba(218,186,113,0.22)"}`, color: isDone ? "#17220f" : isError ? "#fca5a5" : "#daba71", background: isDone ? "#daba71" : "rgba(7,16,8,0.35)" }}>
        {isDone && <Check size={13} strokeWidth={2.3} />}
        {isRunning && <LoaderCircle size={13} strokeWidth={2} style={{ animation: "spin 1s linear infinite" }} />}
        {isError && <span style={{ fontSize: 12, fontWeight: 900 }}>!</span>}
      </div>
    </div>
  );
}

// ── ProgressRow ─────────────────────────────────────────────────────────────

function ProgressRow({ step, iconIndex, index }: { step: ProgressStep; iconIndex: number; index: number }) {
  const isRunning = step.status === "running";
  const isDone = step.status === "done";
  const isError = step.status === "error";
  const rowTop = index * 41;
  return (
    <div style={{ position: "absolute", left: 0, top: rowTop, right: 0, height: 36, borderRadius: 7, background: isRunning ? "linear-gradient(90deg, rgba(255,227,154,0.18), rgba(255,227,154,0.045), transparent)" : "transparent", boxShadow: isRunning ? "inset 0 0 14px rgba(255,207,91,0.12)" : "none" }}>
      <div style={{ position: "absolute", left: 0, top: 1, width: 36, height: 34, border: `1px solid ${isDone || isRunning ? "#c9a84c99" : isError ? "#f8717144" : "#9f82474d"}`, borderRadius: 5, background: isRunning ? "#c9a84c1f" : "#0d1a0dcc", display: "flex", alignItems: "center", justifyContent: "center", overflow: "hidden", boxShadow: "inset 0 1px 5px rgba(255,231,170,0.08)" }}>
        <img src={`/assets/mira/progress/icons/icon-${iconIndex}.png`} alt="" style={{ width: 21, height: 21, objectFit: "contain", opacity: step.status === "idle" ? 0.42 : 0.9, mixBlendMode: "multiply" }} draggable={false} />
      </div>
      <span style={{ position: "absolute", left: 58, top: 8, width: 84, fontSize: 13, lineHeight: "18px", fontWeight: 600, color: isDone ? "#c9a84c" : isRunning ? "#f0ddb0" : isError ? "#f87171" : "#9f8247a6" }}>{step.label}</span>
      <div style={{ position: "absolute", left: 164, right: 50, top: 14, height: 8, borderRadius: 5, background: "#8065352e", overflow: "hidden", boxShadow: "inset 0 1px 2px rgba(35,20,8,0.38), 0 0 0 1px rgba(159,130,71,0.12)" }}>
        {step.status !== "idle" && (
          <div style={{
            height: "100%", borderRadius: 3,
            width: `${Math.round(step.progress * 100)}%`,
            background: isError ? "#f87171" : "#c9a84c",
            boxShadow: isRunning ? "0 0 12px rgba(255,210,88,0.72)" : "none",
            transition: "width 0.5s ease",
          }} />
        )}
        {isRunning && (
          <span style={{ position: "absolute", left: `${Math.round(step.progress * 100)}%`, top: "50%", width: 8, height: 8, borderRadius: "50%", transform: "translate(-50%, -50%)", background: "radial-gradient(circle, #fff7cf 0 22%, #ffd45f 42%, transparent 72%)", boxShadow: "0 0 14px rgba(255,214,92,0.85)" }} />
        )}
      </div>
      <div style={{ position: "absolute", right: 1, top: 7, width: 22, height: 22, borderRadius: "50%", border: `1px solid ${isDone ? "#c9a84c" : isRunning ? "#c9a84c99" : isError ? "#f87171" : "#9f82475c"}`, background: isDone ? "#c9a84c24" : "rgba(13,26,13,0.26)", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 9, color: isDone ? "#c9a84c" : "#f87171" }}>
        {isDone && "✓"}
        {isError && "!"}
        {isRunning && <div style={{ width: 6, height: 6, borderRadius: "50%", background: "#c9a84c" }} />}
      </div>
    </div>
  );
}

// ── DrawerNode ──────────────────────────────────────────────────────────────

function DrawerNode({ node, isLast, iconIndex }: { node: AgentNode; isLast: boolean; iconIndex: number }) {
  const isDone = node.status === "done";
  const isRunning = node.status === "running";
  const isError = node.status === "error";
  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center" }}>
      <div style={{ width: 44, height: 44, borderRadius: "50%", border: `2px solid ${isDone || isRunning ? "#c9a84c" : isError ? "#f87171" : "#c9a84c33"}`, background: "#0d1a0d", display: "flex", alignItems: "center", justifyContent: "center", position: "relative" }}>
        <img src={`/assets/mira/progress/icons/icon-${iconIndex}.png`} alt={node.label} style={{ width: 24, height: 24, objectFit: "contain", opacity: node.status === "idle" ? 0.3 : 0.85, mixBlendMode: "multiply" }} draggable={false} />
        {isDone && <span style={{ position: "absolute", top: -4, right: -4, width: 14, height: 14, borderRadius: "50%", background: "#c9a84c", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 8, color: "#0d1a0d", fontWeight: "bold" }}>✓</span>}
        {isError && <span style={{ position: "absolute", top: -4, right: -4, width: 14, height: 14, borderRadius: "50%", background: "#f87171", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 8, color: "#fff", fontWeight: "bold" }}>!</span>}
      </div>
      <div style={{ marginTop: 4, textAlign: "center" }}>
        <div style={{ fontSize: 9, fontWeight: 500, color: isDone || isRunning ? "#c9a84c" : isError ? "#f87171" : "#c9a84c44", maxWidth: 60 }}>{node.label}</div>
        {node.detail && <div style={{ fontSize: 8, color: "#c9a84c66", maxWidth: 64, marginTop: 2, lineHeight: 1.3, wordBreak: "break-all" }}>{node.detail.slice(0, 30)}</div>}
        {node.elapsed_ms !== undefined && isDone && <div style={{ fontSize: 8, color: "#c9a84c44", marginTop: 1 }}>{(node.elapsed_ms / 1000).toFixed(1)}s</div>}
      </div>
      {!isLast && <div style={{ width: 1, height: 20, marginTop: 4, background: isDone ? "#c9a84c66" : "#c9a84c22" }} />}
    </div>
  );
}
