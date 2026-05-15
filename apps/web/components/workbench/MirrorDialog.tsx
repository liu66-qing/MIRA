"use client";

import { useEffect, useRef, useState } from "react";
import Image from "next/image";

// ── Types ──────────────────────────────────────────────────────────────────

type MirrorStep =
  | "photo"
  | "scene"
  | "budget"
  | "skin"
  | "skill"
  | "style"
  | "avoid"
  | "change"
  | "confirm";

export interface MirrorFormPayload {
  photo_file: File | null;
  photo_source: "upload" | "camera";
  scene_goals: string[];
  scene_note: string;
  budget_preference: string;
  budget_range: string;
  budget_note: string;
  skin_type: string;
  skin_concerns: string[];
  skin_note: string;
  makeup_skill_level: string;
  makeup_skill_note: string;
  style_preferences: string[];
  style_note: string;
  avoid_list: string[];
  avoid_note: string;
  change_level: number;
  change_note: string;
}

const STEPS: MirrorStep[] = [
  "photo", "scene", "budget", "skin", "skill", "style", "avoid", "change", "confirm",
];

const STEP_LABELS: Record<MirrorStep, string> = {
  photo: "照片", scene: "场景", budget: "预算", skin: "肤质",
  skill: "熟练度", style: "风格", avoid: "避雷", change: "改变", confirm: "确认",
};

const defaultPayload: MirrorFormPayload = {
  photo_file: null, photo_source: "upload",
  scene_goals: [], scene_note: "",
  budget_preference: "", budget_range: "", budget_note: "",
  skin_type: "", skin_concerns: [], skin_note: "",
  makeup_skill_level: "", makeup_skill_note: "",
  style_preferences: [], style_note: "",
  avoid_list: [], avoid_note: "",
  change_level: 3, change_note: "",
};

// ── Sub-components ─────────────────────────────────────────────────────────

function NpcPrompt({ text }: { text: string }) {
  return (
    <div className="mb-5 text-center">
      <span className="text-[10px] tracking-[0.24em] text-[var(--color-gold)]/80 uppercase mb-2 block">
        MIRA
      </span>
      <p className="text-[var(--color-parchment)] text-[15px] leading-relaxed font-semibold">
        {text}
      </p>
    </div>
  );
}

function Chips({
  options, selected, multi = false, max,
  onToggle,
}: {
  options: string[];
  selected: string[];
  multi?: boolean;
  max?: number;
  onToggle: (v: string) => void;
}) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {options.map((opt) => {
        const active = selected.includes(opt);
        return (
          <button
            key={opt}
            type="button"
            onClick={() => {
              if (!active && multi && max && selected.length >= max) return;
              onToggle(opt);
            }}
            className={`chip ${active ? "chip-active" : ""}`}
          >
            {opt}
          </button>
        );
      })}
    </div>
  );
}

function CustomInput({
  placeholder, value, onChange,
}: {
  placeholder: string;
  value: string;
  onChange: (v: string) => void;
}) {
  return (
    <textarea
      rows={2}
      placeholder={placeholder}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="w-full mt-3 rounded-md border border-[var(--color-gold-dim)]/30
        bg-[var(--color-mira-green-deep)]/60 text-[var(--color-parchment)]
        text-xs px-3 py-2 resize-none placeholder:text-[var(--color-gold-dim)]/50
        focus:outline-none focus:border-[var(--color-gold-dim)]"
    />
  );
}

// ── Step renderers ─────────────────────────────────────────────────────────

function StepPhoto({
  payload, update,
}: {
  payload: MirrorFormPayload;
  update: (p: Partial<MirrorFormPayload>) => void;
}) {
  const fileRef = useRef<HTMLInputElement>(null);
  const previewUrl = payload.photo_file ? URL.createObjectURL(payload.photo_file) : null;

  function handleFile(file: File) {
    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) return;
    if (file.size > 20 * 1024 * 1024) return;
    update({ photo_file: file, photo_source: "upload" });
  }

  return (
    <div className="animate-step-in flex min-h-[310px] flex-col justify-center">
      <NpcPrompt text="先给我一张照片，我来看看你的风格线索。" />
      {previewUrl ? (
        <div className="flex flex-col items-center gap-2">
          <img src={previewUrl} alt="preview" className="w-24 h-24 object-cover rounded-full border-2 border-[var(--color-gold-dim)]" />
          <div className="flex gap-2">
            <button type="button" className="chip chip-active text-xs" onClick={() => update({ photo_file: null })}>重选</button>
          </div>
        </div>
      ) : (
        <div className="flex flex-col gap-2">
          <button
            type="button"
            onClick={() => fileRef.current?.click()}
            className="inline-flex w-full items-center justify-center rounded-full border border-[var(--color-gold)]/70 bg-[var(--color-gold)]/20 px-4 py-3 text-sm font-semibold text-[var(--color-parchment)] shadow-[0_0_18px_rgba(201,168,76,0.18),inset_0_1px_0_rgba(255,244,204,0.18)] transition hover:bg-[var(--color-gold)]/28 focus-visible:outline-2 focus-visible:outline-[var(--color-gold)]"
          >
            上传照片
          </button>
          <input
            ref={fileRef}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            className="hidden"
            onChange={(e) => e.target.files?.[0] && handleFile(e.target.files[0])}
          />
          <p className="text-[10px] text-[var(--color-gold-dim)]/60 text-center">
            建议正脸、自然光、无遮挡。照片仅用于本次分析。
          </p>
        </div>
      )}
    </div>
  );
}

