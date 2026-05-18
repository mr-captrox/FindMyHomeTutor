import { redirect } from 'next/navigation';
import Link from 'next/link';
import { createServerSupabase, getServerAuthUser } from '@/lib/supabase-server';
import StartInterviewButton from '@/components/features/StartInterviewButton';
import { Video, ArrowLeft } from 'lucide-react';
import ChatInterface from '@/components/features/ChatInterface';
import type { Message } from '@/types';

export const dynamic = 'force-dynamic';

export const metadata = {
  title: 'Chat Room | Etuition',
};

// ─────────────────────────────────────────────────────────────────────────────
// Page
// ─────────────────────────────────────────────────────────────────────────────
export default async function ChatPage({
  params,
}: {
  params: Promise<{ applicationId: string }>;
}) {
  const { applicationId } = await params;
  const user = await getServerAuthUser();
  if (!user) redirect('/login');

  const supabase = await createServerSupabase();

  // 1. Fetch application & verify access ─────────────────────────────────────
  const { data: application, error: appError } = await supabase
    .from('applications')
    .select(`
      id,
      tutor_id,
      posters (
        id,
        guardian_id,
        subject
      ),
      profiles!tutor_id (
        full_name,
        bio
      )
    `)
    .eq('id', applicationId)
    .single() as { data: any; error: any };

  if (appError || !application) {
    console.error('[ChatPage] fetch error:', appError, 'Application data:', application);
    return (
      <div className="flex min-h-screen items-center justify-center p-4 text-center text-red-500">
        Application not found.
      </div>
    );
  }

  const isTutor = user.id === application.tutor_id;
  const isGuardian = application.posters ? user.id === application.posters.guardian_id : false;

  if (!isTutor && !isGuardian) {
    redirect('/login');
  }

  // Determine chat partner name (for display)
  let chatPartnerName = 'User';
  if (isTutor) {
    // We would need to join guardian's profile. We can do a separate query or just show 'Guardian'
    // To keep it simple based on the original data fetch, we use generic if not fetched.
    const guardianId = application.posters?.guardian_id;
    if (guardianId) {
      const { data: guardianProfile } = await supabase
        .from('profiles')
        .select('full_name, bio')
        .eq('id', guardianId)
        .single();
      chatPartnerName = guardianProfile?.full_name || guardianProfile?.bio || 'Guardian';
    } else {
      chatPartnerName = 'Guardian';
    }
  } else {
    chatPartnerName = application.profiles?.full_name || application.profiles?.bio || 'Tutor';
  }

  // 2. Fetch existing interview ───────────────────────────────────────────────
  const { data: interview } = await supabase
    .from('interviews')
    .select('id, room_url')
    .eq('application_id', applicationId)
    .maybeSingle();

  // 3. Fetch existing messages (initial load) ─────────────────────────────────
  const { data: messagesRaw } = await supabase
    .from('messages')
    .select('*')
    .eq('application_id', applicationId)
    .order('created_at', { ascending: true });

  const initialMessages = (messagesRaw ?? []) as Message[];

  // ───────────────────────────────────────────────────────────────────────────
  // Render
  // ───────────────────────────────────────────────────────────────────────────
  return (
    <div className="mx-auto flex h-screen max-w-4xl flex-col bg-slate-50 border-x border-gray-200">
      {/* ── Top Navigation / Back Link ── */}
      <div className="bg-white px-6 pt-6 pb-2">
        <Link
          href={isGuardian ? '/dashboard/guardian' : '/tuitions'}
          className="group inline-flex items-center gap-2 text-sm font-semibold text-gray-500 transition-colors hover:text-indigo-600"
        >
          <ArrowLeft className="h-4 w-4 transition-transform group-hover:-translate-x-0.5" />
          Back to {isGuardian ? 'Dashboard' : 'Feed'}
        </Link>
      </div>

      {/* ── Header ── */}
      <div className="flex flex-col items-center justify-between gap-4 border-b border-gray-100 bg-white p-6 sm:flex-row">
        <div>
          <h1 className="text-2xl font-black text-gray-900">Chat with {chatPartnerName}</h1>
          <p className="mt-1 text-sm font-medium text-gray-500">
            Re: <span className="text-gray-800">{application.posters?.subject || 'N/A'}</span>
          </p>
        </div>

        <div className="flex shrink-0 items-center">
          {interview ? (
            <Link
              href={`/interview/${applicationId}`}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-green-500 px-8 py-3 text-sm font-black text-white shadow-lg shadow-green-200 transition-all hover:bg-green-600 hover:shadow-xl active:scale-95"
            >
              <Video className="h-5 w-5 shrink-0" />
              Join Video Call
            </Link>
          ) : (
            <StartInterviewButton applicationId={applicationId} />
          )}
        </div>
      </div>

      {/* ── Chat Messages & Realtime WebSocket Interface ── */}
      <ChatInterface
        applicationId={applicationId}
        currentUserId={user.id}
        chatPartnerName={chatPartnerName}
        initialMessages={initialMessages}
      />
    </div>
  );
}
