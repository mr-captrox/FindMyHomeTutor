'use client';

import { useTransition, useState } from 'react';
import { useRouter } from 'next/navigation';
import { acceptApplicant } from '@/app/actions/dashboard';
import { Loader2, MessageCircle, AlertCircle, ExternalLink } from 'lucide-react';
import type { ApplicationStatus } from '@/types';

// ─────────────────────────────────────────────────────────────────────────────
// Props
// ─────────────────────────────────────────────────────────────────────────────
interface AcceptToChatButtonProps {
  applicationId: string;
  status:        ApplicationStatus;
}

// ─────────────────────────────────────────────────────────────────────────────
// Component
// ─────────────────────────────────────────────────────────────────────────────
export default function AcceptToChatButton({
  applicationId,
  status,
}: AcceptToChatButtonProps) {
  const router = useRouter();
  const [isPending, startTransition] = useTransition();
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // ── Handlers ───────────────────────────────────────────────────────────────
  const handleAccept = () => {
    setErrorMsg(null);
    startTransition(async () => {
      const result = await acceptApplicant(applicationId);
      if (result.success) {
        // Direct navigation into the chat room on success
        router.push(`/chat/${applicationId}`);
      } else {
        setErrorMsg(result.error);
      }
    });
  };

  const handleOpenChat = () => {
    router.push(`/chat/${applicationId}`);
  };

  // ── Render States ──────────────────────────────────────────────────────────
  if (status === 'CHATTING') {
    return (
      <button
        onClick={handleOpenChat}
        className="flex w-full items-center justify-center gap-2 rounded-lg bg-emerald-50 px-4 py-2.5 text-sm font-bold text-emerald-700 transition-colors hover:bg-emerald-100"
      >
        <ExternalLink className="h-4 w-4 shrink-0" />
        Open Chat
      </button>
    );
  }

  if (status === 'REJECTED') {
    return (
      <div className="flex w-full cursor-not-allowed items-center justify-center rounded-lg bg-gray-100 px-4 py-2.5 text-sm font-bold text-gray-500">
        Declined
      </div>
    );
  }

  // Pending State
  return (
    <div className="flex flex-col gap-2">
      {errorMsg && (
        <p className="flex items-center gap-1.5 text-xs font-medium text-red-500">
          <AlertCircle className="h-3.5 w-3.5 shrink-0" />
          {errorMsg}
        </p>
      )}
      <button
        onClick={handleAccept}
        disabled={isPending}
        className={`
          flex w-full items-center justify-center gap-2 rounded-lg px-4 py-2.5 text-sm font-bold text-white transition-all duration-200
          ${isPending
            ? 'cursor-wait bg-indigo-400'
            : 'bg-indigo-600 shadow-sm shadow-indigo-200/60 hover:bg-indigo-700 hover:shadow-lg active:scale-[0.98]'
          }
        `}
      >
        {isPending ? (
          <>
            <Loader2 className="h-4 w-4 animate-spin" />
            Accepting…
          </>
        ) : (
          <>
            <MessageCircle className="h-4 w-4 shrink-0" />
            Accept &amp; Chat
          </>
        )}
      </button>
    </div>
  );
}
