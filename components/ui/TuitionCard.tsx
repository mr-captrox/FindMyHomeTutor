import { MapPin, BookOpen, Clock, Calendar, CreditCard, ArrowRight } from 'lucide-react';
import type { TuitionCardProps } from '@/types';

export default function TuitionCard(props: TuitionCardProps) {
  return (
    <div className="group bg-white dark:bg-gray-800 rounded-3xl p-6 border border-gray-100 dark:border-gray-700 hover:shadow-2xl hover:shadow-indigo-100 transition-all hover:-translate-y-1">
      {/* Card Header */}
      <div className="flex justify-between items-start mb-6">
        <div className="bg-indigo-50 text-indigo-700 px-3 py-1 rounded-lg text-xs font-black tracking-widest uppercase">
          #{props.code}
        </div>
        <div className={`px-3 py-1 rounded-lg text-xs font-bold ${
          props.studentGender.toLowerCase() === 'female' 
            ? 'bg-pink-50 text-pink-600' 
            : 'bg-blue-50 text-blue-600'
        }`}>
          {props.studentGender} Student
        </div>
      </div>

      <h3 className="text-xl font-black text-gray-900 dark:text-white mb-2 group-hover:text-indigo-600 transition-colors">
        {props.subjects}
      </h3>
      
      <div className="flex items-center gap-2 text-sm text-gray-500 mb-6">
        <MapPin className="w-4 h-4" />
        {props.location}
      </div>

      {/* Grid Details */}
      <div className="grid grid-cols-2 gap-y-4 gap-x-2 mb-8">
        <div className="flex items-center gap-2 text-xs text-gray-600 dark:text-gray-400">
          <BookOpen className="w-4 h-4 text-indigo-400" />
          <span className="font-medium">{props.classLevel} ({props.medium})</span>
        </div>
        <div className="flex items-center gap-2 text-xs text-gray-600 dark:text-gray-400">
          <Calendar className="w-4 h-4 text-indigo-400" />
          <span className="font-medium">{props.days}</span>
        </div>
        <div className="flex items-center gap-2 text-xs text-gray-600 dark:text-gray-400">
          <Clock className="w-4 h-4 text-indigo-400" />
          <span className="font-medium">{props.time}</span>
        </div>
        <div className="flex items-center gap-2 text-xs text-gray-600 dark:text-gray-400">
          <CreditCard className="w-4 h-4 text-indigo-400" />
          <span className="font-black text-indigo-600">{props.salary}</span>
        </div>
      </div>

      {/* Footer / CTA */}
      <div className="pt-6 border-t border-gray-50 dark:border-gray-700 flex items-center justify-between">
        <div className="text-[10px] text-gray-400 font-bold uppercase tracking-widest">
          Posted 2h ago
        </div>
        <button className="flex items-center gap-2 px-5 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-bold rounded-xl transition-all group-hover:shadow-lg group-hover:shadow-indigo-200">
          Apply to Interview
          <ArrowRight className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
}
