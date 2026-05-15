"use client";

import { useState } from "react";
import Image from "next/image";
import type { MirrorResult, MirrorCreatorMatch } from "@/lib/types";

// ── WaxSealButton ──────────────────────────────────────────────────────────

export function WaxSealButton({
  ready,
  onClick,
}: {
  ready: boolean;
  onClick: () => void;
}) {
  const [flashing, setFlashing] = useState(false);

  function handleClick() {
    if (!ready || flashing) return;
    setFlashing(true);
  }

  function handleAnimationEnd() {
    setFlashing(false);
    onClick();
  }

  return (
    <button
      type="button"
      disabled={!ready}
      onClick={handleClick}
      aria-label="打开风格档案"
      className={`relative w-28 h-28 focus-visible:outline-2 focus-visible:outline-[var(--color-gold)]
        ${ready ? "cursor-pointer" : "cursor-not-allowed opacity-60"}
        ${ready && !flashing ? "hover:scale-105 transition-transform duration-200" : ""}
      `}
    >
      <Image
        src="/assets/mira/envelope/wax-seal.png"
        alt="火漆印章"
        fill
        className={`object-contain select-none
          ${flashing ? "animate-wax-flash" : ""}
          ${ready ? "drop-shadow-[0_0_12px_var(--color-gold-glow)]" : ""}
        `}
        onAnimationEnd={flashing ? handleAnimationEnd : undefined}
        draggable={false}
      />
      {/* Pulse ring when ready */}
      {ready && !flashing && (
        <span className="absolute inset-0 rounded-full animate-node-pulse pointer-events-none" />
      )}
    </button>
  );
}

// ── ResultEnvelope ─────────────────────────────────────────────────────────

export function ResultEnvelope({
  ready,
  onOpen,
}: {
  ready: boolean;
  onOpen: () => void;
}) {
  const [opening, setOpening] = useState(false);

  function handleSealClick() {
    if (!ready || opening) return;
    setOpening(true);
  }

  function handleEnvelopeAnimEnd() {
    onOpen();
  }

  return (
    <div className="relative w-full h-full flex flex-col items-center justify-center">
      {/* Envelope image — fills available height, contains aspect ratio */}
      <div
        className={`relative w-full h-full ${opening ? "animate-envelope-open" : ""}`}
        onAnimationEnd={opening ? handleEnvelopeAnimEnd : undefined}
      >
        <Image
          src="/assets/mira/envelope/envelope-closed.png"
          alt="信封"
          fill
          className="object-contain select-none"
          draggable={false}
        />
      </div>

      {/* Wax seal overlaid at bottom-center of envelope */}
      <div className="absolute bottom-[12%] left-1/2 -translate-x-1/2">
        <WaxSealButton ready={ready} onClick={handleSealClick} />
      </div>

      {!ready && (
        <p className="absolute bottom-[4%] left-0 right-0 text-[10px] text-[var(--color-gold-dim)]/60 text-center">
          分析完成后可打开
        </p>
      )}
    </div>
  );
}

// ── CreatorMatchCard ───────────────────────────────────────────────────────

function CreatorMatchCard({ creator }: { creator: MirrorCreatorMatch }) {
  const tags = creator.match_reasons.slice(0, 3);
  return (
    <div className="relative flex items-center gap-3 p-3 min-h-[56px]">
      <Image
        src="/assets/mira/envelope/creator-card-frame.png"
        alt=""
        fill
        className="object-fill pointer-events-none select-none"
        draggable={false}
      />
      <div className="relative z-10 w-10 h-10 rounded-full bg-[var(--color-mira-green)] border border-[var(--color-gold-dim)]/40 flex items-center justify-center text-[var(--color-gold)] text-sm font-bold shrink-0">
        {creator.name[0]}
      </div>
      <div className="relative z-10 flex-1 min-w-0">
        <div className="flex items-baseline gap-2">
          <span className="text-[var(--color-parchment)] text-sm font-medium truncate">{creator.name}</span>
          <span className="text-[10px] text-[var(--color-gold-dim)]">{creator.platform}</span>
        </div>
        <div className="flex flex-wrap gap-1 mt-1">
          {tags.map((tag) => (
            <span key={tag} className="text-[10px] px-1.5 py-0.5 rounded-full border border-[var(--color-gold-dim)]/30 text-[var(--color-gold-dim)]">
              {tag}
            </span>
          ))}
        </div>
      </div>
      <div className="relative z-10 text-right shrink-0">
        <div className="text-[var(--color-gold)] text-sm font-bold">{Math.round(creator.final_score * 100)}%</div>
        <div className="text-[10px] text-[var(--color-gold-dim)]">匹配</div>
      </div>
    </div>
  );
}

// ── ResultPaper ────────────────────────────────────────────────────────────

