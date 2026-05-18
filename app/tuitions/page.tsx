import { redirect } from 'next/navigation';
import { Search, BookOpen } from 'lucide-react';
import Link from 'next/link';
import { createServerSupabase, getServerAuthUser, getServerUserProfile } from '@/lib/supabase-server';
import type { PosterWithGuardian } from '@/types';
import TuitionSearchFilter from '@/components/features/TuitionSearchFilter';
import ApplyButton from '@/components/features/ApplyButton';
import PosterCard from '@/components/ui/PosterCard';
import SignOutButton from '@/components/features/SignOutButton';
import { Suspense } from 'react';

export const dynamic = 'force-dynamic';

export const metadata = {
  title: 'Browse Tuitions | Etuition',
  description: 'Find open tutoring positions in your city and apply directly to guardians.',
};

// ─────────────────────────────────────────────────────────────────────────────
// Types
// ─────────────────────────────────────────────────────────────────────────────
interface PageProps {
  searchParams: Promise<{
    city?:        string;
    class_level?: string;
  }>;
}

// ─────────────────────────────────────────────────────────────────────────────
// Skeleton loader (shown while searchParams resolves)
// ─────────────────────────────────────────────────────────────────────────────
function CardSkeleton() {
  return (
    <div className="animate-pulse rounded-2xl border border-gray-100 bg-white p-5 shadow-sm">
      <div className="mb-4 h-4 w-2/3 rounded-lg bg-gray-100" />
      <div className="mb-2 h-3 w-1/3 rounded-lg bg-gray-100" />
      <div className="mb-2 h-3 w-1/2 rounded-lg bg-gray-100" />
      <div className="mt-6 h-10 rounded-xl bg-gray-100" />
    </div>
  );
}

function GridSkeleton() {
  return (
    <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
      {Array.from({ length: 6 }).map((_, i) => <CardSkeleton key={i} />)}
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Empty state
// ─────────────────────────────────────────────────────────────────────────────
function EmptyState({ city, classLevel }: { city?: string; classLevel?: string }) {
  const hasFilter = city || classLevel;
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-gray-200 bg-gray-50 py-20 text-center">
      <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-indigo-50">
        <Search className="h-7 w-7 text-indigo-400" />
      </div>
      <h2 className="text-lg font-black text-gray-800">No tuitions found</h2>
      <p className="mt-2 max-w-xs text-sm text-gray-500">
        {hasFilter
          ? `No open positions match your current filters${city ? ` in "${city}"` : ''}${classLevel ? ` for "${classLevel}"` : ''}. Try adjusting or clearing the filters.`
          : 'There are no open tuition posts right now. Check back soon!'}
      </p>
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Page
// ─────────────────────────────────────────────────────────────────────────────
export default async function TuitionsPage({ searchParams }: PageProps) {
  // ── Auth guard ─────────────────────────────────────────────────────────────
  const user = await getServerAuthUser();
  if (!user) redirect('/login');

  const profile = await getServerUserProfile(user.id);
  if (!profile) redirect('/setup');

  // Only tutors browse the feed; guardians go to their dashboard
  if (profile.role === 'guardian') redirect('/dashboard/guardian');

  // ── Resolve searchParams (async in Next.js 16) ─────────────────────────────
  const { city, class_level } = await searchParams;

  // ── DB Query ───────────────────────────────────────────────────────────────
  const supabase = await createServerSupabase();

  let query = supabase
    .from('posters')
    .select(`
      id,
      guardian_id,
      subject,
      class_level,
      salary,
      city,
      location_details,
      status,
      created_at,
      updated_at,
      profiles!guardian_id (
        id,
        full_name,
        avatar_url,
        role,
        city,
        bio,
        created_at,
        updated_at
      )
    `)
    .eq('status', 'OPEN')
    .order('created_at', { ascending: false });

  // Apply URL-driven filters
  if (city)        query = query.ilike('city', city);
  if (class_level) query = query.ilike('class_level', `%${class_level}%`);

  const { data: postersRaw, error } = await query;

  if (error) {
    console.error('[TuitionsPage] fetch error:', error);
  }

  const posters = (postersRaw ?? []) as unknown as PosterWithGuardian[];

  // ── Pre-fetch the tutor's existing applications for this session ───────────
  const { data: myApplications } = await supabase
    .from('applications')
    .select('poster_id')
    .eq('tutor_id', user.id);

  const appliedSet = new Set((myApplications ?? []).map((a) => a.poster_id));

  // ── Render ─────────────────────────────────────────────────────────────────
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-indigo-50/20 to-slate-50">
      {/* Page header */}
      <div className="border-b border-gray-100 bg-white">
        <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <div className="mb-1 text-xs font-bold uppercase tracking-widest text-indigo-500">
                Tutor Dashboard
              </div>
              <h1 className="text-3xl font-black tracking-tight text-gray-900">
                Browse Open Tuitions
              </h1>
              <p className="mt-1.5 text-sm text-gray-500">
                {posters.length > 0
                  ? `${posters.length} open position${posters.length === 1 ? '' : 's'} available${city ? ` in ${city}` : ''}`
                  : 'No positions match your current filters.'}
              </p>
            </div>
            <div className="flex items-center gap-3">
              <Link
                href="/dashboard/tutor"
                className="flex items-center gap-2 rounded-xl bg-indigo-50 border border-indigo-100/50 px-4 py-2.5 text-sm font-bold text-indigo-600 transition-all hover:bg-indigo-100 hover:shadow-sm"
              >
                <BookOpen className="h-4 w-4 shrink-0" />
                My Applications
              </Link>
              <SignOutButton />
            </div>
          </div>
        </div>
      </div>

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        {/* Filter bar */}
        <div className="mb-8">
          <Suspense fallback={<div className="h-16 animate-pulse rounded-2xl bg-white" />}>
            <TuitionSearchFilter />
          </Suspense>
        </div>

        {/* Grid */}
        {error ? (
          <div className="rounded-xl border border-red-100 bg-red-50 p-6 text-sm text-red-600">
            ⚠️ Could not load tuitions. Please try refreshing the page.
          </div>
        ) : posters.length === 0 ? (
          <EmptyState city={city} classLevel={class_level} />
        ) : (
          <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {posters.map((poster) => (
              <PosterCard key={poster.id} poster={poster}>
                <ApplyButton
                  posterId={poster.id}
                  hasApplied={appliedSet.has(poster.id)}
                />
              </PosterCard>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
