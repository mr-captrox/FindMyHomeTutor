'use client';

import Link from 'next/link';
import { MapPin, DollarSign, MessageCircle, Clock, Video } from 'lucide-react';
import type { ApplicationStatus } from '@/types';

interface TutorApplicationCardProps {
  applicationId: string;
  posterId: string;
  subject: string;
  classLevel: string;
  salary: number;
  city: string;
  guardianName: string;
  status: ApplicationStatus;
  createdAt: string;
  hasInterview?: boolean;
}

export default function TutorApplicationCard({
  applicationId,
  subject,
  classLevel,
  salary,
  city,
  guardianName,
  status,
  createdAt,
  hasInterview = false,
}: TutorApplicationCardProps) {
  return (
    <div className="flex flex-col rounded-2xl border border-gray-100 bg-white p-6 shadow-sm hover:shadow-md transition-shadow">
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4 mb-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="text-xs font-bold uppercase tracking-wider text-indigo-500">
              {classLevel}
            </span>
            <span className="text-gray-300">•</span>
            <span className="text-xs font-medium text-gray-500">
              Applied on {new Date(createdAt).toLocaleDateString()}
            </span>
          </div>
          <h3 className="text-xl font-bold text-gray-900">{subject}</h3>
          <p className="text-sm font-medium text-gray-500 mt-1">
            Guardian: <span className="text-gray-700">{guardianName}</span>
          </p>
        </div>
        <div>
          <span
            className={`inline-flex items-center px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider ${
              status === 'CHATTING'
                ? 'bg-emerald-100 text-emerald-700'
                : status === 'PENDING'
                ? 'bg-amber-100 text-amber-700'
                : 'bg-red-100 text-red-700'
            }`}
          >
            {status}
          </span>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-4 text-sm text-gray-600 mb-6 border-y border-gray-50 py-3">
        <div className="flex items-center gap-1.5">
          <MapPin className="h-4 w-4 text-gray-400" />
          <span>{city}</span>
        </div>
        <div className="flex items-center gap-1.5">
          <DollarSign className="h-4 w-4 text-gray-400" />
          <span className="font-semibold text-gray-900">{Number(salary).toFixed(0)} BDT/mo</span>
        </div>
      </div>

      {status === 'CHATTING' && (
        hasInterview ? (
          <div className="mb-4 flex items-center gap-2 rounded-xl bg-emerald-50 border border-emerald-200/50 p-3 text-xs text-emerald-800">
            <span className="relative flex h-2 w-2">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
              <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
            </span>
            <span className="font-bold">Guardian started the interview! Join the call now.</span>
          </div>
        ) : (
          <div className="mb-4 flex items-center gap-2 rounded-xl bg-indigo-50 border border-indigo-200/50 p-3 text-xs text-indigo-800 animate-fadeIn">
            <span className="relative flex h-2 w-2">
              <span className="relative inline-flex rounded-full h-2 w-2 bg-indigo-500"></span>
            </span>
            <span>Guardian accepted! Open chat to agree on an interview time.</span>
          </div>
        )
      )}

      <div className="mt-auto pt-2">
        {status === 'CHATTING' ? (
          hasInterview ? (
            <Link
              href={`/interview/${applicationId}`}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-500 px-4 py-3 text-sm font-black text-white shadow-lg shadow-emerald-200 transition-all hover:bg-emerald-600 hover:shadow-xl active:scale-95 animate-pulse"
            >
              <Video className="h-5 w-5 shrink-0" />
              Join Video Call
            </Link>
          ) : (
            <Link
              href={`/chat/${applicationId}`}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-3 text-sm font-bold text-white shadow-md shadow-indigo-200 transition-all hover:bg-indigo-700 hover:shadow-lg active:scale-[0.98]"
            >
              <MessageCircle className="h-5 w-5 shrink-0" />
              Agree on Interview Time
            </Link>
          )
        ) : status === 'PENDING' ? (
          <div className="flex w-full items-center justify-center gap-2 rounded-xl bg-gray-50 border border-gray-100 px-4 py-3 text-sm font-semibold text-gray-400 cursor-not-allowed">
            <Clock className="h-5 w-5 shrink-0" />
            Waiting for Guardian...
          </div>
        ) : (
          <div className="flex w-full items-center justify-center gap-2 rounded-xl bg-gray-50 border border-gray-100 px-4 py-3 text-sm font-semibold text-gray-400 cursor-not-allowed">
            Application Declined
          </div>
        )}
      </div>
    </div>
  );
}
