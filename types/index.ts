// =============================================================================
// ETUITION — Global Type Definitions  (types/index.ts)
// Single source of truth. Schema v2.0 — synced with schema.sql
// Never import from /lib/types.ts — that file is kept for backwards compatibility only.
// =============================================================================

// ---------------------------------------------------------------------------
// Enums — mirror the Postgres enum values exactly
// ---------------------------------------------------------------------------

export type UserRole         = 'tutor' | 'guardian';
export type PosterStatus     = 'OPEN' | 'ON-HOLD' | 'FILLED';
export type ApplicationStatus = 'PENDING' | 'CHATTING' | 'REJECTED';

// ---------------------------------------------------------------------------
// Database Row Types — match the column names in schema.sql
// ---------------------------------------------------------------------------

export interface Profile {
  id:          string;
  full_name:   string | null;
  avatar_url:  string | null;
  role:        UserRole;
  city:        string;
  bio:         string | null;
  created_at:  string;
  updated_at:  string;
}

export interface Poster {
  id:               string;
  guardian_id:      string;
  subject:          string;
  class_level:      string;
  salary:           number;
  city:             string;
  location_details: string | null;
  status:           PosterStatus;
  created_at:       string;
  updated_at:       string;
}

export interface Application {
  id:         string;
  poster_id:  string;
  tutor_id:   string;
  status:     ApplicationStatus;
  created_at: string;
  updated_at: string;
}

export interface Interview {
  id:                 string;
  application_id:     string;
  room_url:           string;
  tutor_confirmed:    boolean;
  guardian_confirmed: boolean;
  created_at:         string;
}

export interface Message {
  id:             string;
  application_id: string;
  sender_id:      string;
  content:        string;
  created_at:     string;
}

// ---------------------------------------------------------------------------
// Joined / Enriched UI Types — for Supabase select() with relations
// ---------------------------------------------------------------------------

export interface PosterWithGuardian extends Poster {
  profiles?: Profile | null;
}

export interface ApplicationWithDetails extends Application {
  profiles?: Profile | null;           // tutor profile
  posters?:  PosterWithGuardian | null;
  interviews?: Interview[];
}

export interface InterviewWithDetails extends Interview {
  applications?: Application & {
    posters?:   Poster   | null;
    profiles?:  Profile  | null;       // tutor profile
  };
}

// ---------------------------------------------------------------------------
// Component Prop Types
// ---------------------------------------------------------------------------

export type TuitionCardProps = {
  code:           string;
  studentGender:  string;
  institute:      string;
  classLevel:     string;
  medium:         string;
  subjects:       string;
  days:           string;
  time:           string;
  salary:         string;
  location:       string;
};

// ---------------------------------------------------------------------------
// Server Action Return Type — use this for every action return value
// ---------------------------------------------------------------------------

export type ActionResult<T = void> =
  | { success: true;  data?: T }
  | { success: false; error: string };
