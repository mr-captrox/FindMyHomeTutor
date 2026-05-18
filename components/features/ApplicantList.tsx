import { createServerSupabase } from '@/lib/supabase-server';
import type { ApplicationWithDetails } from '@/types';
import AcceptToChatButton from './AcceptToChatButton';
import { MapPin } from 'lucide-react';

// ─────────────────────────────────────────────────────────────────────────────
// Component
// ─────────────────────────────────────────────────────────────────────────────
export default async function ApplicantList({ posterId }: { posterId: string }) {
  const supabase = await createServerSupabase();

  // ── Fetch applications + tutor profiles ────────────────────────────────────
  const { data: rawApps, error } = await supabase
    .from('applications')
    .select(`
      id,
      poster_id,
      tutor_id,
      status,
      created_at,
      updated_at,
      profiles!tutor_id (
        id,
        full_name,
        avatar_url,
        city,
        bio
      )
    `)
    .eq('poster_id', posterId)
    .order('created_at', { ascending: true }); // older applications first

  if (error) {
    console.error('[ApplicantList] Error fetching applications:', error);
    return (
      <div className="rounded-lg bg-red-50 p-4 text-sm font-medium text-red-600">
        Failed to load applicants.
      </div>
    );
  }

  const applications = (rawApps ?? []) as unknown as ApplicationWithDetails[];

  // ── Empty State ────────────────────────────────────────────────────────────
  if (applications.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-gray-200 bg-white py-8 text-center text-sm text-gray-500">
        No applications yet. Check back later!
      </div>
    );
  }

  // ── Render List ────────────────────────────────────────────────────────────
  return (
    <ul className="grid grid-cols-1 gap-4 sm:grid-cols-2">
      {applications.map((app) => {
        const tutor = app.profiles;
        const name = tutor?.full_name || tutor?.bio || 'Tutor';
        const city = tutor?.city || 'Unknown location';

        return (
          <li
            key={app.id}
            className="flex flex-col justify-between rounded-2xl border border-gray-100 bg-white p-4 shadow-sm"
          >
            <div className="mb-4 flex items-start gap-3">
              {/* Avatar placeholder */}
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-indigo-100 text-sm font-black text-indigo-600 uppercase">
                {name.charAt(0)}
              </div>
              
              <div className="min-w-0 flex-1">
                <h4 className="truncate text-sm font-bold text-gray-900" title={name}>
                  {name}
                </h4>
                <div className="mt-0.5 flex items-center gap-1 text-xs text-gray-500">
                  <MapPin className="h-3 w-3" />
                  <span className="truncate" title={city}>
                    {city}
                  </span>
                </div>
              </div>
            </div>

            {/* Action boundary */}
            <div className="mt-auto">
              <AcceptToChatButton applicationId={app.id} status={app.status} />
            </div>
          </li>
        );
      })}
    </ul>
  );
}
