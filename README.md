# Etuition - Tuition Matchmaking Platform

A production-ready Next.js 14 application for matching tutors with guardians seeking personalized tutoring services. Built with TypeScript, Supabase, Tailwind CSS, and Daily.co for video interviews.

## 📋 Quick Start

```bash
# 1. Setup environment variables
cp .env.local.example .env.local
# Edit .env.local with your Supabase and Daily.co keys

# 2. Run Supabase schema
# Copy content from schema.sql and run in Supabase SQL Editor

# 3. Start development server
npm run dev
```

Visit `http://localhost:3000` to see the app.

## 📁 Project Structure

```
etuition/
├── app/
│   ├── (auth)/              # Authentication (login, setup)
│   ├── (dashboard)/         # Guardian dashboard
│   ├── posters/             # Job feed for tutors
│   ├── interview/           # Video interview rooms
│   ├── actions/             # Server actions
│   ├── components/          # Client components
│   └── page.tsx             # Landing page
│
├── lib/
│   ├── supabase.ts          # Supabase client
│   ├── types.ts             # TypeScript types
│   └── toast.ts             # Notifications
│
└── schema.sql               # Database schema
```

## 🛠 Tech Stack

- **Framework:** Next.js 14 with App Router
- **Language:** TypeScript
- **Database:** Supabase (PostgreSQL)
- **Auth:** Supabase Auth (Email + Google OAuth)
- **Video:** Daily.co
- **Styling:** Tailwind CSS + shadcn/ui
- **Icons:** Lucide React

## ⚙️ Setup Instructions

### 1. Create Supabase Project

1. Go to [supabase.com](https://supabase.com)
2. Create a new project
3. Note your `Project URL` and `Anon Key` from Settings → API

### 2. Configure Environment Variables

Create `.env.local`:

```
NEXT_PUBLIC_SUPABASE_URL=your_url
NEXT_PUBLIC_SUPABASE_ANON_KEY=your_anon_key
SUPABASE_SERVICE_ROLE_KEY=your_service_role_key
NEXT_PUBLIC_DAILY_API_KEY=your_daily_key
NEXT_PUBLIC_APP_URL=http://localhost:3000
```

### 3. Setup Database

1. In Supabase, go to SQL Editor
2. Create new query
3. Copy all content from `schema.sql`
4. Paste and run

### 4. Enable Google OAuth (Optional)

1. In Supabase: Authentication → Providers → Google
2. Add OAuth credentials from [Google Cloud Console](https://console.cloud.google.com)

### 5. Setup Daily.co

1. Go to [daily.co](https://daily.co)
2. Create account
3. Get API key from Dashboard → Settings
4. Add to `.env.local`

### 6. Start Development

```bash
npm install
npm run dev
```

## 🚀 Features

### Guardian Features
- ✅ Post tutoring positions
- ✅ View applications
- ✅ Video interviews
- ✅ Hire tutors

### Tutor Features
- ✅ Browse positions by city
- ✅ Apply to positions
- ✅ Video interviews
- ✅ Get hired

### Core
- ✅ Google OAuth
- ✅ City-based matching
- ✅ Real-time video calls
- ✅ Secure RLS policies
- ✅ TypeScript

## 📚 Core Pages

| Route | Component | Access |
|-------|-----------|--------|
| `/` | Landing page | Public |
| `/auth/login` | Sign in | Public |
| `/auth/setup` | Profile setup | Auth required |
| `/posters` | Job feed | Tutors only |
| `/dashboard/guardian` | Guardian dashboard | Guardians only |
| `/interview/[id]` | Video room | Authenticated users |

## 🔐 Security

- **RLS (Row Level Security):** Data access controlled at database level
- **Server Actions:** All mutations happen server-side
- **Type Safety:** Full TypeScript coverage
- **Environment Variables:** Secrets never exposed to client

## 🆘 Troubleshooting

**Missing Supabase credentials error**
- Verify `.env.local` exists
- Check keys are copied correctly (no extra spaces)
- Restart dev server

**User not found**
- Complete profile setup after login
- Check `/auth/setup` ran successfully

**RLS policy error**
- Verify you're logged in
- Check user role matches page requirements

**Daily.co room error**
- Verify API key is correct
- Check Daily.co account is active
- App uses fallback URL if fails

## 📡 API Reference

### Server Actions

**`applyToPoster(posterId, tutorId)`**
- File: `app/actions/apply.ts`
- Creates application

**`acceptToChat(applicationId, posterId)`**
- File: `app/actions/acceptToChat.ts`
- Creates interview room, updates poster to "on-hold"

**`confirmHire(interviewId, userRole)`**
- File: `app/actions/hire.ts`
- Confirms hire, marks poster as "filled" when both confirm

## 🗄️ Database Schema

### tables
- `users` - User profiles (extends auth.users)
- `posters` - Tutoring positions
- `applications` - Tutor applications to posters
- `interviews` - Video interview sessions

[See schema.sql for full details]

## 🚀 Deployment

### Deploy to Vercel

```bash
# Push to GitHub
git add .
git commit -m "Initial commit"
git push origin main

# Then in Vercel:
# 1. Import project from GitHub
# 2. Add environment variables
# 3. Deploy
```

## 📖 Learn More

- [Next.js Docs](https://nextjs.org/docs)
- [Supabase Docs](https://supabase.com/docs)
- [Daily.co Docs](https://developers.daily.co)
- [Tailwind CSS](https://tailwindcss.com)

## 📝 Next Steps

To extend this platform:

1. **Add Guardian Post Creation** - Form to create tutoring positions
2. **Add Messaging** - Chat between tutor and guardian
3. **Add Reviews** - After hire completion
4. **Add Payments** - Stripe integration
5. **Add Analytics** - Track successful matches
6. **Email Notifications** - Send alerts for new applications

## 📄 License

MIT

---

**Built with ❤️ for education. Happy tutoring! 🎓**
