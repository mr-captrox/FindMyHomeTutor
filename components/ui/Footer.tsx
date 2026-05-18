import { BookOpen, Globe, Share2, ExternalLink, Mail } from 'lucide-react';
import Link from 'next/link';

export default function Footer() {
  return (
    <footer className="bg-gray-900 text-gray-300">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-12">
          {/* Logo & Bio */}
          <div className="col-span-1 md:col-span-1">
            <div className="flex items-center gap-2 mb-6">
              <div className="bg-indigo-600 p-1.5 rounded-lg">
                <BookOpen className="w-5 h-5 text-white" />
              </div>
              <span className="text-xl font-black text-white tracking-tight">
                ETUITION
              </span>
            </div>
            <p className="text-sm leading-relaxed text-gray-400">
              The leading platform for connecting expert tutors with dedicated students. Empowering education through technology and personalized matching.
            </p>
          </div>

          {/* Quick Links */}
          <div>
            <h4 className="text-white font-bold mb-6">Quick Links</h4>
            <ul className="space-y-4 text-sm">
              <li><Link href="/" className="hover:text-indigo-400 transition-colors">Home</Link></li>
              <li><Link href="/tuitions" className="hover:text-indigo-400 transition-colors">Find Tutors</Link></li>
              <li><Link href="/dashboard/guardian" className="hover:text-indigo-400 transition-colors">Guardian Dashboard</Link></li>
              <li><Link href="/login" className="hover:text-indigo-400 transition-colors">Sign In</Link></li>
            </ul>
          </div>

          {/* Support */}
          <div>
            <h4 className="text-white font-bold mb-6">Support</h4>
            <ul className="space-y-4 text-sm">
              <li><Link href="#" className="hover:text-indigo-400 transition-colors">Help Center</Link></li>
              <li><Link href="#" className="hover:text-indigo-400 transition-colors">Safety Center</Link></li>
              <li><Link href="#" className="hover:text-indigo-400 transition-colors">Privacy Policy</Link></li>
              <li><Link href="#" className="hover:text-indigo-400 transition-colors">Terms of Service</Link></li>
            </ul>
          </div>

          {/* Social & Contact */}
          <div>
            <h4 className="text-white font-bold mb-6">Follow Us</h4>
            <div className="flex gap-4 mb-8">
              <Link href="#" className="w-10 h-10 bg-gray-800 rounded-full flex items-center justify-center hover:bg-indigo-600 hover:text-white transition-all">
                <Globe className="w-5 h-5" />
              </Link>
              <Link href="#" className="w-10 h-10 bg-gray-800 rounded-full flex items-center justify-center hover:bg-indigo-600 hover:text-white transition-all">
                <Share2 className="w-5 h-5" />
              </Link>
              <Link href="#" className="w-10 h-10 bg-gray-800 rounded-full flex items-center justify-center hover:bg-indigo-600 hover:text-white transition-all">
                <ExternalLink className="w-5 h-5" />
              </Link>
              <Link href="#" className="w-10 h-10 bg-gray-800 rounded-full flex items-center justify-center hover:bg-indigo-600 hover:text-white transition-all">
                <Mail className="w-5 h-5" />
              </Link>
            </div>
            <p className="text-sm text-gray-400">
              Email: support@etuition.com<br />
              Phone: +1 (555) 000-0000
            </p>
          </div>
        </div>

        <div className="mt-16 pt-8 border-t border-gray-800 text-center text-xs text-gray-500">
          © {new Date().getFullYear()} ETUITION Platform. All rights reserved. Built with ❤️ for Education.
        </div>
      </div>
    </footer>
  );
}
