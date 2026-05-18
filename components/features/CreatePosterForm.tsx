'use client';

import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useRouter } from 'next/navigation';
import { Loader2, BookOpen, MapPin, GraduationCap, DollarSign, FileText, CheckCircle2, AlertCircle } from 'lucide-react';
import { createPoster } from '@/app/actions/posters';

// ─────────────────────────────────────────────────────────────────────────────
// Zod Schema — mirrors CreatePosterInput on the server
// ─────────────────────────────────────────────────────────────────────────────
const posterSchema = z.object({
  subject: z
    .string()
    .min(2, 'Subject must be at least 2 characters.')
    .max(100, 'Subject must be under 100 characters.'),

  class_level: z
    .string()
    .min(2, 'Class level must be at least 2 characters.')
    .max(80, 'Class level must be under 80 characters.'),

  city: z
    .string()
    .min(2, 'City must be at least 2 characters.')
    .max(80, 'City must be under 80 characters.'),

  location_details: z
    .string()
    .max(300, 'Location details must be under 300 characters.')
    .optional()
    .default(''),

  salary: z.preprocess(
    (val) => parseFloat(String(val)),
    z
      .number({ message: 'Salary must be a valid number.' })
      .min(1, 'Salary must be greater than 0.')
      .max(1_000_000, 'Salary value is too large.')
  ),
});

type PosterFormValues = z.infer<typeof posterSchema>;

// ─────────────────────────────────────────────────────────────────────────────
// Sub-components
// ─────────────────────────────────────────────────────────────────────────────
function FieldError({ message }: { message?: string }) {
  if (!message) return null;
  return (
    <p className="mt-1.5 flex items-center gap-1.5 text-xs font-medium text-red-500">
      <AlertCircle className="h-3.5 w-3.5 shrink-0" />
      {message}
    </p>
  );
}

function Label({ htmlFor, children }: { htmlFor: string; children: React.ReactNode }) {
  return (
    <label
      htmlFor={htmlFor}
      className="mb-1.5 block text-sm font-semibold text-gray-700"
    >
      {children}
    </label>
  );
}

const inputBase =
  'w-full rounded-xl border border-gray-200 bg-gray-50 px-4 py-3 text-sm text-gray-900 placeholder-gray-400 ' +
  'transition-all duration-150 ' +
  'focus:border-indigo-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/20 ' +
  'disabled:cursor-not-allowed disabled:opacity-50';

const inputError =
  'border-red-400 bg-red-50/40 focus:border-red-500 focus:ring-red-500/20';

// ─────────────────────────────────────────────────────────────────────────────
// Toast Banner (lightweight — no external library needed)
// ─────────────────────────────────────────────────────────────────────────────
type BannerState =
  | { type: 'success'; message: string }
  | { type: 'error';   message: string }
  | null;

