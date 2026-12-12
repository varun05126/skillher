# HerAscend (formerly SkillHer) — Progress Tracker

## Current Status
- **Current Phase:** Phase 3 — Load and Scalability (Code complete on `completion`; awaiting user approval to install Locust for local 10/50/100 load tests)
- **Current Task:** Pre-Phase 3 proxy/admin-login security fixes + Phase 3 Gunicorn, `/health/`, Neon connection reuse, DB indexes, and `locustfile.py` complete
- **Next Step:** Upon user approval to install `locust`, run 10/50/100-user local load tests (against local SQLite + mocked APIs) and record real p95 & error rates; otherwise proceed to Phase 4 (Delivery)
- **Stopped At:** End of Phase 3 code & tests on branch `completion` (52/52 tests passing; Locust not yet installed)

---

## Task Checklist

### Phase 0: Audit
- [x] Read all code, `image.svg`, and all `.md` files
- [x] Run Django checks, template compilation, route checks, and `runserver` smoke test
- [x] Audit main flow steps (done / partial / missing)
- [x] List all bugs and save `MASTER_PROMPT.md` and `PROGRESS.md`

### Phase 1: Rename to HerAscend
- [x] Rename Django package `skillher/` → `herascend/` (`settings.py`, `wsgi.py`, `asgi.py`, `urls.py`, `manage.py`, `Procfile`, `build.sh` verified) keeping `core` app and `core_*` DB table names
- [x] Rename brand references in page titles, navbar, templates, AI prompts, `image.svg`, and `.md` docs (Render/GitHub changes documented for user before merging to `main`)

### Phase 2: Fix
- [x] Remove `db.sqlite3` from Git tracking (`git rm --cached`) and keep ignored in `.gitignore` (backed up to `/Users/malthumkarvarun/skillher_db_backup_20261212.sqlite3`)
- [x] Fix `SECRET_KEY` (no fallback in production when `DEBUG=False`) and `DATABASE_URL` PostgreSQL configuration
- [x] Fix `logs/django.log` startup crash when `DEBUG=True`, load `.env` via `python-dotenv`, `LOGIN_URL`, `SECURE_PROXY_SSL_HEADER`, and `staticfiles.W004`
- [x] Fix dark mode on `500.html`, `404.html` home link, and add `403.html`
- [x] Fix broken routes/templates (`recommendations.html` `TemplateSyntaxError`, `learning_roadmap` `NoReverseMatch` & dark mode card & POST refresh, `LogoutView` POST form, `home.html`, `profile.html`, `assessment.html`, `login.html`, `dashboard.html`) and handle Groq API errors safely with regression tests

### Phase 3: Main Flow (End to End)
- [x] Step 1: Registration (name, unique email, password, email verification, console email backend locally, existing users not locked out)
- [x] Step 2: Profile (education, interests, career goals, experience level) + skill assessment flow
- [x] Step 3: Server-side input validation (completeness, format checks, clear errors)
- [x] Step 4a: YouTube Data API service (title, thumbnail, channel, link, `safeSearch=strict`, DB caching, error handling)
- [x] Step 4b: Wikipedia API service (short skill summary, source link, proper `User-Agent`, DB caching, real call verified)
- [x] Step 4c: NSDC / Skill India service (confirmed no open public API; admin-managed `SkillIndiaResource` model + migration `0007` seeding 6 verified official links with `last_verified` dates)
- [x] Step 5: Groq analysis (`GROQ_MODEL` default `openai/gpt-oss-120b`, no retired Llama models, JSON schema validation, allow only retrieved links, no PII sent)
- [x] Step 6: Skill recommendations (top skills, reasons, skill gaps, DB persistence with `batch_id`, history preserved)
- [x] Step 7: Learning roadmap (week-by-week DB model, attached retrieved resources, mark-as-complete, history preserved)
- [x] Step 8: Career guidance (job roles, growth paths, SDG 4, 5, 8 links, AI disclaimer)
- [x] Step 9: Dashboard result display (skills, roadmap progress, resources, guidance)
- [x] Loading state & no-double-submit on generate buttons + cross-worker 1-per-2-min AI rate limit (`AIRateLimit`)

