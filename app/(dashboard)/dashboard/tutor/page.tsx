import { redirect } from 'next/navigation';
import { createServerSupabase, getServerAuthUser, getServerUserProfile } from '@/lib/supabase-server';
import Link from 'next/link';
import { Search } from 'lucide-react';
import type { ApplicationWithDetails } from '@/types';
import TutorApplicationCard from '@/components/features/TutorApplicationCard';
import SignOutButton from '@/components/features/SignOutButton';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'; // Assuming shadcn/ui tabs component

export const dynamic = 'force-dynamic';

export const metadata = {
  title: 'Tutor Dashboard | Etuition',
  description: 'Manage your tuition applications and ongoing tuitions.',
};

export default async function TutorDashboardPage() {
  const user = await getServerAuthUser();
  if (!user) redirect('/login');

  const profile = await getServerUserProfile(user.id);
  if (!profile) redirect('/setup');

  if (profile.role !== 'tutor') redirect('/posters');

  const supabase = await createServerSupabase();

  const { data: applicationsRaw, error: applicationsError } = await supabase
    .from('applications')
    .select(`
      *,
      posters (*,
        profiles!guardian_id (*)
      ),
      profiles!tutor_id (*),
      interviews (*)
    `)
    .eq('tutor_id', user.id)
    .order('created_at', { ascending: false });

  if (applicationsError) {
    console.error('[TutorDashboard] error fetching applications:', applicationsError);
    return (
      <div className="p-8 text-center text-red-500">
        Error loading your dashboard. Please refresh.
      </div>
    );
  }

  const applications = (applicationsRaw ?? []) as unknown as ApplicationWithDetails[];

  const pendingApplications = applications.filter(app => app.status === 'PENDING');
  const activeInterviewsChats = applications.filter(
    app => app.status === 'CHATTING' && app.posters?.status !== 'FILLED'
  );
  const ongoingTuitions = applications.filter(
    app => app.status === 'CHATTING' && app.posters?.status === 'FILLED'
  );

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-indigo-50/20 to-slate-50">
      {/* Page Header */}
      <div className="border-b border-gray-100 bg-white">
        <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <div className="mb-1 text-xs font-bold uppercase tracking-widest text-indigo-500">
                Tutor Dashboard
              </div>
              <h1 className="text-3xl font-black tracking-tight text-gray-900">
                Manage Your Applications
              </h1>
            </div>
            <div className="flex items-center gap-3">
              <Link
                href="/tuitions"
                className="flex items-center gap-2 rounded-xl bg-slate-50 border border-slate-200/60 px-4 py-2.5 text-sm font-semibold text-slate-700 transition-all hover:bg-slate-100 hover:shadow-sm"
              >
                <Search className="h-4 w-4 text-slate-500 shrink-0" />
                Browse Jobs
              </Link>
              <SignOutButton />
            </div>
          </div>
        </div>
      </div>

      {/* Main Content */}
      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
        <Tabs defaultValue="pending" className="w-full">
          <TabsList className="grid w-full grid-cols-3">
            <TabsTrigger value="pending">Pending ({pendingApplications.length})</TabsTrigger>
            <TabsTrigger value="active">Active Interviews ({activeInterviewsChats.length})</TabsTrigger>
            <TabsTrigger value="ongoing">Ongoing Tuitions ({ongoingTuitions.length})</TabsTrigger>
          </TabsList>
          <TabsContent value="pending">
            <div className="mt-6 grid gap-6">
              {pendingApplications.length === 0 ? (
                <p className="text-center text-gray-500">No pending applications.</p>
              ) : (
                pendingApplications.map(app => {
                  const poster = app.posters;
                  const guardianProfile = poster?.profiles;
                  const guardianName = guardianProfile?.full_name || guardianProfile?.bio || 'Guardian';
                  return (
                    <TutorApplicationCard
                      key={app.id}
                      applicationId={app.id}
                      posterId={app.poster_id}
                      subject={poster?.subject || 'N/A'}
                      classLevel={poster?.class_level || 'N/A'}
                      salary={poster?.salary || 0}
                      city={poster?.city || 'N/A'}
                      guardianName={guardianName}
                      status={app.status}
                      createdAt={app.created_at}
                      hasInterview={Boolean(app.interviews && app.interviews.length > 0)}
                    />
                  );
                })
              )}
            </div>
          </TabsContent>
          <TabsContent value="active">
            <div className="mt-6 grid gap-6">
              {activeInterviewsChats.length === 0 ? (
                <p className="text-center text-gray-500">No active interviews or chats.</p>
              ) : (
                activeInterviewsChats.map(app => {
                  const poster = app.posters;
                  const guardianProfile = poster?.profiles;
                  const guardianName = guardianProfile?.full_name || guardianProfile?.bio || 'Guardian';
                  return (
                    <TutorApplicationCard
                      key={app.id}
                      applicationId={app.id}
                      posterId={app.poster_id}
                      subject={poster?.subject || 'N/A'}
                      classLevel={poster?.class_level || 'N/A'}
                      salary={poster?.salary || 0}
                      city={poster?.city || 'N/A'}
                      guardianName={guardianName}
                      status={app.status}
                      createdAt={app.created_at}
                      hasInterview={Boolean(app.interviews && app.interviews.length > 0)}
                    />
                  );
                })
              )}
            </div>
          </TabsContent>
          <TabsContent value="ongoing">
            <div className="mt-6 grid gap-6">
              {ongoingTuitions.length === 0 ? (
                <p className="text-center text-gray-500">No ongoing tuitions.</p>
              ) : (
                ongoingTuitions.map(app => {
                  const poster = app.posters;
                  const guardianProfile = poster?.profiles;
                  const guardianName = guardianProfile?.full_name || guardianProfile?.bio || 'Guardian';
                  return (
                    <TutorApplicationCard
                      key={app.id}
                      applicationId={app.id}
                      posterId={app.poster_id}
                      subject={poster?.subject || 'N/A'}
                      classLevel={poster?.class_level || 'N/A'}
                      salary={poster?.salary || 0}
                      city={poster?.city || 'N/A'}
                      guardianName={guardianName}
                      status={app.status}
                      createdAt={app.created_at}
                      hasInterview={Boolean(app.interviews && app.interviews.length > 0)}
                    />
                  );
                })
              )}
            </div>
          </TabsContent>
        </Tabs>
      </main>
    </div>
  );
}