function Banner({ state }: { state: BannerState }) {
  if (!state) return null;

  const isSuccess = state.type === 'success';
  return (
    <div
      role="alert"
      className={`flex items-start gap-3 rounded-xl border px-4 py-3 text-sm font-medium ${
        isSuccess
          ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
          : 'border-red-200 bg-red-50 text-red-700'
      }`}
    >
      {isSuccess
        ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
        : <AlertCircle   className="mt-0.5 h-4 w-4 shrink-0 text-red-500" />}
      <span>{state.message}</span>
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Main Component
// ─────────────────────────────────────────────────────────────────────────────
export default function CreatePosterForm() {
  const router = useRouter();
  const [banner, setBanner] = useState<BannerState>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
  } = useForm<PosterFormValues, any, PosterFormValues>({
    resolver: zodResolver(posterSchema) as never,
    defaultValues: {
      subject:          '',
      class_level:      '',
      city:             '',
      location_details: '',
      salary:           undefined,
    },
  });

  const onSubmit = async (data: PosterFormValues) => {
    setBanner(null);

    const result = await createPoster({
      subject:          data.subject,
      class_level:      data.class_level,
      city:             data.city,
      location_details: data.location_details ?? '',
      salary:           data.salary,
    });

    if (!result.success) {
      setBanner({ type: 'error', message: result.error });
      return;
    }

    setBanner({ type: 'success', message: 'Your tuition post has been published!' });
    reset();
    // Soft redirect after short delay so user sees the success banner
    setTimeout(() => router.push('/dashboard/guardian'), 1500);
  };

  return (
    <form
      onSubmit={handleSubmit(onSubmit)}
      noValidate
      className="space-y-6"
    >
      {/* Banner */}
      <Banner state={banner} />

      {/* Row 1: Subject */}
      <div>
        <Label htmlFor="subject">
          <span className="flex items-center gap-1.5">
            <BookOpen className="h-4 w-4 text-indigo-500" />
            Subject
          </span>
        </Label>
        <input
          id="subject"
          type="text"
          placeholder="e.g. Mathematics, English Literature"
          disabled={isSubmitting}
          {...register('subject')}
          className={`${inputBase} ${errors.subject ? inputError : ''}`}
        />
        <FieldError message={errors.subject?.message} />
      </div>

      {/* Row 2: Class Level */}
      <div>
        <Label htmlFor="class_level">
          <span className="flex items-center gap-1.5">
            <GraduationCap className="h-4 w-4 text-indigo-500" />
            Class / Grade Level
          </span>
        </Label>
        <input
          id="class_level"
          type="text"
          placeholder="e.g. Class 9, HSC 2nd Year, A-Levels"
          disabled={isSubmitting}
          {...register('class_level')}
          className={`${inputBase} ${errors.class_level ? inputError : ''}`}
        />
        <FieldError message={errors.class_level?.message} />
      </div>

      {/* Row 3: City + Salary (side by side on md+) */}
      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <div>
          <Label htmlFor="city">
            <span className="flex items-center gap-1.5">
              <MapPin className="h-4 w-4 text-indigo-500" />
              City
            </span>
          </Label>
          <input
            id="city"
            type="text"
            placeholder="e.g. Dhaka, Chattogram"
            disabled={isSubmitting}
            {...register('city')}
            className={`${inputBase} ${errors.city ? inputError : ''}`}
          />
          <FieldError message={errors.city?.message} />
        </div>

        <div>
          <Label htmlFor="salary">
            <span className="flex items-center gap-1.5">
              <DollarSign className="h-4 w-4 text-indigo-500" />
              Monthly Salary (BDT)
            </span>
          </Label>
          <input
            id="salary"
            type="number"
            min={1}
            step="any"
            placeholder="e.g. 8000"
            disabled={isSubmitting}
            {...register('salary')}
            className={`${inputBase} ${errors.salary ? inputError : ''}`}
          />
          <FieldError message={errors.salary?.message} />
        </div>
      </div>

      {/* Row 4: Location Details */}
      <div>
        <Label htmlFor="location_details">
          <span className="flex items-center gap-1.5">
            <FileText className="h-4 w-4 text-indigo-500" />
            Location Details
            <span className="ml-1 text-xs font-normal text-gray-400">(optional)</span>
          </span>
        </Label>
        <textarea
          id="location_details"
          rows={3}
          placeholder="e.g. Near Gulshan 2, must be comfortable working indoors..."
          disabled={isSubmitting}
          {...register('location_details')}
          className={`${inputBase} resize-none ${errors.location_details ? inputError : ''}`}
        />
        <FieldError message={errors.location_details?.message} />
      </div>

      {/* Submit */}
      <button
        id="submit-poster-btn"
        type="submit"
        disabled={isSubmitting}
        className={`
          relative w-full rounded-xl px-6 py-3.5 text-sm font-bold text-white
          transition-all duration-200
          ${isSubmitting
            ? 'cursor-not-allowed bg-indigo-400'
            : 'bg-indigo-600 shadow-md shadow-indigo-200 hover:bg-indigo-700 hover:shadow-lg hover:shadow-indigo-200 active:scale-[0.98]'
          }
        `}
      >
        {isSubmitting ? (
          <span className="flex items-center justify-center gap-2">
            <Loader2 className="h-4 w-4 animate-spin" />
            Publishing your post…
          </span>
        ) : (
          'Publish Tuition Post'
        )}
      </button>
    </form>
  );
}