function StepScene({ payload, update }: { payload: MirrorFormPayload; update: (p: Partial<MirrorFormPayload>) => void }) {
  const opts = ["通勤", "面试", "约会", "拍照", "校园", "聚会", "旅行", "正式场合", "想换风格", "随便看看"];
  return (
    <div className="animate-step-in">
      <NpcPrompt text="这次你想先解决哪个场景里的风格问题？" />
      <Chips options={opts} selected={payload.scene_goals} multi max={3}
        onToggle={(v) => update({ scene_goals: payload.scene_goals.includes(v) ? payload.scene_goals.filter(x => x !== v) : [...payload.scene_goals, v] })} />
      <CustomInput placeholder="也可以写具体场景" value={payload.scene_note} onChange={(v) => update({ scene_note: v })} />
    </div>
  );
}

function StepBudget({ payload, update }: { payload: MirrorFormPayload; update: (p: Partial<MirrorFormPayload>) => void }) {
  const attitudes = ["先用现有单品", "平价优先", "学生党", "性价比", "可少量专柜", "不限预算"];
  const ranges = ["100 内", "100-300", "300-600", "600+"];
  return (
    <div className="animate-step-in">
      <NpcPrompt text="预算怎么控制？我会按这个范围推荐。" />
      <Chips options={attitudes} selected={payload.budget_preference ? [payload.budget_preference] : []}
        onToggle={(v) => update({ budget_preference: payload.budget_preference === v ? "" : v })} />
      <div className="mt-2">
        <Chips options={ranges} selected={payload.budget_range ? [payload.budget_range] : []}
          onToggle={(v) => update({ budget_range: payload.budget_range === v ? "" : v })} />
      </div>
      <CustomInput placeholder="例如：总预算 500，底妆别太贵" value={payload.budget_note} onChange={(v) => update({ budget_note: v })} />
    </div>
  );
}

function StepSkin({ payload, update }: { payload: MirrorFormPayload; update: (p: Partial<MirrorFormPayload>) => void }) {
  const types = ["干皮", "油皮", "混干", "混油", "敏感", "不确定"];
  const concerns = ["卡粉", "出油", "脱妆", "泛红", "闭口", "暗沉", "遮瑕", "妆感重"];
  return (
    <div className="animate-step-in">
      <NpcPrompt text="你的皮肤和底妆最常遇到什么问题？" />
      <Chips options={types} selected={payload.skin_type ? [payload.skin_type] : []}
        onToggle={(v) => update({ skin_type: payload.skin_type === v ? "" : v })} />
      <div className="mt-2">
        <Chips options={concerns} selected={payload.skin_concerns} multi max={4}
          onToggle={(v) => update({ skin_concerns: payload.skin_concerns.includes(v) ? payload.skin_concerns.filter(x => x !== v) : [...payload.skin_concerns, v] })} />
      </div>
      <CustomInput placeholder="例如：T 区油、脸颊干、容易泛红" value={payload.skin_note} onChange={(v) => update({ skin_note: v })} />
    </div>
  );
}

function StepSkill({ payload, update }: { payload: MirrorFormPayload; update: (p: Partial<MirrorFormPayload>) => void }) {
  const opts = ["新手", "只会底妆", "日常妆 OK", "眼妆不熟", "会完整妆", "想进阶"];
  return (
    <div className="animate-step-in">
      <NpcPrompt text="你的化妆熟练度到哪一步？" />
      <Chips options={opts} selected={payload.makeup_skill_level ? [payload.makeup_skill_level] : []}
        onToggle={(v) => update({ makeup_skill_level: payload.makeup_skill_level === v ? "" : v })} />
      <CustomInput placeholder="例如：会化但总觉得不适合自己" value={payload.makeup_skill_note} onChange={(v) => update({ makeup_skill_note: v })} />
    </div>
  );
}

