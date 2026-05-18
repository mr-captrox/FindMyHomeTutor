# PROJECT_STATE.md - Etuition AI Continuity System

## 🚀 Tech Stack & Versions
- **Framework:** Next.js 16.2.6 (App Router)
- **Language:** TypeScript 5.x
- **Styling:** Tailwind CSS 4.x
- **Database:** Supabase (PostgreSQL)
- **Authentication:** Supabase Auth (Email + Google OAuth)
- **Video/Real-time:** Daily.co (Video Calls) & Supabase Real-time (Chat)
- **Form Management:** React Hook Form + Zod
- **Icons:** Lucide React

## ⚖️ Strict Coding Rules
1. **Architecture:** Strict separation between Client and Server. Use Server Components by default.
2. **Mutations:** Always use **Next.js Server Actions** for database mutations (located in `/app/actions`).
3. **Data Fetching:** Prefer Server-side fetching in Page components.
4. **Typing:** No `any`. Strict TypeScript interfaces for all database models (defined in `/types/index.ts`).
5. **Styling:** No inline CSS. Use utility-first Tailwind classes only. Maintain a premium, modern aesthetic.
6. **Validation:** Use **Zod** for schema validation (forms and API responses).
7. **Git:** Use Semantic Commits (e.g., `feat:`, `fix:`, `docs:`, `refactor:`).

## 📊 Current Progress Tracking

### Core Features
- [x] **Authentication:** Supabase Auth integration (Email/Google).
- [x] **Profile System:** User roles (Guardian/Tutor) and city-based profiles.
- [x] **Job Board (Posters):**
    - [x] Guardian Poster Creation Form (Subject, City, Budget).
    - [x] Tutor Job Feed (Filtered by city matching).
- [x] **Matching Loop:**
    - [x] Tutor Application system.
    - [x] Guardian "Accept to Chat" workflow.
- [x] **Real-Time Communication:**
    - [x] 1-on-1 Chat Interface between Tutor and Guardian.
    - [x] Real-time message synchronization via Supabase.
- [x] **Video Interviews:**
    - [x] "Start Video Interview" trigger in chat.
    - [x] Daily.co room generation and synchronization.
- [x] **Hiring & Completion:**
    - [x] Hire confirmation system.
    - [x] Poster status update to 'filled' (FILLED).
- [ ] **Payments:** (Pending) Stripe integration.
- [ ] **Reviews:** (Pending) Post-interview rating system.

## 📁 Workspace Architecture (Production — Phase 2 Complete)

```
etuition/
├── app/                          # Next.js App Router (routing + Server Components ONLY)
│   ├── (auth)/                   # Auth route group
│   │   ├── login/page.tsx
│   │   └── setup/page.tsx
│   ├── (dashboard)/
│   │   ├── dashboard/guardian/page.tsx
│   │   ├── dashboard/tutor/page.tsx
│   │   └── dashboard/page.tsx     # Role-based redirect dispatcher
│   ├── actions/                  # ★ THE BACKEND — Server Actions (mutations only)
│   │   ├── acceptToChat.ts
│   │   ├── apply.ts
│   │   ├── createPoster.ts
│   │   ├── dashboard.ts          # Consolidated dashboard actions (acceptApplicant)
│   │   ├── hire.ts
│   │   ├── interview.ts          # Consolidated interview actions (createInterview, confirmHire)
│   │   ├── posters.ts
│   │   ├── sendMessage.ts
│   │   └── startInterview.ts
│   ├── api/                      # ★ THE BACKEND — Route Handlers (webhooks/external APIs)
│   │   └── daily/room/route.ts   # Daily.co room creation webhook
│   ├── chat/[applicationId]/page.tsx
│   ├── interview/[applicationId]/page.tsx
│   ├── posters/
│   │   ├── create/page.tsx
│   │   └── page.tsx
│   ├── tuitions/                 # Tutor job board / feed
│   │   └── page.tsx
│   ├── layout.tsx
│   ├── page.tsx
│   └── globals.css
├── components/                   # ★ ALL REUSABLE COMPONENTS (outside /app)
│   ├── ui/                       # Dumb/presentational components (Server Components)
│   │   ├── Navbar.tsx
│   │   ├── Footer.tsx
│   │   ├── HeroSection.tsx
│   │   ├── TuitionCard.tsx
│   │   ├── PosterCard.tsx
│   │   └── tabs.tsx              # Custom premium lightweight tab components
│   └── features/                 # Smart/interactive components (Client Components)
│       ├── AcceptToChatButton.tsx
│       ├── ApplyButton.tsx
│       ├── ConfirmHireButton.tsx
│       ├── CreatePosterForm.tsx
│       ├── SignOutButton.tsx
│       ├── StartInterviewButton.tsx
│       ├── TuitionSearchFilter.tsx
│       ├── TutorApplicationCard.tsx
│       └── VideoRoom.tsx
├── lib/                          # Utilities & Supabase client initialization
│   ├── supabase.ts               # Browser client
│   ├── supabase-server.ts        # Server client (cookies)
│   └── toast.ts
├── types/
│   └── index.ts                  # ★ SINGLE SOURCE OF TRUTH for all TypeScript types
├── public/
├── PROJECT_STATE.md              # AI Continuity System
└── schema.sql                    # Supabase database schema
```

## 🛠 GitHub & Hosting Protocol
- **Repository:** Hosted on GitHub.
- **Deployment:** Vercel (Auto-deploy on `main` branch).
- **Environment:** `.env.local` for development; Vercel Environment Variables for production.
- **Rules:** Never commit secrets. Always update `PROJECT_STATE.md` after major feature completions.

---
*Last Updated: 2026-05-18 22:58*
