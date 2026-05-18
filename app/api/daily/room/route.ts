import { NextRequest, NextResponse } from 'next/server';
import { createServerSupabase, getServerAuthUser } from '@/lib/supabase-server';

/**
 * POST /api/daily/room
 * Creates a new Daily.co video room for a given application.
 * Called from the chat interface when "Start Video Interview" is clicked.
 */
export async function POST(request: NextRequest) {
  try {
    // Auth guard
    const user = await getServerAuthUser();
    if (!user) {
      return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
    }

    const body = await request.json();
    const { applicationId } = body as { applicationId: string };

    if (!applicationId) {
      return NextResponse.json({ error: 'applicationId is required' }, { status: 400 });
    }

    const supabase = await createServerSupabase();

    // Verify user is a participant of this application
    const { data: application } = await supabase
      .from('applications')
      .select('*, posters(guardian_id)')
      .eq('id', applicationId)
      .single();

    if (!application) {
      return NextResponse.json({ error: 'Application not found' }, { status: 404 });
    }

    const isParticipant =
      application.tutor_id === user.id ||
      (application.posters as { guardian_id: string })?.guardian_id === user.id;

    if (!isParticipant) {
      return NextResponse.json({ error: 'Forbidden' }, { status: 403 });
    }

    // Check if a room already exists
    const { data: existingInterview } = await supabase
      .from('interviews')
      .select('id, room_url')
      .eq('application_id', applicationId)
      .maybeSingle();

    if (existingInterview) {
      return NextResponse.json({ interviewId: existingInterview.id, roomUrl: existingInterview.room_url });
    }

    // Create Daily.co room
    const dailyApiKey = process.env.NEXT_PUBLIC_DAILY_API_KEY;
    if (!dailyApiKey) {
      return NextResponse.json({ error: 'Daily.co not configured' }, { status: 500 });
    }

    let roomUrl: string;
    const dailyRes = await fetch('https://api.daily.co/v1/rooms', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${dailyApiKey}` },
      body: JSON.stringify({
        privacy: 'private',
        max_participants: 2,
        exp: Math.floor(Date.now() / 1000) + 86400,
      }),
    });

    if (dailyRes.ok) {
      const dailyData = await dailyRes.json();
      roomUrl = dailyData.url;
    } else {
      // Graceful fallback
      roomUrl = `https://daily.co/etuition-${applicationId}`;
    }

    // Persist interview record
    const { data: interview, error: insertError } = await supabase
      .from('interviews')
      .insert({ application_id: applicationId, room_url: roomUrl })
      .select('id, room_url')
      .single();

    if (insertError || !interview) {
      return NextResponse.json({ error: 'Failed to create interview record' }, { status: 500 });
    }

    return NextResponse.json({ interviewId: interview.id, roomUrl: interview.room_url }, { status: 201 });
  } catch (err) {
    console.error('[POST /api/daily/room]', err);
    return NextResponse.json({ error: 'Internal server error' }, { status: 500 });
  }
}