function StepStyle({ payload, update }: { payload: MirrorFormPayload; update: (p: Partial<MirrorFormPayload>) => void }) {
  const primary = ["清透", "伪素颜", "妈生感", "温柔", "干净通勤", "松弛感", "气血感", "精致自然"];
  const direction = ["复古港风", "法式复古", "高智感", "Clean Fit", "新中式", "老钱风", "甜酷", "明艳"];
  const all = [...primary, ...direction];
  return (
    <div className="animate-step-in">
      <NpcPrompt text="选几个你想靠近的感觉。" />
      <Chips options={all} selected={payload.style_preferences} multi max={5}
        onToggle={(v) => update({ style_preferences: payload.style_preferences.includes(v) ? payload.style_preferences.filter(x => x !== v) : [...payload.style_preferences, v] })} />
      <CustomInput placeholder="也可以写博主、电影角色或照片氛围" value={payload.style_note} onChange={(v) => update({ style_note: v })} />
    </div>
  );
}

function StepAvoid({ payload, update }: { payload: MirrorFormPayload; update: (p: Partial<MirrorFormPayload>) => void }) {
  const opts = ["太甜", "太幼态", "太成熟", "网红感", "浓妆", "欧美感", "粉色系", "大红唇", "烟熏妆", "过度修容", "太复杂", "太贵"];
  return (
    <div className="animate-step-in">
      <NpcPrompt text="有哪些感觉你明确不想要？" />
      <Chips options={opts} selected={payload.avoid_list} multi
        onToggle={(v) => update({ avoid_list: payload.avoid_list.includes(v) ? payload.avoid_list.filter(x => x !== v) : [...payload.avoid_list, v] })} />
      <CustomInput placeholder="例如：不要假睫毛、不要用力过猛" value={payload.avoid_note} onChange={(v) => update({ avoid_note: v })} />
    </div>
  );
}

function StepChange({ payload, update }: { payload: MirrorFormPayload; update: (p: Partial<MirrorFormPayload>) => void }) {
  const shortcuts = ["轻微调整", "日常升级", "明显转变", "大胆尝试"];
  const levelMap: Record<string, number> = { "轻微调整": 1, "日常升级": 3, "明显转变": 4, "大胆尝试": 5 };
  const reverseMap: Record<number, string> = { 1: "轻微调整", 3: "日常升级", 4: "明显转变", 5: "大胆尝试" };
  return (
    <div className="animate-step-in">
      <NpcPrompt text="这次想改变多少？" />
      <div className="flex items-center gap-3 mb-3">
        <span className="text-[10px] text-[var(--color-gold-dim)]">保留原本</span>
        <input
          type="range" min={1} max={5} step={1}
          value={payload.change_level}
          onChange={(e) => update({ change_level: Number(e.target.value) })}
          className="flex-1 accent-[var(--color-gold)]"
        />
        <span className="text-[10px] text-[var(--color-gold-dim)]">大胆尝试</span>
      </div>
      <div className="text-center text-xs text-[var(--color-gold)] mb-3">
        {payload.change_level} / 5 — {reverseMap[payload.change_level] ?? "日常升级"}
      </div>
      <Chips options={shortcuts} selected={reverseMap[payload.change_level] ? [reverseMap[payload.change_level]] : []}
        onToggle={(v) => update({ change_level: levelMap[v] ?? 3 })} />
      <CustomInput placeholder="例如：想更有气场，但不要太成熟" value={payload.change_note} onChange={(v) => update({ change_note: v })} />
    </div>
  );
}

