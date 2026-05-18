-- ============================================================================
-- ETUITION PLATFORM — Production Schema v2.0
-- Run this in the Supabase SQL Editor.
-- This script is idempotent: safe to run multiple times.
-- ============================================================================


-- ============================================================================
-- 0. EXTENSIONS
-- ============================================================================
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";


-- ============================================================================
-- 1. CUSTOM TYPES (ENUMS)
-- ============================================================================

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'user_role') THEN
    CREATE TYPE public.user_role AS ENUM ('tutor', 'guardian');
  END IF;

  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'poster_status') THEN
    CREATE TYPE public.poster_status AS ENUM ('OPEN', 'ON-HOLD', 'FILLED');
  END IF;

  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'application_status') THEN
    CREATE TYPE public.application_status AS ENUM ('PENDING', 'CHATTING', 'REJECTED');
  END IF;
END;
$$;


-- ============================================================================
-- 2. TABLES
-- ============================================================================

-- ---------------------------------------------------------------------------
-- 2a. PROFILES
-- Extends auth.users. One row per authenticated user.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.profiles (
  id          UUID        NOT NULL PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  full_name   TEXT,
  avatar_url  TEXT,
  role        public.user_role NOT NULL,
  city        TEXT        NOT NULL DEFAULT '',
  bio         TEXT,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE public.profiles IS
  'Extended user profile. Automatically created on new auth.users signup via trigger.';

-- ---------------------------------------------------------------------------
-- 2b. POSTERS
-- Job listings created by guardians.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.posters (
  id               UUID           NOT NULL PRIMARY KEY DEFAULT uuid_generate_v4(),
  guardian_id      UUID           NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  subject          TEXT           NOT NULL,
  class_level      TEXT           NOT NULL,
  salary           NUMERIC(10, 2) NOT NULL,
  city             TEXT           NOT NULL,
  location_details TEXT,
  status           public.poster_status NOT NULL DEFAULT 'OPEN',
  created_at       TIMESTAMPTZ    NOT NULL DEFAULT NOW(),
  updated_at       TIMESTAMPTZ    NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE public.posters IS
  'Tutoring job listings posted by guardians.';

CREATE INDEX IF NOT EXISTS idx_posters_guardian_id ON public.posters(guardian_id);
CREATE INDEX IF NOT EXISTS idx_posters_city        ON public.posters(city);
CREATE INDEX IF NOT EXISTS idx_posters_status      ON public.posters(status);

-- ---------------------------------------------------------------------------
-- 2c. APPLICATIONS
-- Tutors apply to open posters.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.applications (
  id         UUID                    NOT NULL PRIMARY KEY DEFAULT uuid_generate_v4(),
  poster_id  UUID                    NOT NULL REFERENCES public.posters(id) ON DELETE CASCADE,
  tutor_id   UUID                    NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  status     public.application_status NOT NULL DEFAULT 'PENDING',
  created_at TIMESTAMPTZ             NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ             NOT NULL DEFAULT NOW(),
  CONSTRAINT uq_application_per_poster_per_tutor UNIQUE (poster_id, tutor_id)
);

COMMENT ON TABLE public.applications IS
  'A tutor''s application to a guardian''s poster. One application per tutor per poster.';

CREATE INDEX IF NOT EXISTS idx_applications_poster_id ON public.applications(poster_id);
CREATE INDEX IF NOT EXISTS idx_applications_tutor_id  ON public.applications(tutor_id);
CREATE INDEX IF NOT EXISTS idx_applications_status    ON public.applications(status);

-- ---------------------------------------------------------------------------
-- 2d. INTERVIEWS
-- Created when a guardian accepts an application to chat (status → CHATTING).
-- The video room URL is stored here and shared by both parties.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.interviews (
  id                UUID        NOT NULL PRIMARY KEY DEFAULT uuid_generate_v4(),
  application_id    UUID        NOT NULL REFERENCES public.applications(id) ON DELETE CASCADE,
  room_url          TEXT        NOT NULL,
  tutor_confirmed   BOOLEAN     NOT NULL DEFAULT FALSE,
  guardian_confirmed BOOLEAN    NOT NULL DEFAULT FALSE,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CONSTRAINT uq_interview_per_application UNIQUE (application_id)
);

COMMENT ON TABLE public.interviews IS
  'Daily.co video room record. One interview per application. Both parties confirm hire here.';

CREATE INDEX IF NOT EXISTS idx_interviews_application_id ON public.interviews(application_id);

-- ---------------------------------------------------------------------------
-- 2e. MESSAGES
-- Real-time chat messages tied to an application (after status → CHATTING).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.messages (
  id             UUID        NOT NULL PRIMARY KEY DEFAULT uuid_generate_v4(),
  application_id UUID        NOT NULL REFERENCES public.applications(id) ON DELETE CASCADE,
  sender_id      UUID        NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  content        TEXT        NOT NULL CHECK (char_length(content) > 0),
  created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE public.messages IS
  'Chat messages between a tutor and guardian after an application is accepted.';

CREATE INDEX IF NOT EXISTS idx_messages_application_id ON public.messages(application_id);
CREATE INDEX IF NOT EXISTS idx_messages_sender_id      ON public.messages(sender_id);


-- ============================================================================
-- 3. TRIGGERS
-- ============================================================================

-- ---------------------------------------------------------------------------
-- 3a. Reusable updated_at trigger function
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.handle_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$;

-- Wire updated_at trigger to profiles
DROP TRIGGER IF EXISTS trg_profiles_updated_at ON public.profiles;
CREATE TRIGGER trg_profiles_updated_at
  BEFORE UPDATE ON public.profiles
  FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

-- Wire updated_at trigger to posters
DROP TRIGGER IF EXISTS trg_posters_updated_at ON public.posters;
CREATE TRIGGER trg_posters_updated_at
  BEFORE UPDATE ON public.posters
  FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

-- Wire updated_at trigger to applications
DROP TRIGGER IF EXISTS trg_applications_updated_at ON public.applications;
CREATE TRIGGER trg_applications_updated_at
  BEFORE UPDATE ON public.applications
  FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

-- ---------------------------------------------------------------------------
-- 3b. Auto-create profile on new auth.users signup
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
  INSERT INTO public.profiles (id, full_name, avatar_url, role, city)
  VALUES (
    NEW.id,
    -- Pull display name from OAuth metadata if available, else use email prefix
    COALESCE(NEW.raw_user_meta_data->>'full_name', split_part(NEW.email, '@', 1)),
    COALESCE(NEW.raw_user_meta_data->>'avatar_url', NULL),
    -- role must be set explicitly during onboarding; default to 'tutor' as a safe fallback
    'tutor',
    ''
  )
  ON CONFLICT (id) DO NOTHING;

  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_on_auth_user_created ON auth.users;
CREATE TRIGGER trg_on_auth_user_created
  AFTER INSERT ON auth.users
  FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();


-- ============================================================================
-- 4. ROW LEVEL SECURITY (RLS)
-- ============================================================================

-- Enable RLS on all tables
ALTER TABLE public.profiles     ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.posters      ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.applications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.interviews   ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.messages     ENABLE ROW LEVEL SECURITY;

-- Helper: reusable inline function to get the current user's role
-- (avoids a subquery on every policy, uses security definer to prevent RLS recursion)
CREATE OR REPLACE FUNCTION public.get_my_role()
RETURNS public.user_role
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT role FROM public.profiles WHERE id = auth.uid();
$$;

-- Helper: check if tutor has applied to poster (bypasses RLS recursion via security definer)
CREATE OR REPLACE FUNCTION public.tutor_has_applied(poster_id UUID, user_id UUID)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT EXISTS (
    SELECT 1 FROM public.applications
    WHERE poster_id = $1
      AND tutor_id = $2
  );
$$;

-- Helper: check if guardian owns poster (bypasses RLS recursion via security definer)
CREATE OR REPLACE FUNCTION public.guardian_owns_poster(poster_id UUID, user_id UUID)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT EXISTS (
    SELECT 1 FROM public.posters
    WHERE id = $1
      AND guardian_id = $2
  );
$$;


-- ============================================================================
-- 4a. PROFILES POLICIES
-- ============================================================================

-- Anyone authenticated can read any profile (needed for chat, card display, etc.)
DROP POLICY IF EXISTS "profiles: authenticated users can read all"  ON public.profiles;
CREATE POLICY "profiles: authenticated users can read all"
  ON public.profiles
  FOR SELECT
  TO authenticated
  USING (TRUE);

-- Users can only update their own profile row
DROP POLICY IF EXISTS "profiles: users can update own profile" ON public.profiles;
CREATE POLICY "profiles: users can update own profile"
  ON public.profiles
  FOR UPDATE
  TO authenticated
  USING  (id = auth.uid())
  WITH CHECK (id = auth.uid());

-- The handle_new_user() trigger needs to INSERT. It runs SECURITY DEFINER so it
-- bypasses RLS, but we add an explicit policy for direct inserts from setup forms.
DROP POLICY IF EXISTS "profiles: users can insert their own profile" ON public.profiles;
CREATE POLICY "profiles: users can insert their own profile"
  ON public.profiles
  FOR INSERT
  TO authenticated
  WITH CHECK (id = auth.uid());


-- ============================================================================
-- 4b. POSTERS POLICIES
-- ============================================================================

-- Any authenticated user can read OPEN posters or posters they applied to
DROP POLICY IF EXISTS "posters: anyone can read OPEN posters" ON public.posters;
CREATE POLICY "posters: anyone can read OPEN posters"
  ON public.posters
  FOR SELECT
  TO authenticated
  USING (
    status = 'OPEN'
    OR public.tutor_has_applied(id, auth.uid())
  );

-- Guardians can read ALL of their own posters (regardless of status)
DROP POLICY IF EXISTS "posters: guardians can read own posters" ON public.posters;
CREATE POLICY "posters: guardians can read own posters"
  ON public.posters
  FOR SELECT
  TO authenticated
  USING (guardian_id = auth.uid());

-- Guardians can create new posters (role check ensures non-guardians are blocked)
DROP POLICY IF EXISTS "posters: guardians can insert" ON public.posters;
CREATE POLICY "posters: guardians can insert"
  ON public.posters
  FOR INSERT
  TO authenticated
  WITH CHECK (
    guardian_id = auth.uid()
    AND public.get_my_role() = 'guardian'
  );

-- Guardians can update their own posters (e.g. change status to ON-HOLD/FILLED)
DROP POLICY IF EXISTS "posters: guardians can update own" ON public.posters;
CREATE POLICY "posters: guardians can update own"
  ON public.posters
  FOR UPDATE
  TO authenticated
  USING  (guardian_id = auth.uid())
  WITH CHECK (guardian_id = auth.uid());

-- Guardians can delete their own posters
DROP POLICY IF EXISTS "posters: guardians can delete own" ON public.posters;
CREATE POLICY "posters: guardians can delete own"
  ON public.posters
  FOR DELETE
  TO authenticated
  USING (guardian_id = auth.uid());


-- ============================================================================
-- 4c. APPLICATIONS POLICIES
-- ============================================================================

-- Tutors can read only their own applications
DROP POLICY IF EXISTS "applications: tutors can read own" ON public.applications;
CREATE POLICY "applications: tutors can read own"
  ON public.applications
  FOR SELECT
  TO authenticated
  USING (tutor_id = auth.uid());

-- Guardians can read all applications linked to their posters
DROP POLICY IF EXISTS "applications: guardians can read on own posters" ON public.applications;
CREATE POLICY "applications: guardians can read on own posters"
  ON public.applications
  FOR SELECT
  TO authenticated
  USING (
    public.guardian_owns_poster(poster_id, auth.uid())
  );

-- Tutors can submit an application (one per poster, enforced by UNIQUE constraint)
DROP POLICY IF EXISTS "applications: tutors can insert" ON public.applications;
CREATE POLICY "applications: tutors can insert"
  ON public.applications
  FOR INSERT
  TO authenticated
  WITH CHECK (
    tutor_id = auth.uid()
    AND public.get_my_role() = 'tutor'
  );

-- Guardians can update application status (e.g. PENDING → CHATTING / REJECTED)
DROP POLICY IF EXISTS "applications: guardians can update on own posters" ON public.applications;
CREATE POLICY "applications: guardians can update on own posters"
  ON public.applications
  FOR UPDATE
  TO authenticated
  USING (
    public.guardian_owns_poster(poster_id, auth.uid())
  )
  WITH CHECK (
    public.guardian_owns_poster(poster_id, auth.uid())
  );


-- ============================================================================
-- 4d. INTERVIEWS POLICIES
-- ============================================================================

-- Both the tutor and guardian linked via the application can read the interview
DROP POLICY IF EXISTS "interviews: participants can read" ON public.interviews;
CREATE POLICY "interviews: participants can read"
  ON public.interviews
  FOR SELECT
  TO authenticated
  USING (
    EXISTS (
      SELECT 1
      FROM public.applications a
      WHERE a.id = interviews.application_id
        AND (
          a.tutor_id = auth.uid()
          OR EXISTS (
            SELECT 1 FROM public.posters p
            WHERE p.id = a.poster_id
              AND p.guardian_id = auth.uid()
          )
        )
    )
  );

-- Guardians can create the interview record (triggered by "Accept to Chat")
DROP POLICY IF EXISTS "interviews: guardians can insert" ON public.interviews;
CREATE POLICY "interviews: guardians can insert"
  ON public.interviews
  FOR INSERT
  TO authenticated
  WITH CHECK (
    EXISTS (
      SELECT 1
      FROM public.applications a
      JOIN public.posters p ON p.id = a.poster_id
      WHERE a.id = interviews.application_id
        AND p.guardian_id = auth.uid()
    )
  );

-- Both participants can update their own confirmation flag
DROP POLICY IF EXISTS "interviews: participants can update confirmations" ON public.interviews;
CREATE POLICY "interviews: participants can update confirmations"
  ON public.interviews
  FOR UPDATE
  TO authenticated
  USING (
    EXISTS (
      SELECT 1
      FROM public.applications a
      WHERE a.id = interviews.application_id
        AND (
          a.tutor_id = auth.uid()
          OR EXISTS (
            SELECT 1 FROM public.posters p
            WHERE p.id = a.poster_id
              AND p.guardian_id = auth.uid()
          )
        )
    )
  )
  WITH CHECK (
    EXISTS (
      SELECT 1
      FROM public.applications a
      WHERE a.id = interviews.application_id
        AND (
          a.tutor_id = auth.uid()
          OR EXISTS (
            SELECT 1 FROM public.posters p
            WHERE p.id = a.poster_id
              AND p.guardian_id = auth.uid()
          )
        )
    )
  );


-- ============================================================================
-- 4e. MESSAGES POLICIES
-- ============================================================================

-- Both tutor and guardian of an application can read messages
DROP POLICY IF EXISTS "messages: participants can read" ON public.messages;
CREATE POLICY "messages: participants can read"
  ON public.messages
  FOR SELECT
  TO authenticated
  USING (
    EXISTS (
      SELECT 1
      FROM public.applications a
      WHERE a.id = messages.application_id
        AND (
          a.tutor_id = auth.uid()
          OR EXISTS (
            SELECT 1 FROM public.posters p
            WHERE p.id = a.poster_id
              AND p.guardian_id = auth.uid()
          )
        )
    )
  );

-- Only a verified participant of the application can send messages
DROP POLICY IF EXISTS "messages: participants can insert" ON public.messages;
CREATE POLICY "messages: participants can insert"
  ON public.messages
  FOR INSERT
  TO authenticated
  WITH CHECK (
    sender_id = auth.uid()
    AND EXISTS (
      SELECT 1
      FROM public.applications a
      WHERE a.id = messages.application_id
        AND (
          a.tutor_id = auth.uid()
          OR EXISTS (
            SELECT 1 FROM public.posters p
            WHERE p.id = a.poster_id
              AND p.guardian_id = auth.uid()
          )
        )
    )
  );


-- ============================================================================
-- 5. ENABLE REALTIME
-- ============================================================================
-- Enable Supabase Realtime publication for the chat and interview tables.
-- Run this once; safe to re-run.

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_publication_tables
    WHERE pubname = 'supabase_realtime' AND tablename = 'messages'
  ) THEN
    ALTER PUBLICATION supabase_realtime ADD TABLE public.messages;
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_publication_tables
    WHERE pubname = 'supabase_realtime' AND tablename = 'interviews'
  ) THEN
    ALTER PUBLICATION supabase_realtime ADD TABLE public.interviews;
  END IF;
END;
$$;


-- ============================================================================
-- END OF SCHEMA
-- ============================================================================
