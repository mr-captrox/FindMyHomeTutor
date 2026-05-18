'use server';

import { createServerSupabase, getServerAuthUser } from '@/lib/supabase-server';

export async function sendMessage(applicationId: string, content: string) {
  const user = await getServerAuthUser();
  if (!user) return { error: 'Not authenticated' };

  const supabase = await createServerSupabase();

  const { error } = await supabase.from('messages').insert({
    application_id: applicationId,
    sender_id: user.id,
    content,
  });

  if (error) {
    console.error('Error sending message:', error);
    return { error: 'Failed to send message' };
  }

  return { success: true };
}
