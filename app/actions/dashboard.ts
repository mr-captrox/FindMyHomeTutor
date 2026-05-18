'use server';

import { revalidatePath } from 'next/cache';
import { createServerSupabase, getServerAuthUser } from '@/lib/supabase-server';
import type { ActionResult } from '@/types';

// ─────────────────────────────────────────────────────────────────────────────
// acceptApplicant — Server Action
// Called by the Guardian when they accept a tutor's application to chat.
// ─────────────────────────────────────────────────────────────────────────────
export async function acceptApplicant(
  applicationId: string
): Promise<ActionResult> {
  // 1. Auth guard ────────────────────────────────────────────────────────────
  const user = await getServerAuthUser();
  if (!user) {
    return { success: false, error: 'You must be signed in to accept applicants.' };
  }

  const supabase = await createServerSupabase();

  // 2. Role guard — only guardians may accept ────────────────────────────────
  const { data: profile, error: profileError } = await supabase
    .from('profiles')
    .select('role')
    .eq('id', user.id)
    .single();

  if (profileError || !profile || profile.role !== 'guardian') {
    return {
      success: false,
      error: 'Only guardians can accept applicants.',
    };
  }

  // 3. Application lookup & ownership guard ──────────────────────────────────
  // Ensure the application exists and the current user owns the parent poster
  const { data: application, error: appError } = await supabase
    .from('applications')
    .select('id, poster_id, posters!inner(guardian_id)')
    .eq('id', applicationId)
    .single() as { data: { id: string; poster_id: string; posters: { guardian_id: string } } | null; error: any };

  if (appError || !application) {
    return { success: false, error: 'Application not found.' };
  }

  if (application.posters.guardian_id !== user.id) {
    return {
      success: false,
      error: 'You do not have permission to manage this application.',
    };
  }

  // 4. Update application status to CHATTING ─────────────────────────────────
  const { error: updateAppError } = await supabase
    .from('applications')
    .update({ status: 'CHATTING' })
    .eq('id', applicationId);

  if (updateAppError) {
    console.error('[acceptApplicant] application update error:', updateAppError);
    return { success: false, error: 'Failed to update application status.' };
  }

  // 5. Update poster status to ON-HOLD ───────────────────────────────────────
  const { error: updatePosterError } = await supabase
    .from('posters')
    .update({ status: 'ON-HOLD' })
    .eq('id', application.poster_id);

  if (updatePosterError) {
    console.error('[acceptApplicant] poster update error:', updatePosterError);
    return { success: false, error: 'Failed to update poster status.' };
  }

  // 6. Bust cache ────────────────────────────────────────────────────────────
  revalidatePath('/dashboard/guardian');

  return { success: true };
}
