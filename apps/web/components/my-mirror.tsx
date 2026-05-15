"use client";

import { useEffect, useState } from "react";
import {
  BookOpen,
  Brain,
  Clock,
  Heart,
  Loader2,
  RefreshCcw,
  Sparkles,
  User,
  XCircle,
} from "lucide-react";
import { getProfile } from "@/lib/api";
import type { ProfileResponse } from "@/lib/types";

const STORAGE_KEY = "mira_user_id";

function getUserId(): string {
  if (typeof window === "undefined") return "";
  let id = localStorage.getItem(STORAGE_KEY);
  if (!id) {
    id = `user_${Math.random().toString(36).slice(2, 14)}`;
    localStorage.setItem(STORAGE_KEY, id);
  }
  return id;
}

const scenarioLabel: Record<string, string> = {
  daily_work: "日常通勤",
  interview: "面试/见客户",
  date: "约会拍照",
  travel: "旅行出游",
  formal: "正式场合",
  school: "校园",
  other: "其他",
};

const skinLabel: Record<string, string> = {
  dry: "干皮",
  oily: "油皮",
  combination: "混合皮",
  sensitive: "敏感皮",
  normal: "中性皮",
};

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString("zh-CN", {
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

export function MyMirrorPage() {
  const [userId, setUserId] = useState<string>("");
  const [profile, setProfile] = useState<ProfileResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notFound, setNotFound] = useState(false);

  useEffect(() => {
    const id = getUserId();
    setUserId(id);
    loadProfile(id);
  }, []);

  async function loadProfile(id: string) {
    if (!id) return;
    setLoading(true);
    setError(null);
    setNotFound(false);
    try {
      const data = await getProfile(id);
      setProfile(data);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "加载失败";
      if (msg.includes("404") || msg.includes("not found")) {
        setNotFound(true);
      } else {
        setError(msg);
      }
    } finally {
      setLoading(false);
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

      <div className="relative z-10 mx-auto max-w-4xl px-4 py-8 lg:px-7">
        {/* Header */}
        <header className="glass mb-6 p-5">
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="flex size-10 items-center justify-center rounded-md bg-primary/15 text-primary">
                <User className="size-5" aria-hidden />
              </div>
              <div>
                <h1 className="text-xl font-semibold leading-none tracking-tight">My Mirror</h1>
                <p className="mt-1 text-xs text-muted">你的风格记忆与历史档案</p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <a
                href="/mirror-studio"
                className="btn-primary text-sm"
              >
                <Sparkles className="size-4" aria-hidden />
                新建分析
              </a>
              <button
                className="btn-ghost px-3"
                onClick={() => loadProfile(userId)}
                disabled={loading}
                aria-label="刷新"
              >
                <RefreshCcw className={`size-4 ${loading ? "animate-spin" : ""}`} aria-hidden />
              </button>
            </div>
          </div>
          <p className="mt-3 text-xs text-muted-deep">
            用户 ID: <span className="font-mono">{userId || "加载中…"}</span>
          </p>
        </header>

        {/* Loading */}
        {loading && (
          <div className="glass flex items-center justify-center gap-3 p-12">
            <Loader2 className="size-5 animate-spin text-primary" aria-hidden />
            <span className="text-sm text-muted">加载档案中…</span>
          </div>
        )}

        {/* Error */}
        {error && !loading && (
          <div className="glass flex items-center gap-3 p-5 text-danger">
            <XCircle className="size-5 shrink-0" aria-hidden />
            <span className="text-sm">{error}</span>
          </div>
        )}

        {/* Not found */}
        {notFound && !loading && (
          <div className="glass border-dashed p-12 text-center">
            <div className="mx-auto mb-4 flex size-14 items-center justify-center rounded-full bg-bg-strong">
              <Brain className="size-6 text-muted" aria-hidden />
            </div>
            <h2 className="text-lg font-semibold">还没有风格档案</h2>
            <p className="mx-auto mt-2 max-w-sm text-sm leading-6 text-muted">
              完成第一次 MIRA 分析后，你的风格偏好、历史记录和收藏博主会自动保存在这里。
            </p>
            <a href="/mirror-studio" className="btn-primary mt-5 inline-flex">
              <Sparkles className="size-4" aria-hidden />
              开始第一次分析
            </a>
          </div>
        )}

        {/* Profile content */}
        {profile && !loading && (
          <div className="space-y-5">
            {/* Current style verdict */}
            {profile.current_profile?.style_verdict && (
              <section className="glass-strong p-5">
                <p className="label-sm mb-3">当前风格坐标</p>
                <div className="flex flex-wrap items-start gap-4">
                  <div>
                    <h2 className="text-2xl font-semibold">
                      {profile.current_profile.style_verdict.main_style}
                      {profile.current_profile.style_verdict.secondary_style && (
                        <span className="text-muted"> / {profile.current_profile.style_verdict.secondary_style}</span>
                      )}
                    </h2>
                    {profile.current_profile.style_verdict.summary && (
                      <p className="mt-2 max-w-xl text-sm leading-6 text-muted">
                        {profile.current_profile.style_verdict.summary}
                      </p>
                    )}
                    <div className="mt-3 flex flex-wrap gap-2">
                      {profile.current_profile.style_verdict.keywords.map((kw) => (
                        <span
                          key={kw}
                          className="rounded-sm border border-border bg-bg/45 px-2 py-1 text-xs text-muted"
                        >
                          {kw}
                        </span>
                      ))}
                      <span className="rounded-sm border border-primary/35 bg-primary/10 px-2 py-1 text-xs text-primary">
                        置信度 {Math.round(profile.current_profile.style_verdict.confidence * 100)}%
                      </span>
                    </div>
                  </div>
                </div>
                <p className="mt-3 text-xs text-muted-deep">
                  最近更新: {formatDate(profile.current_profile.created_at)}
                </p>
              </section>
            )}

            <div className="grid gap-5 lg:grid-cols-2">
              {/* Memory */}
              <section className="glass-card p-5">
                <div className="mb-4 flex items-center gap-2">
                  <Brain className="size-4 text-primary" aria-hidden />
                  <h2 className="label-sm">风格记忆</h2>
                </div>

                <div className="space-y-4">
                  {profile.memory.liked_styles.length > 0 && (
                    <MemoryGroup
                      label="喜欢的风格方向"
                      items={profile.memory.liked_styles}
                      tone="success"
                    />
                  )}
                  {profile.memory.disliked_styles.length > 0 && (
                    <MemoryGroup
                      label="避雷风格"
                      items={profile.memory.disliked_styles}
                      tone="danger"
                    />
                  )}
                  {profile.memory.scene_priority.length > 0 && (
                    <MemoryGroup
                      label="常用场景"
                      items={profile.memory.scene_priority.map((s) => scenarioLabel[s] ?? s)}
                      tone="primary"
                    />
                  )}
                  <div className="grid grid-cols-2 gap-3">
                    {profile.memory.budget_limit_cny != null && (
                      <MemoryStat label="预算上限" value={`¥${profile.memory.budget_limit_cny}`} />
                    )}
                    {profile.memory.skin_type && (
                      <MemoryStat
                        label="肤质"
                        value={skinLabel[profile.memory.skin_type] ?? profile.memory.skin_type}
                      />
                    )}
                  </div>
                  {!profile.memory.liked_styles.length &&
                    !profile.memory.disliked_styles.length &&
                    !profile.memory.scene_priority.length && (
                      <p className="text-sm text-muted">记忆尚未积累，多做几次分析后会自动丰富。</p>
                    )}
                </div>
              </section>

              {/* Favorites */}
              <section className="glass-card p-5">
                <div className="mb-4 flex items-center gap-2">
                  <Heart className="size-4 text-primary" aria-hidden />
                  <h2 className="label-sm">收藏</h2>
                </div>

                {profile.favorites.creators.length > 0 ? (
                  <div>
                    <p className="mb-2 text-xs text-muted-deep">收藏博主</p>
                    <div className="flex flex-wrap gap-2">
                      {profile.favorites.creators.map((id) => (
                        <span
                          key={id}
                          className="rounded-sm border border-border bg-bg/45 px-2 py-1 font-mono text-xs text-muted"
                        >
                          {id}
                        </span>
                      ))}
                    </div>
                  </div>
                ) : (
                  <p className="text-sm text-muted">
                    在分析结果中点击「收藏博主」，这里会显示你保存的参考博主。
                  </p>
                )}

                {profile.favorites.products.length > 0 && (
                  <div className="mt-4">
                    <p className="mb-2 text-xs text-muted-deep">收藏产品</p>
                    <div className="flex flex-wrap gap-2">
                      {profile.favorites.products.map((id) => (
                        <span
                          key={id}
                          className="rounded-sm border border-border bg-bg/45 px-2 py-1 font-mono text-xs text-muted"
                        >
                          {id}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </section>
            </div>

            {/* History */}
            <section className="glass-card p-5">
              <div className="mb-4 flex items-center gap-2">
                <Clock className="size-4 text-primary" aria-hidden />
                <h2 className="label-sm">分析历史</h2>
                <span className="ml-auto text-xs text-muted-deep">{profile.history.length} 条记录</span>
              </div>

              {profile.history.length === 0 ? (
                <p className="text-sm text-muted">暂无历史记录。</p>
              ) : (
                <div className="space-y-2">
                  {[...profile.history].reverse().map((entry) => (
                    <article
                      key={entry.task_id}
                      className="flex items-start justify-between gap-3 rounded-md border border-border bg-bg/35 p-3"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium">
                          {entry.summary ?? "风格分析"}
                        </p>
                        <p className="mt-1 font-mono text-xs text-muted-deep">
                          {entry.task_id}
                        </p>
                      </div>
                      <div className="shrink-0 text-right">
                        <p className="text-xs text-muted">{formatDate(entry.created_at)}</p>
                        <a
                          href={`/mirror-studio`}
                          className="mt-1 inline-block text-xs text-primary hover:underline"
                        >
                          重新分析
                        </a>
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </section>

            {/* How memory works */}
            <section className="glass border-dashed p-5">
              <div className="mb-3 flex items-center gap-2">
                <BookOpen className="size-4 text-muted" aria-hidden />
                <h2 className="label-sm text-muted">记忆如何工作</h2>
              </div>
              <ul className="space-y-2 text-sm leading-6 text-muted">
                <li>每次分析后，你的场景偏好、风格方向和避雷项会自动写入记忆。</li>
                <li>下次分析时，Orchestrator Agent 会读取记忆，调整博主排名和风格关键词。</li>
                <li>点击「收藏博主」会提升该博主在未来推荐中的权重。</li>
                <li>点击「不像我」会降低该博主的推荐优先级。</li>
              </ul>
            </section>
          </div>
        )}
      </div>
    </main>
  );
}

function MemoryGroup({
  label,
  items,
  tone,
}: {
  label: string;
  items: string[];
  tone: "success" | "danger" | "primary";
}) {
  const tagClass =
    tone === "success"
      ? "border-success/30 bg-success-soft text-success"
      : tone === "danger"
        ? "border-danger/30 bg-danger-soft text-danger"
        : "border-primary/30 bg-primary/10 text-primary";

  return (
    <div>
      <p className="mb-2 text-xs text-muted-deep">{label}</p>
      <div className="flex flex-wrap gap-2">
        {items.map((item) => (
          <span key={item} className={`rounded-sm border px-2 py-1 text-xs ${tagClass}`}>
            {item}
          </span>
        ))}
      </div>
    </div>
  );
}

function MemoryStat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-border bg-bg/35 p-3">
      <p className="text-xs uppercase tracking-wide text-muted-deep">{label}</p>
      <p className="mt-1 text-sm font-medium">{value}</p>
    </div>
  );
}
