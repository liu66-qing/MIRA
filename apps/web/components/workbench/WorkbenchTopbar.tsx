"use client";

import Image from "next/image";
import Link from "next/link";
import { User, Compass } from "lucide-react";

export function WorkbenchTopbar() {
  return (
    <div className="absolute top-0 left-0 right-0 z-20 flex items-center justify-end px-5 py-3 pointer-events-none">
      <div className="flex items-center gap-3 pointer-events-auto">
        <button
          type="button"
          className="flex items-center gap-1.5 text-[var(--color-gold-dim)] hover:text-[var(--color-gold)]
            text-xs transition-colors focus-visible:outline-2 focus-visible:outline-[var(--color-gold)]"
        >
          <User size={14} />
          <span>登录 / 注册</span>
        </button>
        <div className="w-px h-4 bg-[var(--color-gold-dim)]/30" />
        <button
          type="button"
          className="w-7 h-7 flex items-center justify-center rounded-full
            border border-[var(--color-gold-dim)]/40 text-[var(--color-gold-dim)]
            hover:border-[var(--color-gold)] hover:text-[var(--color-gold)] transition-colors
            focus-visible:outline-2 focus-visible:outline-[var(--color-gold)]"
          aria-label="罗盘"
        >
          <Compass size={13} />
        </button>
      </div>
    </div>
  );
}