export function ResultPaper({
  result,
  degradedReason,
  onClose,
}: {
  result: MirrorResult | null;
  degradedReason?: string | null;
  onClose: () => void;
}) {
  const [saved, setSaved] = useState(false);

  function handleSave() {
    if (!result) return;
    try {
      localStorage.setItem("mira-demo-profile", JSON.stringify(result));
    } catch {
      // localStorage can be unavailable in private contexts; keep the UI path usable.
    }
    setSaved(true);
  }

  return (
    <div className="relative w-full h-full animate-paper-unfold">
      {/* Paper background */}
      <Image
        src="/assets/mira/envelope/paper-open-clean.png"
        alt="信纸"
        fill
        className="object-fill select-none"
        draggable={false}
      />

      {/* Close button */}
      <button
        type="button"
        onClick={onClose}
        aria-label="关闭"
        className="absolute top-3 right-3 z-20 w-7 h-7 flex items-center justify-center
          rounded-full border border-[var(--color-gold-dim)]/40 text-[var(--color-gold-dim)]
          hover:border-[var(--color-gold)] hover:text-[var(--color-gold)] transition-colors
          focus-visible:outline-2 focus-visible:outline-[var(--color-gold)]"
      >
        ✕
      </button>

      {/* Content */}
      <div className="absolute inset-0 z-10 overflow-y-auto p-6 pt-8">
        {result ? (
          <div className="space-y-5">
            {/* Style summary */}
            {result.style_verdict?.summary && (
              <section>
                <h3 className="text-[var(--color-gold)] text-xs tracking-widest uppercase mb-2">
                  风格方向
                </h3>
                <p className="text-[var(--color-mira-green-deep)] text-sm leading-relaxed">
                  {result.style_verdict.summary}
                </p>
                {result.style_verdict.keywords.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {result.style_verdict.keywords.map((keyword) => (
                      <span key={keyword} className="rounded-full border border-[var(--color-gold-dim)]/35 bg-[var(--color-gold)]/10 px-2 py-0.5 text-[10px] font-medium text-[var(--color-mira-green-deep)]/80">
                        {keyword}
                      </span>
                    ))}
                  </div>
                )}
              </section>
            )}

            {result.outfit_blueprint && (
              <section>
                <h3 className="text-[var(--color-gold)] text-xs tracking-widest uppercase mb-2">
                  穿搭蓝图
                </h3>
                <div className="grid grid-cols-2 gap-2 text-xs text-[var(--color-mira-green-deep)]">
                  <div>
                    <div className="mb-1 font-semibold text-[var(--color-mira-green-deep)]/80">颜色</div>
                    <p className="leading-relaxed text-[var(--color-mira-green-deep)]/72">{result.outfit_blueprint.colors.join(" / ")}</p>
                  </div>
                  <div>
                    <div className="mb-1 font-semibold text-[var(--color-mira-green-deep)]/80">版型</div>
                    <p className="leading-relaxed text-[var(--color-mira-green-deep)]/72">{result.outfit_blueprint.silhouette.join(" / ")}</p>
                  </div>
                </div>
              </section>
            )}

            {/* Creator matches */}
            {result.creator_matches && result.creator_matches.length > 0 && (
              <section>
                <h3 className="text-[var(--color-gold)] text-xs tracking-widest uppercase mb-2">
                  相近创作者
                </h3>
                <div className="space-y-2">
                  {result.creator_matches.slice(0, 3).map((c) => (
                    <CreatorMatchCard key={c.name} creator={c} />
                  ))}
                </div>
              </section>
            )}

            {/* Product recommendations */}
            {result.product_recommendations && result.product_recommendations.length > 0 && (
              <section>
                <h3 className="text-[var(--color-gold)] text-xs tracking-widest uppercase mb-2">
                  推荐单品
                </h3>
                <div className="space-y-1.5">
                  {result.product_recommendations.slice(0, 4).map((p) => (
                    <div key={p.name} className="flex items-start gap-2 text-xs">
                      <span className="text-[var(--color-gold-dim)] shrink-0 mt-0.5">◆</span>
                      <div>
                        <span className="text-[var(--color-mira-green-deep)] font-medium">{p.name}</span>
                        {p.why_fit && (
                          <span className="text-[var(--color-mira-green-deep)]/70 ml-1">— {p.why_fit}</span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {result.beauty_playbooks && result.beauty_playbooks.length > 0 && (
              <section>
                <h3 className="text-[var(--color-gold)] text-xs tracking-widest uppercase mb-2">
                  上手步骤
                </h3>
                <div className="space-y-2">
                  {result.beauty_playbooks[0].steps.slice(0, 4).map((step) => (
                    <div key={step.order} className="flex gap-2 text-xs leading-relaxed text-[var(--color-mira-green-deep)]">
                      <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border border-[var(--color-gold-dim)]/35 text-[10px] font-semibold text-[var(--color-gold-dim)]">
                        {step.order}
                      </span>
                      <span>
                        {step.instruction}
                        {step.tip && <span className="text-[var(--color-mira-green-deep)]/62"> {step.tip}</span>}
                      </span>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {result.safety_warnings.length > 0 && (
              <p className="rounded-md border border-[var(--color-gold-dim)]/24 bg-[var(--color-gold)]/8 px-3 py-2 text-[11px] leading-relaxed text-[var(--color-mira-green-deep)]/62">
                {result.safety_warnings[0]}
              </p>
            )}

            {degradedReason && (
              <div className="rounded-md border border-amber-400/30 bg-amber-50/60 px-3 py-2 text-[11px] leading-relaxed text-amber-800/80">
                <span className="font-medium">⚠ 部分降级：</span>{degradedReason}
              </div>
            )}

            {/* Actions */}
            <div className="flex gap-2 pt-2">
              <button
                type="button"
                onClick={() => navigator.clipboard?.writeText(JSON.stringify(result, null, 2))}
                className="flex-1 py-1.5 text-xs rounded border border-[var(--color-gold-dim)]/40
                  text-[var(--color-gold-dim)] hover:border-[var(--color-gold-dim)] transition-colors"
              >
                复制档案
              </button>
              <button
                type="button"
                onClick={handleSave}
                className="flex-1 py-1.5 text-xs rounded border border-[var(--color-gold)]/50
                  bg-[var(--color-gold)]/10 text-[var(--color-gold)]
                  hover:bg-[var(--color-gold)]/20 transition-colors"
              >
                {saved ? "已存入" : "存入档案室"}
              </button>
            </div>
          </div>
        ) : (
          <div className="flex items-center justify-center h-full">
            <p className="text-[var(--color-mira-green-deep)]/60 text-sm">加载中…</p>
          </div>
        )}
      </div>
    </div>
  );
}
