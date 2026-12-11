# 🎓 FindMyHomeTutor - Two-Sided Matching Tuition Marketplace

FindMyHomeTutor is a production-grade, highly responsive web application built with **Django**, **PostgreSQL (Supabase)**, **Tailwind CSS**, **HTMX**, and **Daily.co**. It connects tutors with guardians through structured interview scheduling and live split-screen video interviews.

---

## 📸 Screenshots

### Landing page
![FindMyHomeTutor landing page](docs/screenshots/landing.jpg)

### Guardian dashboard
![Guardian dashboard](docs/screenshots/guardian-dashboard.jpg)

### Tutor job board
![Tutor job board](docs/screenshots/tutor-job-board.jpg)

### Structured chat & scheduling flow
![Structured chat and scheduling](docs/screenshots/tutor-chat-scheduling.jpg)

---

## 🛠 Tech Stack

* **Backend Framework:** Django 6 (session auth + Google OAuth via `django-allauth`)
* **Interactivity:** HTMX (Asynchronous HTML partial swaps & live job filtering)
* **Styling & Icons:** Tailwind CSS (dark-indigo aesthetics) + FontAwesome 6
* **Database:** PostgreSQL via `DATABASE_URL` (Supabase PostgreSQL in production, SQLite fallback locally)
* **Video Interviews:** Daily.co WebRTC rooms (with local camera preview fallback)

---

## 📁 Project Structure

```
FindMyHomeTutor/
├── core/                       # Django core application
│   ├── migrations/             # Database migration files
│   ├── services/               # External integrations & transactional matchmaking
│   │   ├── daily.py            # Daily.co private room & meeting token service
│   │   └── matchmaking.py      # Atomic state transitions, messaging & notifications
│   ├── templates/              # HTML templates (HTMX + Tailwind)
│   │   ├── account/            # Django Allauth login & signup templates
│   │   ├── components/         # Sidebar & topbar partials
│   │   ├── core/               # App-specific views (dashboards, job board, interview room)
│   │   ├── partials/           # HTMX partial layouts (e.g. applied badge)
│   │   ├── socialaccount/      # Google OAuth signup flow
│   │   ├── base.html           # Main layout shell with HTMX and Tailwind
│   │   └── partial_base.html   # HTMX partial swap shell
│   ├── admin.py                # Admin dashboard panels & tutor moderation actions
│   ├── context_processors.py   # HTMX base template switcher
│   ├── forms.py                # ModelForms for profiles, job posts, and scheduling
│   ├── middleware.py           # Role onboarding enforcement
│   ├── models.py               # Profile, Guardian/Tutor profiles, JobPost, Application, Message, Notification, Review schemas
│   ├── tests.py                # State machine, form validation, filter, and Daily.co tests
│   ├── urls.py                 # Core routing pathways
│   └── views.py                # Matching views & HTMX handlers
│
├── etuition_project/           # Django project configuration
│   ├── settings.py             # Settings, database, Daily.co, and Allauth config
│   └── urls.py                 # Root URL routing entries
│
├── manage.py                   # Django CLI tool entry point
├── requirements.txt            # Python package dependencies
└── README.md                   # Project documentation
```

---

## ⚙️ Quick Start

### 1. Install Dependencies & Set Up Environment Variables
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Configure `.env` (or environment variables) for PostgreSQL, Google OAuth, and Daily.co:

```bash
export DATABASE_URL="postgresql://postgres:[password]@db.[project-id].supabase.co:5432/postgres"
export GOOGLE_CLIENT_ID="your-google-client-id"
export GOOGLE_CLIENT_SECRET="your-google-client-secret"
export DAILY_API_KEY="your-daily-co-api-key"  # optional; enables live multi-party video rooms
export DJANGO_SECRET_KEY="your-production-secret-key"
export DJANGO_DEBUG="False"
export DJANGO_ALLOWED_HOSTS="your-domain.com"
```

### 2. Run Database Migrations
Run the migrations to sync the schema to your Supabase PostgreSQL database:

```bash
# Execute database migrations
python manage.py migrate
```

### 3. Create a Superuser
Create an administrator to access the admin backoffice panel:

```bash
python manage.py createsuperuser
```

### 4. Launch Local Development Server
```bash
python manage.py runserver localhost:8000
```

Open `http://localhost:8000/` (or `http://localhost:8000/login/`) to access the portal.

> For Google OAuth locally, ensure `http://localhost:8000/accounts/google/login/callback/` is listed in your Google Cloud Console **Authorized redirect URIs**.

---

## 🚀 Production Deployment (`findmyhometutor.com`)

The repository includes production configuration for **Render** (`render.yaml`), **Railway / Fly.io** (`Procfile`), **Gunicorn**, and **WhiteNoise** static asset compression:

1. **Build & Collect Static Assets:**
   ```bash
   pip install -r requirements.txt
   python manage.py collectstatic --noinput
   ```
2. **Environment Variables (see `.env.example`):**
   * `DJANGO_DEBUG=False`
   * `DJANGO_SECRET_KEY=<strong-random-key>`
   * `DJANGO_ALLOWED_HOSTS=findmyhometutor.com,www.findmyhometutor.com`
   * `DJANGO_CSRF_TRUSTED_ORIGINS=https://findmyhometutor.com,https://www.findmyhometutor.com`
   * `DATABASE_URL=<supabase-transaction-pooler-url>`
   * `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `DAILY_API_KEY`
3. **Google Cloud Console OAuth:**
   Add `https://findmyhometutor.com/accounts/google/login/callback/` and `https://www.findmyhometutor.com/accounts/google/login/callback/` to **Authorized redirect URIs**.
4. **Health Check:** Configure your platform health check path to `/healthz`.
