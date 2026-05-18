import { redirect } from 'next/navigation';
import { getServerAuthUser, getServerUserProfile } from '@/lib/supabase-server';
import CreatePosterForm from '@/components/features/CreatePosterForm';
import { BookOpen, ArrowLeft } from 'lucide-react';
import Link from 'next/link';

export const dynamic = 'force-dynamic';

export const metadata = {
  title: 'Post a Tuition | Etuition',
  description: 'Create a new tutoring position and connect with qualified tutors in your city.',
};

export default async function CreatePosterPage() {
  // ── Auth gate ──────────────────────────────────────────────────────────────
  const user = await getServerAuthUser();
  if (!user) redirect('/login');

  const profile = await getServerUserProfile(user.id);
  if (!profile) redirect('/setup');

  // Only guardians reach this page
  if (profile.role !== 'guardian') redirect('/tuitions');

  // ── Layout ─────────────────────────────────────────────────────────────────
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-indigo-50/30 to-slate-50">
      {/* Top-bar back link */}
      <div className="mx-auto max-w-3xl px-4 pt-8 sm:px-6">
        <Link
          href="/dashboard/guardian"
          className="group inline-flex items-center gap-2 text-sm font-medium text-gray-500 transition-colors hover:text-indigo-600"
        >
          <ArrowLeft className="h-4 w-4 transition-transform group-hover:-translate-x-0.5" />
          Back to Dashboard
        </Link>
      </div>

      {/* Centred card */}
      <main className="mx-auto max-w-3xl px-4 py-8 sm:px-6 sm:py-12">
        <div className="overflow-hidden rounded-3xl border border-gray-100 bg-white shadow-xl shadow-indigo-100/50">
          {/* Card header */}
          <div className="bg-gradient-to-r from-indigo-600 to-blue-600 px-8 py-8">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-white/20 backdrop-blur-sm">
                <BookOpen className="h-5 w-5 text-white" />
              </div>
              <div>
                <h1 className="text-xl font-black tracking-tight text-white">
                  Post a New Tuition Need
                </h1>
                <p className="mt-0.5 text-sm text-indigo-100">
                  Your post will be visible to qualified tutors in your city.
                </p>
              </div>
            </div>

            {/* Steps indicator */}
            <div className="mt-6 flex items-center gap-2 text-xs text-indigo-200">
              <span className="flex h-5 w-5 items-center justify-center rounded-full bg-white/20 font-bold text-white">1</span>
              <span className="font-medium text-white">Fill in the details</span>
              <span className="mx-1 text-indigo-300">→</span>
              <span className="flex h-5 w-5 items-center justify-center rounded-full bg-white/10 font-bold">2</span>
              <span>Review applications</span>
              <span className="mx-1 text-indigo-300">→</span>
              <span className="flex h-5 w-5 items-center justify-center rounded-full bg-white/10 font-bold">3</span>
              <span>Interview &amp; hire</span>
            </div>
          </div>

          {/* Card body — the form */}
          <div className="px-8 py-8">
            {/* Tips callout */}
            <div className="mb-8 rounded-xl border border-amber-100 bg-amber-50 px-4 py-3 text-sm text-amber-800">
              <strong className="font-semibold">💡 Tips for a great post:</strong> Be specific about
              the subject and class level. A clear salary and location helps tutors decide faster.
            </div>

            <CreatePosterForm />
          </div>
        </div>
      </main>
    </div>
  );
}