### Phase 4: Features and Pages
- [x] Pages & routes: home, register, login, forgot/reset password, profile, settings, assessment, assessment history, recommendations, roadmap, resources, bookmarks, career guidance, dashboard, privacy, 403, 404, 500
- [x] View, edit, and delete assessments (with owner checks)
- [x] History, delete, and regenerate recommendations and roadmaps (`batch_id`)
- [x] Bookmarks, watched videos, search, filter, pagination
- [x] Loading state on generate button & double-submit prevention
- [x] Change password and delete account (with confirmation)
- [x] Django admin registration for all models
- [x] Mobile hamburger menu in existing style + responsive pages
- [x] Loading, empty, success, and error states + basic accessibility (ARIA, focus, labels)
- [x] `EMAIL_VERIFICATION_REQUIRED` env flag (default `True`)

### Phase 5: Security
- [x] Password hashing with Django defaults and validators
- [x] `HttpOnly`, `Secure`, `SameSite` session & CSRF cookies with expiry, HSTS (`3600s` short duration first), HTTPS headers, `SECURE_PROXY_SSL_HEADER`
- [x] Owner checks on every user record (tested with two users)
- [x] SQL injection & XSS protection (no unsafe HTML rendering of AI/API text; URL scheme validation)
- [x] Shared DB-backed rate limits across workers: login, registration, resend, password reset (`RequestRateLimit`), and AI generation (`AIRateLimit`, 1 per 2 min per user)
- [x] PII scrubbing: never send name or email to Groq; hardened `email-relay/api/send.js`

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
- **2026-12-12 — Pre-Phase 3 Security Fixes & Phase 3 Load/Scalability (branch `completion`)**
  - Fixed `get_client_ip` in `core/services/rate_limit.py` to use right-most proxy hop (`hops[-1]`) so forged `X-Forwarded-For` headers cannot bypass rate limits and distinct users are isolated.
  - Added `rate_limited_admin_login` at `/admin/login/` (`herascend/urls.py`, `core/views.py`) sharing the login rate limit.
  - Added `gunicorn.conf.py` (2 workers, 4 threads, `gthread`, 60s timeout) and updated `Procfile`; configured `conn_max_age=300`, `conn_health_checks=True`, and `connect_timeout=10` for Neon PostgreSQL (`herascend/settings.py`).
  - Added `/health/` (`0` DB queries), composite DB indexes (`0011`), and `locustfile.py` (local-only; awaiting permission to install `locust`).
  - Added 5 tests (`Phase2SecurityTests` XFF/admin-login + `Phase3LoadScalabilityTests`); all 52 tests pass and secret scan is clean.
- **2026-12-12 — Phase 2: Security (branch `completion`)**
  - Replaced `MASTER_PROMPT.md` and configured `herascend/settings.py` with `SECURE_HSTS_SECONDS=3600`, `SECURE_HSTS_INCLUDE_SUBDOMAINS`, `SECURE_CONTENT_TYPE_NOSNIFF`, `SECURE_REFERRER_POLICY`, `SESSION_COOKIE_HTTPONLY`/`SAMESITE`/`AGE`, and `CSRF_COOKIE_HTTPONLY`/`SAMESITE`.
  - Added `RequestRateLimit` model + admin + migration `0010` and `core/services/rate_limit.py`, wiring shared cross-worker rate limits into `HerAscendLoginView`, `RegisterView`, `resend_verification`, and `HerAscendPasswordResetView`.
  - Hardened `email-relay/api/send.js` (`X-Content-Type-Options`, `Cache-Control: no-store`, CRLF header injection rejection), `filter_allowed_links` (http/https scheme check), and `SameSite=Lax` on theme cookies.
  - Added 5 tests in `Phase2SecurityTests` (HSTS/deploy check, two-user isolation across all routes, XSS & URL scheme safety, shared rate limits, email relay hardening); all 47 tests pass and secret scan is clean.
