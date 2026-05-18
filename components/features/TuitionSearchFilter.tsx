'use client';

import { useCallback, useEffect, useState, useTransition } from 'react';
import { useRouter, usePathname, useSearchParams } from 'next/navigation';
import { MapPin, GraduationCap, RotateCcw, SlidersHorizontal } from 'lucide-react';

// ─────────────────────────────────────────────────────────────────────────────
// Static filter options — extend as needed
// ─────────────────────────────────────────────────────────────────────────────
const CITIES = [
  'Dhaka', 'Chattogram', 'Sylhet', 'Rajshahi',
  'Khulna', 'Barisal', 'Rangpur', 'Mymensingh',
] as const;

const CLASS_LEVELS = [
  'Class 1', 'Class 2', 'Class 3', 'Class 4', 'Class 5',
  'Class 6', 'Class 7', 'Class 8', 'Class 9', 'Class 10',
  'SSC', 'HSC 1st Year', 'HSC 2nd Year',
  'O-Level', 'A-Level',
  'Undergraduate', 'Graduate',
] as const;

// ─────────────────────────────────────────────────────────────────────────────
// Shared input styling
// ─────────────────────────────────────────────────────────────────────────────
const selectCls =
  'block w-full appearance-none rounded-xl border border-gray-200 bg-gray-50 ' +
  'py-2.5 pl-10 pr-8 text-sm text-gray-700 ' +
  'transition-all focus:border-indigo-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/20 ' +
  'disabled:cursor-not-allowed disabled:opacity-50 cursor-pointer';

// ─────────────────────────────────────────────────────────────────────────────
// Component
// ─────────────────────────────────────────────────────────────────────────────
export default function TuitionSearchFilter() {
  const router     = useRouter();
  const pathname   = usePathname();
  const searchParams = useSearchParams();

  const [isPending, startTransition] = useTransition();

  // Initialise from URL so the UI is in sync on page load / back-navigation
  const [city,       setCity]       = useState(searchParams.get('city')        ?? '');
  const [classLevel, setClassLevel] = useState(searchParams.get('class_level') ?? '');

  // Keep local state in sync if the user navigates back/forward
  useEffect(() => {
    setCity(searchParams.get('city') ?? '');
    setClassLevel(searchParams.get('class_level') ?? '');
  }, [searchParams]);

  // ── URL builder ────────────────────────────────────────────────────────────
  const applyFilters = useCallback(
    (nextCity: string, nextClass: string) => {
      const params = new URLSearchParams(searchParams.toString());

      if (nextCity)  params.set('city', nextCity);
      else           params.delete('city');

      if (nextClass) params.set('class_level', nextClass);
      else           params.delete('class_level');

      startTransition(() => {
        router.push(`${pathname}?${params.toString()}`);
      });
    },
    [pathname, router, searchParams]
  );

  const handleCityChange = (value: string) => {
    setCity(value);
    applyFilters(value, classLevel);
  };

  const handleClassChange = (value: string) => {
    setClassLevel(value);
    applyFilters(city, value);
  };

  const handleReset = () => {
    setCity('');
    setClassLevel('');
    startTransition(() => router.push(pathname));
  };

  const hasFilters = city !== '' || classLevel !== '';

  return (
    <div className="w-full rounded-2xl border border-gray-100 bg-white p-4 shadow-sm">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        {/* ── Label ─────────────────────────────────────────────────────── */}
        <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-widest text-gray-400 sm:w-auto">
          <SlidersHorizontal className="h-3.5 w-3.5" />
          Filter
        </div>

        {/* ── City ──────────────────────────────────────────────────────── */}
        <div className="relative flex-1">
          <MapPin className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
          <select
            id="filter-city"
            value={city}
            onChange={(e) => handleCityChange(e.target.value)}
            disabled={isPending}
            className={selectCls}
            aria-label="Filter by city"
          >
            <option value="">All Cities</option>
            {CITIES.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
          {/* Custom caret */}
          <span className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-gray-400">▾</span>
        </div>

        {/* ── Class Level ────────────────────────────────────────────────── */}
        <div className="relative flex-1">
          <GraduationCap className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
          <select
            id="filter-class-level"
            value={classLevel}
            onChange={(e) => handleClassChange(e.target.value)}
            disabled={isPending}
            className={selectCls}
            aria-label="Filter by class level"
          >
            <option value="">All Class Levels</option>
            {CLASS_LEVELS.map((cl) => (
              <option key={cl} value={cl}>{cl}</option>
            ))}
          </select>
          <span className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-gray-400">▾</span>
        </div>

        {/* ── Reset ─────────────────────────────────────────────────────── */}
        {hasFilters && (
          <button
            id="filter-reset-btn"
            onClick={handleReset}
            disabled={isPending}
            className="flex shrink-0 items-center gap-1.5 rounded-xl border border-gray-200 px-4 py-2.5 text-sm font-semibold text-gray-500 transition-all hover:border-red-300 hover:text-red-500 disabled:opacity-50"
            aria-label="Clear all filters"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset
          </button>
        )}

        {/* ── Pending shimmer ────────────────────────────────────────────── */}
        {isPending && (
          <span className="shrink-0 text-xs font-medium text-indigo-500 animate-pulse">
            Updating…
          </span>
        )}
      </div>

      {/* Active filter chips */}
      {hasFilters && (
        <div className="mt-3 flex flex-wrap gap-2">
          {city && (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700">
              <MapPin className="h-3 w-3" />
              {city}
            </span>
          )}
          {classLevel && (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700">
              <GraduationCap className="h-3 w-3" />
              {classLevel}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
