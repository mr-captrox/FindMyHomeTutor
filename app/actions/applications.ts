'use server';

import { revalidatePath } from 'next/cache';
import { createServerSupabase, getServerAuthUser } from '@/lib/supabase-server';
import type { ActionResult } from '@/types';

// ---------------------------------------------------------------------------
// applyToJob — Server Action
// Called directly from the ApplyButton client component.
// ---------------------------------------------------------------------------
export async function applyToJob(
  posterId: string
): Promise<ActionResult<{ applicationId: string }>> {
  // 1. Auth guard ────────────────────────────────────────────────────────────
  const user = await getServerAuthUser();
  if (!user) {
    return { success: false, error: 'You must be signed in to apply.' };
  }

  const supabase = await createServerSupabase();

  // 2. Role guard — only tutors may apply ────────────────────────────────────
  const { data: profile, error: profileError } = await supabase
    .from('profiles')
    .select('role')
    .eq('id', user.id)
    .single();

  if (profileError || !profile) {
    return {
      success: false,
      error: 'Your profile could not be found. Please complete onboarding first.',
    };
  }

  if (profile.role !== 'tutor') {
    return { success: false, error: 'Only tutors can apply to tuition posts.' };
  }

  // 3. Duplicate-check — the DB has a UNIQUE constraint but we fail gracefully ─
  const { data: existing } = await supabase
    .from('applications')
    .select('id')
    .eq('poster_id', posterId)
    .eq('tutor_id', user.id)
    .maybeSingle();

  if (existing) {
    return { success: false, error: 'You have already applied to this position.' };
  }

  // 4. Verify the poster is still OPEN ───────────────────────────────────────
  const { data: poster } = await supabase
    .from('posters')
    .select('status')
    .eq('id', posterId)
    .single();

  if (!poster || poster.status !== 'OPEN') {
    return {
      success: false,
      error: 'This position is no longer accepting applications.',
    };
  }

  // 5. Insert the application ────────────────────────────────────────────────
  const { data: application, error: insertError } = await supabase
    .from('applications')
    .insert({
      poster_id: posterId,
      tutor_id:  user.id,
      status:    'PENDING',
    })
    .select('id')
    .single();

  if (insertError || !application) {
    console.error('[applyToJob] insert error:', insertError);
    return { success: false, error: 'Failed to submit your application. Please try again.' };
  }

  // 6. Bust caches ───────────────────────────────────────────────────────────
  revalidatePath('/tuitions');
  revalidatePath('/dashboard/guardian');

  return { success: true, data: { applicationId: application.id } };
}
