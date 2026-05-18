# 🎓 Etuition - Real-Time Tuition Matchmaking Platform

Etuition is a production-grade, highly responsive Next.js web application designed to connect tutors with guardians seeking personalized educational services. Built with a modern, dynamic, and polished Tailwind CSS interface, the platform features robust matchmaking, instant messaging, and a fully integrated video interview environment.

---

## 🚀 Key Features

### 📬 Guardian Dashboard
* **Create Tuition Ads:** Form to post new tutoring positions with custom requirements (subject, class, medium, salary).
* **Manage Applicants:** Review active tutor profiles, accept profiles to chat, or schedule interviews.
* **Confirm Hire:** Finalize contracts directly inside the video interview call page.

### 🎓 Tutor Dashboard
* **Dynamic Job Board:** Search, filter, and apply to tuition listings in real-time.
* **Active Status Trackers:** Monitor accepted, pending, or scheduled application states with smart notifications.
* **Unified Flow:** Agree on schedules via chat, join video calls, and sign final agreements.

### 💬 Real-Time & Video Core
* **Real-Time WebSocket Chat:** Responsive direct messaging driven by **Supabase WebSockets (Realtime Postgres channels)**.
* **WebRTC Video Rooms:** One-click instant WebRTC room creation powered by the **Daily.co API**.
* **Synchronized Action States:** Shared confirmations (hiring and calling status updates) propagate across panels instantly.

---

## 🛠 Tech Stack

* **Frontend Framework:** Next.js 16.2.6 (Turbopack, App Router)
* **Language:** TypeScript (Strictly typed, global single source of truth)
* **Database & Realtime:** Supabase (PostgreSQL with Row Level Security)
* **Video Communications:** Daily.co WebRTC Rooms
* **Styling & Icons:** Tailwind CSS (curated high-contrast HSL scales) + Lucide Icons
* **State Syncing:** Real-time write-ahead-log replication via WebSockets

---

## 📁 Project Structure

```
etuition/
├── app/
│   ├── (auth)/              # Authentication pages (Login, Setup)
│   ├── (dashboard)/         # Dashboard routes for guardians and tutors
│   ├── actions/             # Standard server-side database mutations
│   ├── api/                 # Endpoint handlers (Daily.co WebRTC generator)
│   ├── chat/                # Real-time WebSocket chat room [applicationId]
│   ├── interview/           # WebRTC video room & contract manager [applicationId]
│   ├── posters/             # Job creation and tutor browse boards
│   ├── tuitions/            # Job board search and listing filter feed
│   └── layout.tsx           # Global CSS layout and providers
│
├── components/
│   ├── features/            # Feature-focused stateful client interfaces
│   └── ui/                  # Presentational UI components (Hero, Navbar, etc.)
│
├── lib/
│   ├── supabase.ts          # Singleton browser Supabase helper
│   ├── supabase-server.ts   # Server-side Supabase and Auth client instances
│   └── toast.ts             # High-contrast reactive notify alerts
│
├── types/
│   └── index.ts             # Global TS interfaces mirroring schema.sql
│
└── schema.sql               # Loop-free PostgreSQL tables, indexes & RLS policies
```

---

## ⚙️ Quick Start

### 1. Configure Local Environment
Create `.env.local` in the root directory:

```env
NEXT_PUBLIC_SUPABASE_URL=https://your-supabase-url.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=your-anon-api-key
NEXT_PUBLIC_DAILY_API_KEY=your-daily-co-private-key
NEXT_PUBLIC_APP_URL=http://localhost:3000
```

### 2. Prepare Database Schema
1. Open your [Supabase SQL Editor](https://supabase.com/dashboard).
2. Copy and paste the entire contents of [schema.sql](file:///Users/captrox/Study/Github/etuition/schema.sql).
3. Execute the script to instantiate all tables, index registers, RLS policies, and recursion-proof functions.

### 3. Launch Development Server
```bash
# Install dependencies
npm install

# Start Next.js development server (Turbopack)
npm run dev
```

Go to `http://localhost:3000` to preview.

---

## 🔐 Security & Database Architecture

Etuition prioritizes security and performance at the database tier using **PostgreSQL Row Level Security (RLS)**:

* **Recursion-Proof Helpers:** Standard database relations often encounter circular dependencies. Etuition breaks this using `SECURITY DEFINER` helper functions (`tutor_has_applied` and `guardian_owns_poster`) that bypass RLS lookups internally to guarantee zero RLS crashes.
* **WebSocket Decoupling:** Chat (`messages`) and video call (`interviews`) systems are independent of `posters` table queries, allowing instant data streaming even when listings transition to `'ON-HOLD'`.
* **Page-Level Protection:** Pages check backend session roles strictly before rendering client scripts.

---

## 📡 Core API Reference (Server Actions)

### Applications Management (`app/actions/applications.ts`)
* **`applyToPoster(posterId)`**: Submits a tutor application for a specific listing.
* **`acceptToChat(applicationId)`**: Transition application status to `'CHATTING'` and creates the initial chat room.

### Real-Time Chat Engine (`app/actions/sendMessage.ts`)
* **`sendMessage(applicationId, content)`**: Inserts a new secure text message into the messages table, immediately triggering the WebSocket broadcaster.

### WebRTC Interview & Contract Sign-off (`app/actions/interview.ts`)
* **`createInterview(applicationId)`**: Queries or instantiates a unique private WebRTC room via Daily.co.
* **`confirmHire(interviewId)`**: Registers confirmation inputs. Once both the tutor and the guardian submit, the poster state automatically locks to `'FILLED'`.

---

## 📄 License

Distributed under the MIT License. See `LICENSE` for more information.

**Built with ❤️ for education. Happy matchmaking! 🎓**
