# HerAscend (formerly SkillHer) — Progress Tracker

## Current Status
- **Current Phase:** Phase 0 — Audit
- **Current Task:** Phase 0 Audit complete; awaiting user approval to start Phase 1
- **Next Step:** Upon user approval, begin **Phase 1: Rename to HerAscend** (Task 1.1: Rename Django project package `skillher/` → `herascend/` and update `manage.py`, `Procfile`, `build.sh`, `wsgi.py`, `asgi.py`, `settings.py`, `urls.py`, then Task 1.2: Rename brand references in templates, prompts, and docs)
- **Stopped At:** End of Phase 0 Audit (awaiting approval before Phase 1)

---

## Task Checklist

### Phase 0: Audit
- [x] Read all code, `image.svg`, and all `.md` files
- [x] Run Django checks, template compilation, route checks, and `runserver` smoke test
- [x] Audit main flow steps (done / partial / missing)
- [x] List all bugs and save `MASTER_PROMPT.md` and `PROGRESS.md`

### Phase 1: Rename to HerAscend
- [ ] Rename Django package `skillher/` → `herascend/` (`settings.py`, `wsgi.py`, `asgi.py`, `urls.py`, `manage.py`, `Procfile`, `build.sh`) keeping `core` app and DB table names
- [ ] Rename brand references in page titles, navbar, templates, AI prompts, and `.md` docs (noting Render/GitHub manual steps for user)

### Phase 2: Fix
- [ ] Remove `db.sqlite3` from Git tracking (`git rm --cached`) and keep ignored in `.gitignore` (after confirming test-only contents with user)
- [ ] Fix `SECRET_KEY` (no fallback in production when `DEBUG=False`) and `DATABASE_URL` PostgreSQL configuration
- [ ] Fix `logs/django.log` startup crash when `DEBUG=True`, default `DEBUG` / `SECURE_SSL_REDIRECT` local behavior, `LOGIN_URL`, and missing `static/` dir warning
- [ ] Fix dark mode on `500.html` (and missing `403.html` / unauthenticated `404.html` link)
- [ ] Fix existing broken routes/templates (`recommendations.html` `TemplateSyntaxError`, `learning_roadmap` `NoReverseMatch`, `LogoutView` POST form, `home.html` & `profile.html` broken HTML/classes) and handle AI/API errors gracefully without crashing

### Phase 3: Main Flow (End to End)
- [ ] Step 1: Registration (name, unique email, password, email verification)
- [ ] Step 2: Profile (education, interests, career goals, experience level) + skill assessment flow
- [ ] Step 3: Server-side input validation (completeness, format checks, clear errors)
- [ ] Step 4a: YouTube Data API service (title, thumbnail, channel, link, safeSearch=strict, caching, error handling)
- [ ] Step 4b: Wikipedia API service (short skill summary, source link, proper `User-Agent`, caching, error handling)
- [ ] Step 4c: NSDC / Skill India service (check official public API; if none, admin-managed model + seed data with official links and `last_verified` dates)
- [ ] Step 5: Groq analysis service (`GROQ_MODEL` env var default `openai/gpt-oss-120b`, no retired Llama models, JSON schema validation, allow only retrieved links, no PII sent)
- [ ] Step 6: Skill recommendations (top skills, reasons, skill gaps, DB persistence with `batch_id`)
- [ ] Step 7: Learning roadmap (week-by-week DB model, attached retrieved resources, mark-as-complete)
- [ ] Step 8: Career guidance (job roles, growth paths, SDG 4, 5, 8 links, AI disclaimer)
- [ ] Step 9: Dashboard result display (skills, progress, resources, guidance)

### Phase 4: Features and Pages
- [ ] Pages & routes: home, register, login, forgot/reset password, profile, settings, assessment, assessment history, recommendations, roadmap, resources, bookmarks, career guidance, dashboard, privacy, 403, 404, 500
- [ ] View, edit, and delete assessments (with owner checks)
- [ ] History, delete, and regenerate recommendations and roadmaps (`batch_id`)
- [ ] Bookmarks, watched videos, search, filter, pagination
- [ ] Loading state on generate button & double-submit prevention
- [ ] Change password and delete account (with confirmation)
- [ ] Django admin registration for all models
- [ ] Mobile hamburger menu in existing style + responsive pages
- [ ] Loading, empty, success, and error states + basic accessibility (ARIA, focus, labels)

### Phase 5: Security
- [ ] Password hashing with Django defaults and validators
- [ ] `HttpOnly`, `Secure`, `SameSite` session & CSRF cookies with expiry, HTTPS headers, `SECURE_PROXY_SSL_HEADER`
- [ ] Owner checks on every user record
- [ ] SQL injection & XSS protection (no unsafe HTML rendering of AI/API text; URL scheme validation)
- [ ] Shared cache/DB-backed rate limits across workers: login, password reset, AI generation (1 per 2 min per user)
- [ ] PII scrubbing: never send name or email to Groq

