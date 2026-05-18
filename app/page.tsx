import { redirect } from 'next/navigation';
import { getServerAuthUser, getServerUserProfile } from '@/lib/supabase-server';
import Navbar from '@/components/ui/Navbar';
import Footer from '@/components/ui/Footer';
import HeroSection from '@/components/ui/HeroSection';
import TuitionSearchFilter from '@/components/features/TuitionSearchFilter';
import TuitionCard from '@/components/ui/TuitionCard';
import type { TuitionCardProps } from '@/types';

export const dynamic = 'force-dynamic';

const MOCK_TUITIONS: TuitionCardProps[] = [
  {
    code: 'T-1024',
    studentGender: 'Female',
    institute: 'Viqarunnisa Noon School',
    classLevel: 'Class 9',
    medium: 'English Version',
    subjects: 'Mathematics & Higher Math',
    days: '3 Days / Week',
    time: '4:00 PM - 5:30 PM',
    salary: '6,000 BDT',
    location: 'Baily Road, Dhaka',
  },
  {
    code: 'T-1025',
    studentGender: 'Male',
    institute: 'Dhaka Residential Model College',
    classLevel: 'HSC 2nd Year',
    medium: 'Bangla Medium',
    subjects: 'Physics & Chemistry',
    days: '4 Days / Week',
    time: '6:00 PM - 7:30 PM',
    salary: '8,500 BDT',
    location: 'Mohammadpur, Dhaka',
  },
  {
    code: 'T-1026',
    studentGender: 'Female',
    institute: 'Scholastica',
    classLevel: 'Grade 7',
    medium: 'English Medium',
    subjects: 'General Science & ICT',
    days: '2 Days / Week',
    time: '3:30 PM - 5:00 PM',
    salary: '10,000 BDT',
    location: 'Uttara, Dhaka',
  }
];

export default async function Home() {
  // Check if user is authenticated
  const user = await getServerAuthUser();

  // If authenticated, redirect to appropriate dashboard
  if (user) {
    const profile = await getServerUserProfile(user.id);
    if (profile) {
      if (profile.role === 'guardian') {
        redirect('/dashboard/guardian');
      } else {
        redirect('/tuitions');
      }
    }
  }

  return (
    <div className="min-h-screen bg-gray-50 flex flex-col">
      <Navbar />
      
      <main className="flex-1">
        <HeroSection />
        <TuitionSearchFilter />

        <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20">
          <div className="flex justify-between items-end mb-12">
            <div>
              <h2 className="text-3xl font-black text-gray-900 tracking-tight mb-2">Available Tuitions</h2>
              <p className="text-gray-500 font-medium">Browse the latest opportunities and start teaching.</p>
            </div>
            <button className="text-sm font-black text-indigo-600 hover:text-indigo-700 uppercase tracking-widest bg-indigo-50 px-4 py-2 rounded-xl transition-colors">
              View All Posts
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
            {MOCK_TUITIONS.map((tuition) => (
              <TuitionCard key={tuition.code} {...tuition} />
            ))}
          </div>
        </section>
      </main>

      <Footer />
    </div>
  );
}
