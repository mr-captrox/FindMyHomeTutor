'use client';

import { useTransition, useState } from 'react';
import { useRouter } from 'next/navigation';
import { createInterview } from '@/app/actions/interview';
import { Video, Loader2, AlertCircle } from 'lucide-react';

interface StartInterviewButtonProps {
  applicationId: string;
}

export default function StartInterviewButton({ applicationId }: StartInterviewButtonProps) {
  const router = useRouter();
  const [isPending, startTransition] = useTransition();
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleStart = () => {
    setErrorMsg(null);
    startTransition(async () => {
      const result = await createInterview(applicationId);
      if (result.success) {
        // Just reload or let the Server Component catch the new interview.
        // Or push to the interview route directly? The prompt says:
        // "If an interview does not exist, render <StartInterviewButton />. 
        // If an interview does exist, render a massive, highly visible green button: Join Video Call linking to /interview/[applicationId]."
        // We can just refresh to let the page render the Join button.
        router.refresh();
      } else {
        setErrorMsg(result.error);
      }
    });
  };

  return (
    <div className="flex flex-col gap-2">
      {errorMsg && (
        <div className="flex items-center gap-1.5 text-xs font-medium text-red-500">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {errorMsg}
        </div>
      )}
      <button
        onClick={handleStart}
        disabled={isPending}
        className={`
          flex items-center justify-center gap-2 rounded-xl px-5 py-3 text-sm font-bold text-white transition-all duration-200
          ${isPending
            ? 'cursor-wait bg-indigo-400'
            : 'bg-indigo-600 shadow-md shadow-indigo-200 hover:bg-indigo-700 hover:shadow-lg active:scale-95'
          }
        `}
      >
        {isPending ? (
          <>
            <Loader2 className="h-5 w-5 animate-spin" />
            Generating Room…
          </>
        ) : (
          <>
            <Video className="h-5 w-5 shrink-0" />
            Start Video Interview
          </>
        )}
      </button>
    </div>
  );
}