- **2026-12-12 — Phase 1: Full QA and Fix (branch `completion`)**
  - Replaced `MASTER_PROMPT.md` and ran full QA route/admin/edge-case probe on an isolated temporary SQLite test DB.
  - Fixed 7 discovered bugs: invalid `?batch=` UUID 500 crash (`core/views.py`), missing `.textarea` & `select option` dark mode CSS (`base.html`), `pageshow` `bfcache` disabled-button reset (`base.html`), hardcoded `bg-white/50` in dark mode (`home.html`), integer/string choice persistence on error (`assessment.html`), and empty-search state (`recommendations.html`).
  - Added 3 regression tests in `Phase1QARegressionTests`; all 42 tests pass and secret scan is clean.
- **2026-12-12 — Step 1: Merge (branch `completion` → `main`)**
  - Updated `MASTER_PROMPT.md` and `PROGRESS.md`, ran all 39 tests (`OK`) and secret scan (`clean`), merged `completion` into `main` (`--no-ff`), and pushed `main`.
- **2026-12-12 — Step A: Deploy Support (branch `completion`)**
  - Updated `MASTER_PROMPT.md` and added `.python-version` (`3.13.2`).
  - Verified no root `package.json` exists (so `email-relay/package.json` does not trigger Node detection on Render Python build) and `build.sh` runs `pip install -r requirements.txt`, `collectstatic --no-input`, and `migrate`.
  - Added `test_deploy_support_python_version_and_no_root_package_json`; all 39 tests pass and secret scan is clean.
- **2026-12-12 — Step A: Deploy Now (branch `completion` → merged to `main`)**
  - Updated `core/views.py` (`RegisterView` & `resend_verification`) so failed email delivery when `EMAIL_VERIFICATION_REQUIRED=True` keeps the account unverified (`email_verified=False`), displays a clear error, and allows resend.
  - Added `.vercel/` and `email-relay/.vercel/` to `.gitignore`; updated `Step1EmailRelayTests` in `core/tests.py`.
  - Ran all 38 tests (`OK`), `manage.py check --deploy` (`1` warning: `security.W004` `SECURE_HSTS_SECONDS`, planned for Step B), fresh DB migration (`0001`–`0009`), and secret scan (`clean`).
  - Merged `completion` into `main` (`--no-ff`) and pushed `main`.
- **2026-12-12 — Remaining Work Step 1: Vercel Email Relay (branch `completion`)**
  - Created `email-relay/` Vercel function (`package.json`, `api/send.js`) using Nodemailer + Gmail, enforcing `POST` only, constant-time `x-relay-secret` header check, strict JSON/email/length validation, and zero secret logging (`node --check` passed).
  - Created `core/email_backend.py` (`RelayEmailBackend` with 10s HTTPS timeout and safe error handling, plus `is_email_configured()`).
  - Updated `herascend/settings.py`, `.env.example`, `.gitignore`, `core/forms.py` (`HerAscendPasswordResetForm` + safe verification fallback), and `core/views.py` so unconfigured/failing email never locks users out or falsely claims an email was sent.
  - Added 3 tests in `Step1EmailRelayTests`; all 38 tests pass.
- **2026-12-12 — Phase 4B & Merge Prep (branch `completion`)**
  - Added `EMAIL_VERIFICATION_REQUIRED` (default `True`), forgot/reset password (`HerAscendPasswordResetView` + templates), change password, `settings_view`, `delete_account` (password-verified), `privacy_view`, mobile hamburger menu, and accessibility landmarks/focus styles.
  - Sanitized `.env.example` placeholders before push after catching real keys accidentally pasted there.
  - Ran secret scan (`main..completion`), fresh DB migration (`0001`–`0009`), `manage.py check --deploy` (`1` warning: `security.W004` `SECURE_HSTS_SECONDS`, planned for Phase 5), and all 35 tests (`OK`).
