import { Play, Search, ArrowRight } from 'lucide-react';
import Link from 'next/link';

export default function HeroSection() {
  return (
    <section className="relative overflow-hidden bg-gradient-to-br from-indigo-900 via-indigo-800 to-blue-900 py-24 sm:py-32">
      {/* Decorative background elements */}
      <div className="absolute top-0 left-0 w-full h-full overflow-hidden z-0">
        <div className="absolute -top-[10%] -left-[10%] w-[40%] h-[60%] bg-indigo-500/20 rounded-full blur-3xl animate-pulse"></div>
        <div className="absolute -bottom-[10%] -right-[10%] w-[50%] h-[70%] bg-blue-500/20 rounded-full blur-3xl animate-pulse delay-700"></div>
      </div>

      <div className="relative z-10 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="text-center">
          <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-indigo-500/10 border border-indigo-400/20 text-indigo-200 text-xs font-bold mb-8 uppercase tracking-widest animate-bounce">
            <span className="w-2 h-2 rounded-full bg-indigo-400"></span>
            #1 Tuition Platform in the Country
          </div>
          
          <h1 className="text-5xl sm:text-7xl font-black text-white mb-8 tracking-tight leading-tight">
            Find the <span className="text-transparent bg-clip-text bg-gradient-to-r from-indigo-300 to-blue-200">Perfect Tutor</span> <br />
            for Your Learning Journey
          </h1>
          
          <p className="text-lg sm:text-xl text-indigo-100/80 mb-12 max-w-3xl mx-auto leading-relaxed">
            Connect with certified professionals who specialize in personalized education. From mathematics to languages, find the expert you need today.
          </p>

          <div className="flex flex-col sm:flex-row items-center justify-center gap-6">
            <Link 
              href="/tuitions" 
              className="group flex items-center gap-3 px-8 py-4 bg-white text-indigo-900 font-black rounded-2xl hover:bg-indigo-50 transition-all hover:scale-105 active:scale-95 shadow-xl shadow-indigo-950/20"
            >
              Browse Tuitions
              <ArrowRight className="w-5 h-5 group-hover:translate-x-1 transition-transform" />
            </Link>
            
            <Link 
              href="#" 
              className="flex items-center gap-4 px-6 py-4 bg-gray-900/50 backdrop-blur-md border border-white/10 text-white font-bold rounded-2xl hover:bg-gray-900/70 transition-all"
            >
              <div className="bg-indigo-600 p-1.5 rounded-lg">
                <Play className="w-5 h-5 fill-white" />
              </div>
              <div className="text-left">
                <div className="text-[10px] opacity-60 uppercase font-black tracking-widest">Available on</div>
                <div className="text-sm">Google Play Store</div>
              </div>
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
