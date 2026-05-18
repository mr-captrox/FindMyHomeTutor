'use client';

import { useTransition, useState } from 'react';
import { confirmHire } from '@/app/actions/interview';
import { CheckCircle2, Loader2, AlertCircle } from 'lucide-react';

interface ConfirmHireButtonProps {
  interviewId: string;
  isConfirmed: boolean;
}

export default function ConfirmHireButton({ interviewId, isConfirmed }: ConfirmHireButtonProps) {
  const [isPending, startTransition] = useTransition();
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleConfirm = () => {
    setErrorMsg(null);
    startTransition(async () => {
      const result = await confirmHire(interviewId);
      if (!result.success) {
        setErrorMsg(result.error);
      }
    });
  };

  if (isConfirmed) {
    return (
      <div className="flex w-full items-center justify-center gap-2 rounded-xl border border-gray-200 bg-gray-100 px-6 py-4 text-sm font-bold text-gray-500 md:w-auto">
        <CheckCircle2 className="h-5 w-5 text-gray-400 shrink-0" />
        Waiting for other party...
      </div>
    );
  }

  return (
    <div className="flex w-full flex-col gap-2 md:w-auto">
      {errorMsg && (
        <div className="flex items-center gap-1.5 text-xs font-medium text-red-500">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {errorMsg}
        </div>
      )}
      <button
        onClick={handleConfirm}
        disabled={isPending}
        className={`
          flex w-full items-center justify-center gap-2 rounded-xl px-8 py-4 text-base font-black text-white transition-all duration-200 md:w-auto
          ${isPending
            ? 'cursor-wait bg-emerald-400'
            : 'bg-emerald-500 shadow-lg shadow-emerald-200 hover:bg-emerald-600 hover:shadow-xl active:scale-95'
          }
        `}
      >
        {isPending ? (
          <>
            <Loader2 className="h-5 w-5 animate-spin" />
            Confirming...
          </>
        ) : (
          <>
            <CheckCircle2 className="h-5 w-5 shrink-0" />
            Confirm Hire
          </>
        )}
      </button>
    </div>
  );
}