function StepConfirm({ payload, onSubmit }: { payload: MirrorFormPayload; onSubmit: () => void }) {
  const rows = [
    ["场景", payload.scene_goals.join(" / ") || "—"],
    ["预算", [payload.budget_preference, payload.budget_range].filter(Boolean).join("，") || "—"],
    ["肤质", [payload.skin_type, payload.skin_concerns.join("、")].filter(Boolean).join("，") || "—"],
    ["熟练度", payload.makeup_skill_level || "—"],
    ["想靠近", payload.style_preferences.join("、") || "—"],
    ["避开", payload.avoid_list.join("、") || "—"],
    ["改变程度", `${payload.change_level} / 5`],
  ];
  return (
    <div className="animate-step-in">
      <NpcPrompt text="好，我知道你的方向了。接下来我会分析照片，寻找相近创作者，并生成妆容、穿搭和风格路径。" />
      <div className="space-y-1.5 mb-4">
        {rows.map(([label, val]) => (
          <div key={label} className="flex gap-2 text-xs">
            <span className="text-[var(--color-gold-dim)] w-14 shrink-0">{label}</span>
            <span className="text-[var(--color-parchment)]/80 leading-relaxed">{val}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

// ── Main component ─────────────────────────────────────────────────────────

export function MirrorDialog({
  onSubmit,
  disabled = false,
  initialPhotoFile = null,
}: {
  onSubmit: (payload: MirrorFormPayload) => void;
  disabled?: boolean;
  initialPhotoFile?: File | null;
}) {
  const [stepIndex, setStepIndex] = useState(0);
  const [payload, setPayload] = useState<MirrorFormPayload>(defaultPayload);

  useEffect(() => {
    if (!initialPhotoFile) return;
    setPayload((p) => p.photo_file === initialPhotoFile ? p : {
      ...p,
      photo_file: initialPhotoFile,
      photo_source: "upload",
    });
  }, [initialPhotoFile]);

  const step = STEPS[stepIndex];
  const isFirst = stepIndex === 0;
  const isLast = step === "confirm";

  function update(partial: Partial<MirrorFormPayload>) {
    setPayload((p) => ({ ...p, ...partial }));
  }

  function canAdvance(): boolean {
    if (step === "photo") return payload.photo_file !== null;
    if (step === "scene") return payload.scene_goals.length > 0;
    return true;
  }

  function handleNext() {
    if (isLast) { onSubmit(payload); return; }
    setStepIndex((i) => i + 1);
  }

  function handleBack() {
    setStepIndex((i) => Math.max(0, i - 1));
  }

  return (
    <div
      className="relative flex flex-col h-full text-[var(--color-parchment)]"
      style={{ textShadow: "0 1px 10px rgba(0,0,0,0.52)" }}
    >
      {/* Progress dots */}
      <div className="flex justify-center gap-1.5 mb-4 flex-shrink-0">
        {STEPS.slice(0, -1).map((s, i) => (
          <div
            key={s}
            title={STEP_LABELS[s]}
            className={`h-1.5 rounded-full transition-all duration-300 shadow-[0_0_8px_rgba(201,168,76,0.18)] ${
              i < stepIndex
                ? "bg-[var(--color-gold)] w-4"
                : i === stepIndex
                ? "bg-[var(--color-gold)] w-7"
                : "bg-[var(--color-gold-dim)]/30 w-2"
            }`}
          />
        ))}
      </div>

      {/* Step counter */}
      <div className="text-[10px] text-[var(--color-gold)]/75 text-center mb-4 flex-shrink-0 tracking-[0.18em]">
        {stepIndex + 1} / {STEPS.length}
      </div>

      {/* Step content */}
      <div className="flex-1 overflow-y-auto min-h-0 pr-1 scrollbar-thin">
        {step === "photo"   && <StepPhoto payload={payload} update={update} />}
        {step === "scene"   && <StepScene payload={payload} update={update} />}
        {step === "budget"  && <StepBudget payload={payload} update={update} />}
        {step === "skin"    && <StepSkin payload={payload} update={update} />}
        {step === "skill"   && <StepSkill payload={payload} update={update} />}
        {step === "style"   && <StepStyle payload={payload} update={update} />}
        {step === "avoid"   && <StepAvoid payload={payload} update={update} />}
        {step === "change"  && <StepChange payload={payload} update={update} />}
        {step === "confirm" && <StepConfirm payload={payload} onSubmit={() => onSubmit(payload)} />}
      </div>

      {/* Actions */}
      <div className="flex gap-2 mt-5 flex-shrink-0">
        {!isFirst && (
          <button
            type="button"
            onClick={handleBack}
            className="flex-1 py-2.5 text-xs rounded-full border border-[var(--color-gold-dim)]/45
              text-[var(--color-gold-dim)] hover:border-[var(--color-gold-dim)]
              transition-colors focus-visible:outline-2 focus-visible:outline-[var(--color-gold)]"
          >
            上一步
          </button>
        )}
        <button
          type="button"
          onClick={handleNext}
          disabled={!canAdvance() || disabled}
          className="flex-1 py-2.5 text-xs rounded-full border border-[var(--color-gold)]/70
            bg-[var(--color-gold)]/18 text-[var(--color-parchment)]
            shadow-[0_0_16px_rgba(201,168,76,0.16),inset_0_1px_0_rgba(255,244,204,0.14)]
            hover:bg-[var(--color-gold)]/26 disabled:opacity-45 disabled:cursor-not-allowed
            transition-colors focus-visible:outline-2 focus-visible:outline-[var(--color-gold)]"
        >
          {isLast ? (disabled ? "分析中…" : "开始分析") : "下一步"}
        </button>
      </div>
    </div>
  );
}