### Phase 6: Load and Scalability
- [ ] Stateless app; tune Gunicorn workers, threads, and timeout for Render plan
- [ ] DB connection reuse & health checks (`conn_health_checks=True`), indexes, eliminate N+1 queries
- [ ] Shared cache for YouTube & Wikipedia results (no private data shared between users)
- [ ] Timeouts, bounded retries with backoff, graceful 429/quota & partial-source failure handling
- [ ] WhiteNoise compressed static files, `loading="lazy"` on thumbnails, `/health/` endpoint
- [ ] Locust load tests with mocked APIs (10, 50, 100 users); verify <1s p95 on normal pages at 50 users and <1% errors; record results & bottlenecks

### Phase 7: Delivery
- [ ] Comprehensive tests (auth, permissions, validation, API mocks, full end-to-end flow)
- [ ] Central error handling, logging, migrations, seed data (`NSDC`/Skill India), backup guide
- [ ] `README.md`, `.env.example`, Render deployment guide, updated flow diagram (`image.svg`)
- [ ] Verify env vars (`SECRET_KEY`, `DATABASE_URL`, `GROQ_API_KEY`, `GROQ_MODEL`, `YOUTUBE_API_KEY`, `ALLOWED_HOSTS`, `DEBUG`, SMTP settings)
- [ ] Run `python manage.py check --deploy` and fix all warnings

---

## Completed Work
- **2026-12-12 — Phase 0: Audit**
  - Files created: `MASTER_PROMPT.md`, `PROGRESS.md`
  - Read all source files (`manage.py`, `Procfile`, `build.sh`, `requirements.txt`, `.gitignore`, `skillher/*`, `core/*`, `core/templates/*`, `core/migrations/*`), `image.svg`, and all `.md` files (`ABSTRACT.md`, `PROJECT_OBJECTIVES.md`, `enhancements.md`, `LITERATURE_REVIEW_SKILLHER.md`).
  - Ran `manage.py check`, `manage.py check --deploy`, `manage.py showmigrations`, `manage.py test`, template compilation checks, Django test `Client` route checks, `db.sqlite3` inspection, and `runserver` smoke test.

---

## Main Flow Audit (Phase 3 Steps 1–9)
1. **Registration** (`name`, unique `email`, `password`, email verification): **PARTIAL** — `RegisterView` + `BootstrapUserCreationForm` only collect `username` + password; `register.html` renders an `email` input that the form ignores; no name, unique email, or email verification.
2. **Profile & Skill Assessment**: **PARTIAL** — `Profile` has `bio`, `career_goal`, `experience_level` (missing `education`, `interests`); registration goes to `dashboard` → `profile` without onboarding into assessment. `SkillAssessment` exists (`skill_name`, `self_rated_level`, `years_of_experience`, `confidence_level`, `frequency_use`, `formal_training`, `primary_goal`, `proficiency`).
3. **Input Validation**: **PARTIAL** — Basic Django `ModelForm` validation only; `Profile` fields are all `blank=True`; missing server-side completeness/format checks.
4. **Resource Retrieval** (YouTube Data API, Wikipedia API, NSDC/Skill India): **MISSING** — None implemented.
5. **Groq Analysis**: **PARTIAL** — Calls Groq in `recommendations` and `learning_roadmap` with hardcoded retired-style Llama model `llama-3.3-70b-versatile` (not `GROQ_MODEL` / `openai/gpt-oss-120b`), no retrieved resource grounding, no link allowlist validation, no timeout/retries/rate-limiting.
6. **Skill Recommendations**: **PARTIAL** — Stores 5 `Recommendation` rows (`source='groq_analysis'`) and deletes all prior ones on each run; lacks `batch_id`, top skills/reasons structure, and template crashes with `TemplateSyntaxError`.
7. **Learning Roadmap**: **PARTIAL** — Stored in `request.session['learning_roadmap']` instead of DB; checkboxes have no persistence; POST redirects to wrong URL name `'learning_roadmap'`; GET "Refresh Roadmap" link does not regenerate.
8. **Career Guidance** (job roles, growth paths, SDG 4/5/8 links, AI disclaimer): **MISSING** — None implemented.
9. **Result Display (Dashboard)**: **PARTIAL** — Shows stats, assessment progress bars, recent activity (`href="#"`), and quick actions; lacks resources, roadmap progress, and career guidance; crashes on current `db.sqlite3` due to unapplied migration `0003`.

---

