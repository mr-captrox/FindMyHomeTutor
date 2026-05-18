import { MapPin, BookOpen, DollarSign, Calendar } from 'lucide-react';
import type { PosterWithGuardian } from '@/types';

// ─────────────────────────────────────────────────────────────────────────────
// Props — accepts a real DB poster row (+ optional guardian profile join)
// and a children slot for the ApplyButton (keeps this component a Server Component)
// ─────────────────────────────────────────────────────────────────────────────
interface PosterCardProps {
  poster:   PosterWithGuardian;
  children?: React.ReactNode; // slot for <ApplyButton />
}

// ─────────────────────────────────────────────────────────────────────────────
// Helpers
// ─────────────────────────────────────────────────────────────────────────────
function StatusBadge({ status }: { status: string }) {
  const map: Record<string, string> = {
    OPEN:     'bg-emerald-50 text-emerald-700 border-emerald-200',
    'ON-HOLD': 'bg-amber-50 text-amber-700 border-amber-200',
    FILLED:   'bg-gray-100 text-gray-500 border-gray-200',
  };
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wider ${
        map[status] ?? 'bg-gray-100 text-gray-500 border-gray-200'
      }`}
    >
      {status}
    </span>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Component
// ─────────────────────────────────────────────────────────────────────────────
export default function PosterCard({ poster, children }: PosterCardProps) {
  const guardianName =
    poster.profiles?.full_name ||
    poster.profiles?.bio ||
    'Guardian';

  const timeAgo = new Intl.RelativeTimeFormat('en', { numeric: 'auto' }).format(
    Math.round(
      (new Date(poster.created_at).getTime() - Date.now()) / (1000 * 60 * 60 * 24)
    ),
    'day'
  );

  return (
    <article className="group flex flex-col rounded-2xl border border-gray-100 bg-white shadow-sm transition-all duration-200 hover:-translate-y-0.5 hover:shadow-xl hover:shadow-indigo-100/40">
      {/* ── Card Top Bar ────────────────────────────────────────────────── */}
      <div className="flex items-start justify-between border-b border-gray-50 px-5 pt-5 pb-4">
        <div className="min-w-0 flex-1">
          <h3 className="truncate text-base font-black text-gray-900 group-hover:text-indigo-600 transition-colors">
            {poster.subject}
          </h3>
          <p className="mt-0.5 text-xs text-gray-400">{timeAgo}</p>
        </div>
        <StatusBadge status={poster.status} />
      </div>

      {/* ── Meta Grid ───────────────────────────────────────────────────── */}
      <div className="flex-1 px-5 py-4">
        <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
          <div className="flex items-center gap-2 text-gray-600">
            <BookOpen className="h-4 w-4 shrink-0 text-indigo-400" />
            <span className="truncate font-medium">{poster.class_level}</span>
          </div>
          <div className="flex items-center gap-2 text-gray-600">
            <DollarSign className="h-4 w-4 shrink-0 text-indigo-400" />
            <span className="font-bold text-indigo-600">
              {Number(poster.salary).toLocaleString()} BDT
            </span>
          </div>
          <div className="col-span-2 flex items-center gap-2 text-gray-500">
            <MapPin className="h-4 w-4 shrink-0 text-gray-400" />
            <span className="truncate text-xs">
              {poster.city}
              {poster.location_details ? ` — ${poster.location_details}` : ''}
            </span>
          </div>
        </dl>

        {/* Guardian info */}
        {poster.profiles && (
          <div className="mt-4 flex items-center gap-2.5">
            <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-indigo-100 text-xs font-black text-indigo-600 uppercase">
              {guardianName.charAt(0)}
            </div>
            <div>
              <p className="text-[11px] font-semibold text-gray-500">Posted by</p>
              <p className="text-xs font-bold text-gray-700">{guardianName}</p>
            </div>
          </div>
        )}
      </div>

      {/* ── CTA slot ────────────────────────────────────────────────────── */}
      <div className="border-t border-gray-50 px-5 pb-5 pt-4">
        {children}
      </div>
    </article>
  );
}
