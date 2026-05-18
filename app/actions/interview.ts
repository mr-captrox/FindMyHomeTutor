'use server';

import { revalidatePath } from 'next/cache';
import { createServerSupabase, getServerAuthUser } from '@/lib/supabase-server';
import type { ActionResult } from '@/types';

// ─────────────────────────────────────────────────────────────────────────────
// createInterview
// Called from the chat room when either party clicks "Start Video Interview".
// ─────────────────────────────────────────────────────────────────────────────
export async function createInterview(
  applicationId: string
): Promise<ActionResult<{ interviewId: string; roomUrl: string }>> {
  const user = await getServerAuthUser();
  if (!user) return { success: false, error: 'Unauthorized' };

  const supabase = await createServerSupabase();

  // 1. Check access
  const { data: application, error: appError } = await supabase
    .from('applications')
    .select('tutor_id, posters (guardian_id)')
    .eq('id', applicationId)
    .single() as { data: { tutor_id: string; posters: { guardian_id: string } | null } | null; error: any };

  if (appError || !application) {
    return { success: false, error: 'Application not found.' };
  }

  const guardianId = application.posters?.guardian_id;
  const isParticipant =
    application.tutor_id === user.id || guardianId === user.id;

  if (!isParticipant) {
    return { success: false, error: 'You do not have permission to start an interview here.' };
  }

  // 2. Check if an interview already exists
  const { data: existingInterview } = await supabase
    .from('interviews')
    .select('id, room_url')
    .eq('application_id', applicationId)
    .maybeSingle();

  if (existingInterview) {
    return {
      success: true,
      data: { interviewId: existingInterview.id, roomUrl: existingInterview.room_url },
    };
  }

  // 3. Create Daily.co room via our API handler or directly here.
  const dailyApiKey = process.env.NEXT_PUBLIC_DAILY_API_KEY;
  if (!dailyApiKey) {
    return { success: false, error: 'Daily.co API key not configured.' };
  }

  let roomUrl: string;
  try {
    const response = await fetch('https://api.daily.co/v1/rooms', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${dailyApiKey}`,
      },
      body: JSON.stringify({
        privacy: 'private',
        max_participants: 2,
        exp: Math.floor(Date.now() / 1000) + 86400, // 24 hours
      }),
    });

    if (!response.ok) {
      roomUrl = `https://daily.co/etuition-${applicationId}`; // Graceful fallback
    } else {
      const data = await response.json();
      roomUrl = data.url;
    }
  } catch (error) {
    console.error('[createInterview] Daily.co error:', error);
    roomUrl = `https://daily.co/etuition-${applicationId}`;
  }

  // 4. Insert interview row
  const { data: interview, error: insertError } = await supabase
    .from('interviews')
    .insert({
      application_id: applicationId,
      room_url: roomUrl,
    })
    .select('id, room_url')
    .single();

  if (insertError || !interview) {
    console.error('[createInterview] Insert error:', insertError);
    return { success: false, error: 'Failed to create interview record.' };
  }

  revalidatePath(`/chat/${applicationId}`);

  return {
    success: true,
    data: { interviewId: interview.id, roomUrl: interview.room_url },
  };
}

// ─────────────────────────────────────────────────────────────────────────────
// confirmHire
// Called from the video room when a user clicks "Confirm Hire".
// ─────────────────────────────────────────────────────────────────────────────
export async function confirmHire(
  interviewId: string
): Promise<ActionResult> {
  const user = await getServerAuthUser();
  if (!user) return { success: false, error: 'Unauthorized' };

  const supabase = await createServerSupabase();

  // 1. Get interview and determine user role
  const { data: interview, error: intError } = await supabase
    .from('interviews')
    .select(`
      id,
      tutor_confirmed,
      guardian_confirmed,
      application_id,
      applications (
        poster_id,
        tutor_id,
        posters (guardian_id)
      )
    `)
    .eq('id', interviewId)
    .single() as { data: any; error: any };

  if (intError || !interview || !interview.applications) {
    return { success: false, error: 'Interview not found.' };
  }

  const tutorId = interview.applications.tutor_id;
  const guardianId = interview.applications.posters?.guardian_id;
  const posterId = interview.applications.poster_id;

  let isTutor = false;
  let isGuardian = false;

  if (user.id === tutorId) isTutor = true;
  else if (user.id === guardianId) isGuardian = true;
  else return { success: false, error: 'You are not a participant of this interview.' };

  // 2. Update confirmations
  const updates: any = {};
  if (isTutor) updates.tutor_confirmed = true;
  if (isGuardian) updates.guardian_confirmed = true;

  const { error: updateError } = await supabase
    .from('interviews')
    .update(updates)
    .eq('id', interviewId);

  if (updateError) {
    return { success: false, error: 'Failed to confirm hire.' };
  }

  // 3. Check if both confirmed
  const bothConfirmed =
    (isTutor ? true : interview.tutor_confirmed) &&
    (isGuardian ? true : interview.guardian_confirmed);

  if (bothConfirmed) {
    // Both parties have confirmed! Set poster to FILLED.
    const { error: posterError } = await supabase
      .from('posters')
      .update({ status: 'FILLED' })
      .eq('id', posterId);

    if (posterError) {
      console.error('[confirmHire] Failed to update poster status:', posterError);
    }
  }

  revalidatePath(`/interview/${interview.application_id}`);

  return { success: true };
}
