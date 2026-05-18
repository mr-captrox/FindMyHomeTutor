'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { getBrowserSupabase } from '@/lib/supabase';
import { User, MapPin, FileText } from 'lucide-react';

export default function SetupPage() {
  const [role, setRole] = useState<'guardian' | 'tutor' | ''>('');
  const [city, setCity] = useState('');
  const [bio, setBio] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');
  const router = useRouter();

  const handleSetup = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setError('');

    if (!role || !city) {
      setError('Please fill in all required fields');
      setIsLoading(false);
      return;
    }

    try {
      const supabase = getBrowserSupabase();

      // Get current user
      const {
        data: { user },
        error: userError,
      } = await supabase.auth.getUser();

      if (userError || !user) {
        setError('Authentication error');
        setIsLoading(false);
        return;
      }

      // Pull full_name from auth metadata (Google provides this)
      const fullName =
        user.user_metadata?.full_name ||
        user.user_metadata?.name ||
        user.email?.split('@')[0] ||
        null;

      // The signup trigger (handle_new_user) creates a profiles row for new
      // signups, so try updating first. If the row doesn't exist yet (PGRST116),
      // fall through to insert silently.
      const { data: updateData } = await supabase
        .from('profiles')
        .update({
          full_name: fullName,
          role,
          city,
          bio,
        })
        .eq('id', user.id)
        .select('id')
        .single();

      if (!updateData) {
        // No existing row — insert a fresh profile
        const { error: insertError } = await supabase
          .from('profiles')
          .insert({
            id: user.id,
            full_name: fullName,
            role,
            city,
            bio,
          });

        if (insertError) {
          console.error('Profile save error:', JSON.stringify(insertError, null, 2));
          setError(`Failed to save profile: ${insertError.message || 'Unknown error.'}`);
          setIsLoading(false);
          return;
        }
      }

      // Redirect to appropriate dashboard
      if (role === 'guardian') {
        router.push('/dashboard/guardian');
      } else {
        router.push('/tuitions');
      }
    } catch (err) {
      setError('An unexpected error occurred');
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 flex items-center justify-center p-4">
      <div className="w-full max-w-md">
        <div className="bg-white rounded-lg shadow-lg p-8">
          {/* Header */}
          <div className="text-center mb-8">
            <h1 className="text-3xl font-bold text-gray-900 mb-2">Complete Your Profile</h1>
            <p className="text-gray-600">Tell us about yourself</p>
          </div>

          {/* Error Message */}
          {error && (
            <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded text-red-700 text-sm">
              {error}
            </div>
          )}

          {/* Setup Form */}
          <form onSubmit={handleSetup} className="space-y-6">
            {/* Role Selection */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-3">
                I am a...
              </label>
              <div className="space-y-2">
                <label className="flex items-center p-3 border border-gray-300 rounded-lg cursor-pointer hover:bg-gray-50">
                  <input
                    type="radio"
                    value="guardian"
                    checked={role === 'guardian'}
                    onChange={(e) => setRole(e.target.value as 'guardian')}
                    className="w-4 h-4"
                  />
                  <span className="ml-3 text-gray-700">Guardian (Looking for tutors)</span>
                </label>
                <label className="flex items-center p-3 border border-gray-300 rounded-lg cursor-pointer hover:bg-gray-50">
                  <input
                    type="radio"
                    value="tutor"
                    checked={role === 'tutor'}
                    onChange={(e) => setRole(e.target.value as 'tutor')}
                    className="w-4 h-4"
                  />
                  <span className="ml-3 text-gray-700">Tutor (Offering services)</span>
                </label>
              </div>
            </div>

            {/* City Input */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                City
              </label>
              <div className="relative">
                <MapPin className="absolute left-3 top-3 w-5 h-5 text-gray-400" />
                <input
                  type="text"
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  placeholder="e.g., San Francisco"
                  className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                  required
                />
              </div>
              <p className="text-xs text-gray-500 mt-1">
                We'll use this to match you with {role === 'guardian' ? 'tutors' : 'guardians'} in your area
              </p>
            </div>

            {/* Bio Input */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Bio (Optional)
              </label>
              <div className="relative">
                <FileText className="absolute left-3 top-3 w-5 h-5 text-gray-400" />
                <textarea
                  value={bio}
                  onChange={(e) => setBio(e.target.value)}
                  placeholder={
                    role === 'guardian'
                      ? "Tell tutors about your student's needs..."
                      : 'Tell guardians about your expertise...'
                  }
                  rows={4}
                  className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 resize-none"
                />
              </div>
            </div>

            {/* Submit Button */}
            <button
              type="submit"
              disabled={isLoading || !role}
              className="w-full bg-blue-600 text-white py-2 rounded-lg font-semibold hover:bg-blue-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {isLoading ? 'Setting up...' : 'Complete Setup'}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