- **2026-12-12 — Phase 4A: CRUD, History, Resources, Bookmarks & Watched Videos (branch `completion`)**
  - Added `Bookmark` and `WatchedVideo` models + admin + migration `0009`, assessment history/edit/delete, recommendation batch & roadmap delete, `/resources/`, `/bookmarks/`, search/filter/pagination, and strict owner checks.
- **2026-12-12 — Pre-Phase 4: Rate-Limit Fix & Real E2E Verification (branch `completion`)**
  - Split `check_and_consume_ai_rate_limit` into `check_ai_rate_limit` + `record_ai_rate_limit` so failed AI generations never consume the user's 2-minute cooldown and always preserve previous results.
  - Added retry-after-failure assertion in `core/tests.py`; all 28 tests pass.
  - Ran real end-to-end flow (Wikipedia, NSDC, Groq Recommendations, Groq Roadmap + week toggle, Groq Career Guidance, Dashboard) and verified all saved links are subsets of retrieved links (`YOUTUBE_API_KEY` not yet present in `.env`, so YouTube returned `0` fallback).
- **2026-12-12 — Phase 3 Part C & Pending Checks (branch `completion`)**
  - Added `CSRF_TRUSTED_ORIGINS` env parsing in `herascend/settings.py` and `.env.example`; verified `build.sh` (`collectstatic --no-input`, `migrate`, `createsuperuser --noinput || true`); added secret-safe YouTube error logging test.
  - Added `batch_id` + `metadata` on `Recommendation`, plus `LearningRoadmap`, `RoadmapWeek`, `CareerGuidance`, and `AIRateLimit` models (`core/models.py`, `core/admin.py`, migration `0008`).
  - Built `core/services/ai_analysis.py`: PII-free `build_ai_context`, retrieved-link allowlist validation (`filter_allowed_links`), `GROQ_MODEL` JSON calls, cross-worker `check_and_consume_ai_rate_limit` (1 per 2 min/user), and history-preserving generators for recommendations, week-by-week roadmaps, and career guidance (UN SDG 4, 5, 8 + AI disclaimer).
  - Updated `core/views.py`, `core/urls.py`, `base.html` (`data-loading-form` no-double-submit + Career Guidance nav), `recommendations.html`, `learning_roadmap.html`, `career_guidance.html`, and `dashboard.html`.
  - Added 4 tests in `Phase3PartCAIOutputTests` + pending-checks test; all 28 tests pass.
- **2026-12-12 — Phase 3 Part B: Resource Retrieval & Production Email Logging (branch `completion`)**
  - Confirmed NSDC / Skill India Digital Hub has no open unauthenticated public API; created `SkillIndiaResource` and `ResourceCache` models + migrations `0006` and `0007` seeding 6 verified official Government of India / NSDC portals.
  - Built `core/services/resources.py` (`build_search_terms` with zero PII, `fetch_youtube_resources` with `safeSearch=strict` + 24h DB cache, `fetch_wikipedia_summary` with `HerAscend/1.0` `User-Agent` + 7d DB cache, `fetch_skill_india_resources`, and `retrieve_learning_resources` with timeouts, bounded retries, stale-cache fallback, and per-source fault isolation).
  - Updated `herascend/settings.py` to log an explicit error if `EMAIL_HOST` is missing when `DEBUG=False` (never silently using console backend in production) and created `.env.example` with SMTP and API variables.
  - Verified real Wikipedia API call (`Python (programming language)`); real YouTube call pending `YOUTUBE_API_KEY` in `.env`.
  - Added 7 tests in `Phase3PartBResourceRetrievalTests`; all 23 tests pass.
