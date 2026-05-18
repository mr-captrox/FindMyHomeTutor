import { redirect } from 'next/navigation';
import Link from 'next/link';
import { PlusCircle, FileText } from 'lucide-react';
import { createServerSupabase, getServerAuthUser, getServerUserProfile } from '@/lib/supabase-server';
import type { PosterWithGuardian } from '@/types';
import PosterCard from '@/components/ui/PosterCard';
import ApplicantList from '@/components/features/ApplicantList';
import SignOutButton from '@/components/features/SignOutButton';
import { Suspense } from 'react';

export const dynamic = 'force-dynamic';

export const metadata = {
  title: 'Dashboard | Etuition',
  description: 'Manage your tuition posts and review applicants.',
};

export default async function GuardianDashboardPage() {
  // ── Auth guard ─────────────────────────────────────────────────────────────
  const user = await getServerAuthUser();
  if (!user) redirect('/login');

  const profile = await getServerUserProfile(user.id);
  if (!profile) redirect('/setup');

  // Role guard
  if (profile.role !== 'guardian') redirect('/tuitions');

  // ── Fetch Posters ──────────────────────────────────────────────────────────
  const supabase = await createServerSupabase();

  const { data: postersRaw, error: postersError } = await supabase
    .from('posters')
    .select(`
      *,
      profiles!guardian_id (*)
    `)
    .eq('guardian_id', user.id)
    .order('created_at', { ascending: false });

  if (postersError) {
    console.error('[GuardianDashboard] error fetching posters:', postersError);
    return (
      <div className="p-8 text-center text-red-500">
        Error loading your dashboard. Please refresh.
      </div>
    );
  }

  const posters = (postersRaw ?? []) as unknown as PosterWithGuardian[];

  // ── Render ─────────────────────────────────────────────────────────────────
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-indigo-50/20 to-slate-50">
      {/* ── Page Header ── */}
      <div className="border-b border-gray-100 bg-white">
        <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <div className="mb-1 text-xs font-bold uppercase tracking-widest text-indigo-500">
                Guardian Dashboard
              </div>
              <h1 className="text-3xl font-black tracking-tight text-gray-900">
                Manage Your Postings
              </h1>
            </div>
            <div className="flex items-center gap-3">
              <Link
                href="/posters/create"
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-bold text-white shadow-md shadow-indigo-200 transition-all hover:bg-indigo-700 hover:shadow-lg active:scale-[0.98]"
              >
                <PlusCircle className="h-5 w-5 shrink-0" />
                Post a Tuition
              </Link>
              <SignOutButton />
            </div>
          </div>
        </div>
      </div>

      {/* ── Main Content ── */}
      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
        {posters.length === 0 ? (
          <div className="flex flex-col items-center justify-center rounded-3xl border border-dashed border-gray-200 bg-white py-20 text-center shadow-sm">
            <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-indigo-50">
              <FileText className="h-7 w-7 text-indigo-400" />
            </div>
            <h2 className="text-xl font-black text-gray-800">No Postings Yet</h2>
            <p className="mt-2 mb-6 max-w-sm text-sm text-gray-500">
              You haven't created any tuition requirements. Create your first post to start receiving applications from qualified tutors.
            </p>
            <Link
              href="/posters/create"
              className="font-bold text-indigo-600 hover:text-indigo-700 hover:underline"
            >
              Create your first post &rarr;
            </Link>
          </div>
        ) : (
          <div className="flex flex-col gap-8">
            {posters.map((poster) => (
              <div
                key={poster.id}
                className="flex flex-col gap-6 rounded-3xl border border-gray-100 bg-white p-3 shadow-sm shadow-indigo-100/30 lg:flex-row lg:p-6"
              >
                {/* Left col: Poster Details */}
                <div className="w-full shrink-0 lg:w-[45%]">
                  <PosterCard poster={poster} />
                </div>

                {/* Right col: Applicants List */}
                <div className="flex w-full flex-col lg:w-[55%]">
                  <div className="mb-4 px-2 lg:px-0">
                    <h3 className="text-sm font-bold text-gray-800">Applicants</h3>
                    <p className="mt-0.5 text-xs text-gray-500">
                      Review applications and start a chat to interview them.
                    </p>
                  </div>
                  <div className="flex-1 rounded-2xl bg-gray-50/50 p-2 lg:p-4">
                    <Suspense fallback={<div className="animate-pulse h-20 rounded-xl bg-gray-100" />}>
                      <ApplicantList posterId={poster.id} />
                    </Suspense>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
