'use server';

import { revalidatePath } from 'next/cache';
import { createServerSupabase, getServerAuthUser } from '@/lib/supabase-server';
import type { ActionResult } from '@/types';

// ---------------------------------------------------------------------------
// Input shape — validated on the client via Zod before reaching here,
// but we type it strictly so TypeScript catches any mismatch at compile time.
// ---------------------------------------------------------------------------
export interface CreatePosterInput {
  subject:          string;
  class_level:      string;
  city:             string;
  location_details: string;
  salary:           number;
}

// ---------------------------------------------------------------------------
// createPoster — Server Action
// Called by the CreatePosterForm client component.
// ---------------------------------------------------------------------------
export async function createPoster(
  input: CreatePosterInput
): Promise<ActionResult<{ id: string }>> {
  // 1. Auth guard ────────────────────────────────────────────────────────────
  const user = await getServerAuthUser();
  if (!user) {
    return { success: false, error: 'You must be signed in to post a tuition.' };
  }

  const supabase = await createServerSupabase();

  // 2. Role guard — only guardians may create posters ────────────────────────
  const { data: profile, error: profileError } = await supabase
    .from('profiles')
    .select('role')
    .eq('id', user.id)
    .single();

  if (profileError || !profile) {
    return {
      success: false,
      error: 'Your profile could not be found. Please complete setup first.',
    };
  }

  if (profile.role !== 'guardian') {
    return {
      success: false,
      error: 'Only guardians can create tuition posts.',
    };
  }

  // 3. Persist to database ───────────────────────────────────────────────────
  const { data: poster, error: insertError } = await supabase
    .from('posters')
    .insert({
      guardian_id:      user.id,
      subject:          input.subject.trim(),
      class_level:      input.class_level.trim(),
      city:             input.city.trim(),
      location_details: input.location_details.trim() || null,
      salary:           input.salary,
      status:           'OPEN',          // explicit — matches new enum
    })
    .select('id')
    .single();

  if (insertError || !poster) {
    console.error('[createPoster] insert error:', insertError);
    return { success: false, error: 'Failed to create the post. Please try again.' };
  }

  // 4. Bust relevant caches ──────────────────────────────────────────────────
  revalidatePath('/dashboard/guardian');
  revalidatePath('/tuitions');

  return { success: true, data: { id: poster.id } };
}
