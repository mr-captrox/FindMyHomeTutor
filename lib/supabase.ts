import { createBrowserClient } from '@supabase/auth-helpers-nextjs';

const supabaseUrl = process.env.NEXT_PUBLIC_SUPABASE_URL;
const supabaseAnonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;

let browserSupabase: ReturnType<typeof createBrowserClient> | null = null;

export function getBrowserSupabase() {
  if (!supabaseUrl || !supabaseAnonKey) {
    throw new Error('Missing Supabase credentials in environment variables');
  }

  if (!browserSupabase) {
    browserSupabase = createBrowserClient(supabaseUrl, supabaseAnonKey);
  }

  return browserSupabase;
}

export async function getBrowserUser() {
  const supabase = getBrowserSupabase();

  const {
    data: { user },
    error,
  } = await supabase.auth.getUser();

  if (error) {
    console.error('Error fetching browser user:', error);
    return null;
  }

  return user;
}

export async function getBrowserUserProfile(userId: string) {
  const supabase = getBrowserSupabase();

  const { data, error } = await supabase
    .from('users')
    .select('*')
    .eq('id', userId)
    .single();

  if (error) {
    console.error('Error fetching browser user profile:', error);
    return null;
  }

  return data;
}

// Backwards-compatible aliases expected by other files
export const getAuthUser = getBrowserUser;
export const getUserProfile = getBrowserUserProfile;
