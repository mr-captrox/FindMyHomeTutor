'use client';

import { useState, useTransition } from 'react';
import { Loader2, CheckCircle2, SendHorizontal, AlertCircle } from 'lucide-react';
import { applyToJob } from '@/app/actions/applications';

// ─────────────────────────────────────────────────────────────────────────────
// Props
// ─────────────────────────────────────────────────────────────────────────────
interface ApplyButtonProps {
  posterId:       string;
  hasApplied?:    boolean; // true if the server already knows the user has applied
}

// ─────────────────────────────────────────────────────────────────────────────
// Inline banner (no external toast lib required)
// ─────────────────────────────────────────────────────────────────────────────
type BannerState =
  | { type: 'error'; message: string }
  | null;

// ─────────────────────────────────────────────────────────────────────────────
// Component
// ─────────────────────────────────────────────────────────────────────────────
export default function ApplyButton({ posterId, hasApplied = false }: ApplyButtonProps) {
  const [applied,  setApplied]  = useState(hasApplied);
  const [banner,   setBanner]   = useState<BannerState>(null);
  const [isPending, startTransition] = useTransition();

  const handleApply = () => {
    setBanner(null);

    startTransition(async () => {
      const result = await applyToJob(posterId);

      if (result.success) {
        setApplied(true);           // optimistic update — no re-render needed
      } else {
        setBanner({ type: 'error', message: result.error });
      }
    });
  };

  // ── Already applied ────────────────────────────────────────────────────────
  if (applied) {
    return (
      <div className="flex w-full items-center justify-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 py-2.5 px-4 text-sm font-semibold text-emerald-700">
        <CheckCircle2 className="h-4 w-4 shrink-0" />
        Applied
      </div>
    );
  }

  // ── Default / loading state ────────────────────────────────────────────────
  return (
    <div className="flex flex-col gap-2">
      {banner && (
        <p className="flex items-center gap-1.5 text-xs font-medium text-red-500">
          <AlertCircle className="h-3.5 w-3.5 shrink-0" />
          {banner.message}
        </p>
      )}

      <button
        id={`apply-btn-${posterId}`}
        onClick={handleApply}
        disabled={isPending}
        className={`
          flex w-full items-center justify-center gap-2
          rounded-xl py-2.5 px-4 text-sm font-bold text-white
          transition-all duration-200
          ${isPending
            ? 'cursor-wait bg-indigo-400'
            : 'bg-indigo-600 shadow-md shadow-indigo-200/60 hover:bg-indigo-700 hover:shadow-lg active:scale-[0.98]'
          }
        `}
      >
        {isPending ? (
          <>
            <Loader2 className="h-4 w-4 animate-spin" />
            Applying…
          </>
        ) : (
          <>
            <SendHorizontal className="h-4 w-4" />
            Apply Now
          </>
        )}
      </button>
    </div>
  );
}
