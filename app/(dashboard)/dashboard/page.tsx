import { redirect } from 'next/navigation';
import { getServerAuthUser, getServerUserProfile } from '@/lib/supabase-server';

export const dynamic = 'force-dynamic';

export default async function DashboardDispatcher() {
  const user = await getServerAuthUser();
  if (!user) redirect('/login');

  const profile = await getServerUserProfile(user.id);
  if (!profile) redirect('/setup');

  if (profile.role === 'guardian') {
    redirect('/dashboard/guardian');
  } else {
    redirect('/dashboard/tutor');
  }
}