- **2026-12-12 — Phase 3 Part A: Registration & Profile (branch `completion`)**
  - Added `education`, `interests`, and `email_verified` (`default=True` so existing users are not locked out) to `Profile` + migration `0005`.
  - Configured console email backend locally (`EMAIL_HOST` SMTP in production) in `herascend/settings.py`.
  - Updated `BootstrapUserCreationForm` (`full_name`, unique case-insensitive `email`), `BootstrapAuthenticationForm` (username or email login + `email_verified` check), `ProfileForm` (required `education`, `interests`, `career_goal`, `experience_level` + XSS angle-bracket checks), `SkillAssessmentForm`, and `ResendVerificationForm`.
  - Added `verify_email` and `resend_verification` views/URLs, updated `register.html`, `login.html`, `profile.html`, and added `resend_verification.html`.
  - Added 4 tests in `Phase3PartARegistrationProfileTests`; all 16 tests pass.
- **2026-12-12 — Phase 1: Rename to HerAscend (branch `completion`)**
  - Renamed Django project package `skillher/` → `herascend/` (`git mv`) and updated `manage.py`, `Procfile`, `herascend/settings.py`, `herascend/wsgi.py`, `herascend/asgi.py`, `herascend/urls.py`.
  - Kept `core` app and `core_profile`, `core_skillassessment`, `core_recommendation` DB table names intact.
  - Updated all 12 templates in `core/templates/`, AI system prompts in `core/views.py`, `image.svg`, and docs (`ABSTRACT.md`, `PROJECT_OBJECTIVES.md`, `enhancements.md`, `repo_status.md`, `LITERATURE_REVIEW_SKILLHER.md`).
  - Added `test_herascend_rename_and_preserved_table_names` in `core/tests.py`; all 12 tests pass.
- **2026-12-12 — Pre-Phase 1: GROQ_MODEL & Real Groq Verification (branch `completion`)**
  - Replaced hardcoded `llama-3.3-70b-versatile` with `settings.GROQ_MODEL` (default `openai/gpt-oss-120b`), updated `max_completion_tokens`, added `_parse_groq_json`, and verified `.env` is ignored by Git.
  - Verified one real Groq API call each for `recommendations` and `roadmap` using `.env` `GROQ_API_KEY`.
  - Added `test_groq_model_default_and_fenced_json_parsing` in `core/tests.py`; all 11 tests pass.
- **2026-12-12 — Phase 2: Fix (branch `completion`)**
  - Restored `repo_status.md` (`git restore repo_status.md`).
  - Backed up `db.sqlite3` to `/Users/malthumkarvarun/skillher_db_backup_20261212.sqlite3`, untracked `db.sqlite3` (`git rm --cached`), kept `db.sqlite3` in `.gitignore`, added `.venv/` to `.gitignore`.
  - Created `.venv` from `requirements.txt` + `python-dotenv==1.2.4`, created untracked `.env` with `DEBUG=True`, applied migrations `0003` and `0004` locally.
  - Updated `skillher/settings.py`: `.env` loading, required `SECRET_KEY` and `DATABASE_URL` when `DEBUG=False`, `conn_health_checks=True`, `LOGIN_URL`, `SECURE_PROXY_SSL_HEADER`, `logs/` auto-creation, guarded `STATICFILES_DIRS`.
  - Fixed `core/templates/500.html` dark mode CSS/button, `core/templates/404.html` home link, created `core/templates/403.html`.
  - Fixed `core/templates/base.html` (POST logout form, Roadmap navbar link), `home.html` (malformed tags), `profile.html` (broken CSS var), `assessment.html` (checkbox state), `login.html` (error display), `dashboard.html` (replaced dead `href="#"`), `recommendations.html` (`TemplateSyntaxError` & CSS typo), `learning_roadmap.html` (POST refresh/generate & dark mode card).
  - Updated `core/models.py` (`groq_analysis` choice + migration `0004`) and `core/views.py` (`NoReverseMatch` fix, `career_readiness_pct`, `_get_groq_client`, `_handle_groq_error`).
  - Added 10 regression tests in `core/tests.py`; all 10 pass.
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
