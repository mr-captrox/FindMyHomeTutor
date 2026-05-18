import { redirect } from 'next/navigation';
import Link from 'next/link';
import { createServerSupabase, getServerAuthUser } from '@/lib/supabase-server';
import ConfirmHireButton from '@/components/features/ConfirmHireButton';
import { ArrowLeft, Video, Handshake, Info } from 'lucide-react';

export const dynamic = 'force-dynamic';

export const metadata = {
  title: 'Video Interview | Etuition',
};

// ─────────────────────────────────────────────────────────────────────────────
// Page
// ─────────────────────────────────────────────────────────────────────────────
export default async function InterviewRoomPage({
  params,
}: {
  params: Promise<{ applicationId: string }>;
}) {
  const { applicationId } = await params;
  const user = await getServerAuthUser();
  if (!user) redirect('/login');

  const supabase = await createServerSupabase();

  // 1. Fetch interview, application, and poster info ────────────────────────
  const { data: interview, error: intError } = await supabase
    .from('interviews')
    .select(`
      id,
      room_url,
      tutor_confirmed,
      guardian_confirmed,
      applications (
        id,
        tutor_id,
        posters (
          id,
          guardian_id,
          status,
          subject
        )
      )
    `)
    .eq('application_id', applicationId)
    .single() as { data: any; error: any };

  if (intError || !interview || !interview.applications) {
    console.error('[InterviewPage] fetch error:', intError, 'Interview:', interview);
    return (
      <div className="flex min-h-screen flex-col items-center justify-center p-4">
        <h2 className="text-xl font-bold text-gray-900">Room not found</h2>
        <p className="text-gray-500 mt-2">The interview room hasn't been generated yet or access is restricted.</p>
        <Link href={`/chat/${applicationId}`} className="mt-6 text-indigo-600 font-semibold">
          &larr; Return to Chat
        </Link>
      </div>
    );
  }

  // 2. Strict access control ──────────────────────────────────────────────────
  const tutorId = interview.applications.tutor_id;
  const guardianId = interview.applications.posters?.guardian_id;
  const posterStatus = interview.applications.posters?.status;

  const isTutor = user.id === tutorId;
  const isGuardian = user.id === guardianId;

  if (!isTutor && !isGuardian) {
    redirect('/login');
  }

  // 3. Determine current user's confirmation status ───────────────────────────
  const hasThisUserConfirmed = isTutor
    ? interview.tutor_confirmed
    : interview.guardian_confirmed;

  const isHired = posterStatus === 'FILLED';

  // ───────────────────────────────────────────────────────────────────────────
  // Render
  // ───────────────────────────────────────────────────────────────────────────
  return (
    <div className="flex h-screen flex-col bg-gray-950 text-white">
      {/* ── Top Bar ── */}
      <div className="flex items-center justify-between border-b border-gray-800 bg-gray-900 px-6 py-4">
        <div className="flex items-center gap-4">
          <Link
            href={`/chat/${applicationId}`}
            className="flex items-center justify-center rounded-lg bg-gray-800 p-2 text-gray-400 transition-colors hover:bg-gray-700 hover:text-white"
            title="Back to Chat"
          >
            <ArrowLeft className="h-5 w-5" />
          </Link>
          <div className="flex items-center gap-3 border-l border-gray-700 pl-4">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-500/20 text-indigo-400">
              <Video className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-sm font-black text-white">Interview Room</h1>
              <p className="text-xs font-medium text-gray-400">
                {interview.applications.posters?.subject || 'N/A'}
              </p>
            </div>
          </div>
        </div>

        {/* Info pill */}
        <div className="hidden items-center gap-2 rounded-full bg-gray-800 px-3 py-1.5 text-xs font-medium text-gray-400 sm:flex">
          <Info className="h-3.5 w-3.5" />
          End-to-end encrypted
        </div>
      </div>

      {/* ── Video Player (Iframe) ── */}
      <div className="relative flex-1 overflow-hidden bg-black">
        <iframe
          src={interview.room_url}
          allow="camera; microphone; fullscreen; speaker; display-capture"
          className="h-full w-full border-none"
        />
      </div>

      {/* ── Action Bar (Bottom) ── */}
      <div className="border-t border-gray-800 bg-gray-900 p-6">
        <div className="mx-auto flex max-w-5xl flex-col items-center justify-between gap-6 md:flex-row">
          
          <div className="text-center md:text-left">
            {isHired ? (
              <h2 className="text-2xl font-black text-white">Contract Finalized</h2>
            ) : (
              <>
                <h2 className="text-lg font-bold text-white">Ready to proceed?</h2>
                <p className="text-sm text-gray-400">
                  If the interview went well, click confirm to finalize the hiring process.
                </p>
              </>
            )}
          </div>

          <div className="flex w-full shrink-0 justify-center md:w-auto">
            {isHired ? (
              <div className="flex items-center gap-3 rounded-2xl border border-indigo-500/30 bg-indigo-500/10 px-8 py-4">
                <span className="text-2xl">🎉</span>
                <span className="text-xl font-black tracking-widest text-indigo-400 uppercase">
                  Hired!
                </span>
                <Handshake className="ml-2 h-6 w-6 text-indigo-400" />
              </div>
            ) : (
              <ConfirmHireButton
                interviewId={interview.id}
                isConfirmed={hasThisUserConfirmed}
              />
            )}
          </div>

        </div>
      </div>
    </div>
  );
}
