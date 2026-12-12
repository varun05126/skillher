MASTER PROMPT: HerAscend (currently SkillHer)

Finish my existing Django project: https://github.com/varun05126/skillher
It is an AI skill development and career guidance platform for women.

========== STRICT RULES ==========
- No changes to UI design, colors, fonts, layout or themes. New pages and
  components must reuse base.html and the existing CSS variables.
- Stack: Django, templates, Tailwind CDN, vanilla JS, PostgreSQL, Render,
  Groq, YouTube Data API, Wikipedia API.
- Keep working code. Make small, focused changes.
- No secrets in code or Git. No TODOs, dummy buttons or fake data.
- Never invent courses, schemes, job data or links.
- Ask before deleting data, rewriting Git history or adding paid services.
- If something is unclear, ask.

========== TRACKING (I use multiple accounts) ==========
- Start every session by reading MASTER_PROMPT.md, PROGRESS.md and git log.
- Save this prompt as MASTER_PROMPT.md.
- PROGRESS.md: task checklist, completed work with date and files, current
  task, next step, known bugs, decisions, setup commands.
- After each task: test, update PROGRESS.md, commit and push.
- If stopping midway, record exactly where you stopped.
- Do not redo completed work unless its test fails.

========== PHASE 0: AUDIT ==========
Read all code, image.svg and all .md files. Run the app. Mark each step of the
main flow as done, partial or missing. List bugs. Show the plan and wait for
my approval.

========== PHASE 1: RENAME to HerAscend ==========
- Page titles, navbar, templates, emails, AI prompts, docs.
- Django package: settings, wsgi, asgi, manage.py, Procfile, build.sh, imports.
- Keep database table names and the core app.
- Tell me what to change on Render and GitHub.

========== PHASE 2: FIX ==========
- Remove db.sqlite3 from Git and ignore it. Warn me if it holds real user data.
- No fallback SECRET_KEY in production. Use DATABASE_URL (PostgreSQL).
- Fix dark mode on 500.html.
- Handle API errors without crashing.

========== PHASE 3: MAIN FLOW (end to end) ==========
1. Registration: name, unique email, password, email verification.
2. Profile: education, interests, career goals, experience level.
   Then the existing skill assessment.
3. Input validation: server-side completeness and format checks, clear errors.
4. Resource retrieval, based on goals, interests and assessment:
   - YouTube Data API: title, thumbnail, channel, link; safe search
   - Wikipedia API: short skill summary, source link, proper User-Agent
   - NSDC / Skill India: courses and schemes. Check for an official public API.
     If none, do not scrape; use an admin-managed list with official links and
     "last verified" dates.
5. Groq analysis: profile + assessment + retrieved data. Model from GROQ_MODEL
   (default openai/gpt-oss-120b). No retired Llama models. Request JSON,
   validate it, and allow only retrieved links.
6. Skill recommendations: top skills, reasons and skill gaps.
7. Learning roadmap: week-by-week, with resources and mark-as-complete.
8. Career guidance: job roles, growth paths, SDG links (4, 5, 8). Label it as
   AI guidance, not a job guarantee.
9. Result display: dashboard with skills, progress, resources and guidance.

========== PHASE 4: FEATURES AND PAGES ==========
- Pages: home, register, login, forgot/reset password, profile, settings,
  assessment, assessment history, recommendations, roadmap, resources,
  bookmarks, career guidance, dashboard, privacy, 403, 404, 500
- View, edit and delete assessments
- History, delete and regenerate recommendations and roadmaps (batch_id)
- Bookmarks, watched videos, search, filter, pagination
- Loading state on generate button, no double submit
- Change password, delete account
- Django admin for all models
- Mobile menu in the existing style, responsive pages
- Loading, empty, success and error states; basic accessibility

========== PHASE 5: SECURITY ==========
- Password hashing with Django defaults and password validators
- HttpOnly, Secure, SameSite session cookies with expiry
- CSRF on all forms, HTTPS settings, secure headers
- Owner checks on every user record
- Protection against SQL injection and XSS
- Rate limits on login, reset, and AI generation (1 per 2 minutes per user),
  shared across all server workers
- Do not send name or email to Groq. Never render AI or API text as unsafe HTML.

========== PHASE 6: LOAD AND SCALABILITY ==========
- Stateless app; tune Gunicorn workers, threads and timeout for the Render plan
- Database connection reuse and health checks, indexes, no N+1 queries
- Cache YouTube and Wikipedia results; never share private data between users
- Timeouts, limited retries with backoff, handle 429 and quota errors
- If one source fails, the rest of the flow must still work
- If slow AI calls block the server, propose a background queue and ask first
- Compressed static files with WhiteNoise, lazy-loaded thumbnails
- Add /health/
- Locust tests with mocked APIs, not on the live site: 10, 50, 100 users
- Target: normal pages under 1s (95%) at 50 users, errors below 1%
- Record real results and bottlenecks

========== PHASE 7: DELIVERY ==========
- Tests for auth, permissions and the full flow (mock all APIs)
- Central error handling, logging, migrations, seed data, backup guide
- README, .env.example, Render deployment guide, updated flow diagram
- Env variables: SECRET_KEY, DATABASE_URL, GROQ_API_KEY, GROQ_MODEL,
  YOUTUBE_API_KEY, ALLOWED_HOSTS, DEBUG, SMTP settings
- Run manage.py check --deploy and fix warnings

========== HOW TO WORK ==========
One phase at a time, one task at a time. After each task, tell me what changed
and how to test it. Wait for my approval before the next phase.

========== REMAINING WORK ==========
RULES
- Keep the current UI, colors and themes.
- Never print or commit secrets. Real values go only in .env; .env.example
  holds placeholders only. Scan before every commit.
- No TODOs or fake data. Ask before adding dependencies, paid services,
  deleting data or rewriting pushed history.
- After each step: test, update PROGRESS.md, commit, push, report and stop.

STEP 1: EMAIL RELAY (Render free blocks SMTP)
- email-relay/: one Vercel function using Nodemailer and Gmail. POST only,
  secret header (EMAIL_RELAY_SECRET), input validation, no secrets in logs.
- Django email backend calling EMAIL_RELAY_URL over HTTPS with timeout and
  safe failure. Verification and password reset must use it.
- If email is not configured, verification and reset must not lock users out
  or claim an email was sent. Never send real email in tests.
- Give me exact Vercel deployment steps.

STEP 2: SECURITY
- HSTS (start with a short duration), secure cookies, CSRF, security headers
- Owner checks on every user route; XSS and SQL injection review
- Shared rate limits on login, registration, resend, reset and AI generation
- No name or email sent to Groq; no unsafe HTML from AI or APIs

STEP 3: LOAD AND SCALABILITY
- Gunicorn workers, threads and timeout suited to Render free
- /health/, connection reuse, indexes, no N+1 queries
- Timeouts, limited retries, caching and partial-failure fallbacks
- Locust locally with mocked APIs: 10, 50, 100 users. Report real p95 and
  error rate, against targets of under 1s at 50 users and under 1% errors.

STEP 4: DELIVERY
- Full tests, error handling, logging, seed data, backup guide
- README, .env.example, Render and Vercel guides, updated image.svg

STEP 5: MERGE
- Run tests, check --deploy, fresh database migrate and a secret scan.
- List the Render and Vercel settings, then STOP until I reply "merge".
- Then merge completion into main without force push, and push.