## Known Bugs
1. **Startup crash with `DEBUG=True`** (`skillher/settings.py:166-172`): `LOGGING` file handler writes to `BASE_DIR / 'logs/django.log'`, causing `FileNotFoundError` because `logs/` does not exist.
2. **Local HTTP `runserver` 301 redirect** (`skillher/settings.py:28,138`): `DEBUG` defaults to `False` and `SECURE_SSL_REDIRECT = not DEBUG`, redirecting local HTTP requests to HTTPS.
3. **Hardcoded `SECRET_KEY` fallback** (`skillher/settings.py:25`): Falls back to `'django-insecure-fallback-key-for-dev-only'` even when `DEBUG=False` (`security.W009`).
4. **Missing `static/` directory warning** (`skillher/settings.py:122-124`): `staticfiles.W004` warning.
5. **Missing `LOGIN_URL`** (`skillher/settings.py`): `@login_required` redirects to `/accounts/login/` (404) instead of `/login/`.
6. **Missing deploy security settings** (`skillher/settings.py`): No `SECURE_HSTS_SECONDS` (`security.W004`), no explicit session/CSRF `HttpOnly`/`SameSite`/`AGE`, no `SECURE_PROXY_SSL_HEADER`.
7. **`db.sqlite3` tracked in Git & out-of-sync schema**: Tracked despite `.gitignore` and missing migration `0003_skillassessment_proficiency`, causing `OperationalError` on `/dashboard/` and `/roadmap/`. Contains 17 test users, 3 profiles, 24 assessments, 0 recommendations.
8. **`recommendations.html` `TemplateSyntaxError`** (`core/templates/recommendations.html:141`): Invalid Django template filters `|replace` and `|int`.
9. **`recommendations.html:181` CSS typo**: `hover-bg-[var(--border)]/50`.
10. **`home.html:31,49` malformed HTML**: `<h2>... </p>` mismatch and extra stray `</div>`.
11. **`profile.html:20` broken class**: `border-[var(--var(--border))`.
12. **`register.html:29-42` dead email field**: Form has no `email` field so submitted email is dropped.
13. **`assessment.html:135` checkbox state**: `formal_training` does not retain checked state on form error.
14. **`base.html` missing mobile menu & broken logout**: Nav links hidden below `md` with no mobile menu; logout uses `<a href>` (GET), which fails with `405` on Django 5.2; no navbar link to `/roadmap/`.
15. **`dashboard.html:91` dead link**: "See all" points to `href="#"`.
16. **`learning_roadmap.html` issues**: "Refresh Roadmap" is a GET link, checkboxes are non-persistent, step cards hardcode `bg-white` (breaks dark mode).
17. **`500.html` dark mode broken**: Has toggle button & JS, lacks `[data-theme="dark"]` CSS and `.button-primary` styles. Missing `403.html`; `404.html` sends unauthenticated users to `dashboard`.
18. **`core/views.py:481` `NoReverseMatch`**: `redirect('learning_roadmap')` instead of `'roadmap'`.
19. **`core/views.py:231-293` invalid `source` value**: Saves `source='groq_analysis'` while `Recommendation.SOURCE_CHOICES` only defines `'groq_ai'`.
20. **`core/views.py:220` destructive overwrite**: Deletes all user recommendations on every generation.
21. **`core/views.py:181,421` hardcoded Groq model**: Uses `"llama-3.3-70b-versatile"` instead of `GROQ_MODEL` env var (`openai/gpt-oss-120b`).
22. **`core/views.py:457` session-only roadmap**: Lost when session expires/rotates.
23. **`core/tests.py` empty**: 0 tests exist.
24. **Docs & diagram drift**: `image.svg` and `LITERATURE_REVIEW_SKILLHER.md` describe React + DRF + JWT instead of Django templates + Tailwind CDN + PostgreSQL, and still use `SkillHer`.
25. **Pre-existing git working tree note**: `repo_status.md` was already deleted in working tree before Phase 0 began.

---

## Decisions
- Keep the `core` app name and existing database table names (`core_profile`, `core_skillassessment`, `core_recommendation`) during the Phase 1 rename to `herascend`, per Master Prompt.
- Preserve the existing UI design, colors, fonts (`Caveat` + system UI), layout, Light ("Sunset Gradient") and Dark ("Moon/Liquid Glass") themes, and CSS variables in `base.html`.
- Use `openai/gpt-oss-120b` as the default `GROQ_MODEL` (no retired Llama models).
- Check NSDC / Skill India for an official public API during Phase 3; if none exists, use an admin-managed model with verified official links and `last_verified` dates (no scraping).

---

## Setup Commands
> **Note:** System `python3` currently has `Django 4.2.30` and `dj-database-url 1.3.0`, while `requirements.txt` pins `Django==5.2.1` and `dj-database-url==2.2.0`. Create/use a virtual environment with `requirements.txt` for parity with Render.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export DEBUG=True
python manage.py migrate
python manage.py runserver
```
