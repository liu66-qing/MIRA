"use client";

import Image from "next/image";
import { Upload, BookOpen } from "lucide-react";

// ── UploadCard ─────────────────────────────────────────────────────────────

export function UploadCard({
  fileName,
  onFileSelect,
}: {
  fileName: string | null;
  onFileSelect: (file: File) => void;
}) {
  function handleChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) onFileSelect(file);
  }

  return (
    <div className="relative h-full">
      {/* Background frame — stretched to fill container */}
      <img
        src="/assets/mira/cards/upload-card.png"
        alt=""
        className="absolute inset-0 w-full h-full object-fill pointer-events-none select-none"
        draggable={false}
      />
      <label className="relative z-10 flex items-center gap-3 px-4 h-full cursor-pointer group">
        <div className="w-9 h-9 flex items-center justify-center shrink-0">
          <Upload size={20} className="text-[var(--color-gold-dim)] group-hover:text-[var(--color-gold)] transition-colors" />
        </div>
        <div className="flex-1 min-w-0">
          <div className="text-[var(--color-parchment-dark)] text-sm font-medium leading-tight">
            {fileName ?? "上传图片 / 打开图像"}
          </div>
          {!fileName && (
            <div className="text-[10px] text-[var(--color-gold-dim)]/60 mt-0.5 leading-snug">
              支持 JPG、PNG、WEBP 格式 · 单张不超过 20MB
            </div>
          )}
          {fileName && (
            <div className="text-[10px] text-[var(--color-gold-dim)]/70 mt-0.5 truncate">{fileName}</div>
          )}
        </div>
        <input
          type="file"
          accept="image/jpeg,image/png,image/webp"
          className="sr-only"
          onChange={handleChange}
        />
      </label>
    </div>
  );
}

// ── PreferenceCard ─────────────────────────────────────────────────────────

export function PreferenceCard({
  summary,
  onEdit,
}: {
  summary: string | null;
  onEdit: () => void;
}) {
  return (
    <div className="relative h-full">
      <img
        src="/assets/mira/cards/preference-card.png"
        alt=""
        className="absolute inset-0 w-full h-full object-fill pointer-events-none select-none"
        draggable={false}
      />
      <button
        type="button"
        onClick={onEdit}
        className="relative z-10 flex items-center gap-3 px-3 h-full w-full text-left group
          focus-visible:outline-2 focus-visible:outline-[var(--color-gold)]"
      >
        <div className="w-9 h-9 flex items-center justify-center shrink-0">
          <BookOpen size={18} className="text-[var(--color-gold-dim)] group-hover:text-[var(--color-gold)] transition-colors" />
        </div>
        <div className="flex-1 min-w-0">
          <div className="text-[var(--color-parchment-dark)] text-sm font-medium leading-tight">偏好</div>
          <div className="text-[10px] text-[var(--color-gold-dim)]/60 mt-0.5 leading-snug truncate">
            {summary ?? "管理你的风格与保存记录"}
          </div>
        </div>
      </button>
    </div>
  );
}
