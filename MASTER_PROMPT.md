MASTER PROMPT: HerAscend, full fix and finish

Project: https://github.com/varun05126/skillher
Django AI skill development and career guidance platform for women.
Live site: https://skillher-7p1c.onrender.com
Replace MASTER_PROMPT.md with this prompt.

========== EVERY SESSION ==========
Read MASTER_PROMPT.md, PROGRESS.md, git status and git log. Resume from the
first unfinished phase. Do not rebuild what already works.

========== RULES ==========
- No changes to UI design, colors, fonts, layout or themes. Fix only what is
  broken or misaligned.
- Stack: Django 5.2, Python 3.13, Tailwind CDN, vanilla JS, Neon PostgreSQL,
  Render free, Groq, YouTube, Wikipedia, Nodemailer on Vercel for email.
- Always use .venv/bin/python. Local development uses SQLite.
- Never print, log or commit secrets or .env values.
- Never run tests, seed data or load tests against the production database.
- No TODOs, dummy buttons, fake data or invented links.
- Ask before adding dependencies or paid services, deleting data or files, or
  rewriting pushed history. Never force push.
- Work on completion. Merge into main only when I reply "merge".
- Never say something works unless you actually checked it.
- After each phase: test, scan for secrets, update PROGRESS.md, commit, push,
  report what changed and how to test, then stop.

========== ALREADY DONE ==========
Audit, fixes, rename, main flow, features and pages, email relay code (not yet
verified with real email), merge into main (3d11d9a), Phase 1 QA fixes
(6b2b60b, on completion only, browser check pending).

========== PHASE 2: SECURITY ==========
- HSTS (short duration first), secure cookies, CSRF, security headers
- Owner checks on every user route, tested with two users
- XSS and SQL injection review; no unsafe HTML from AI or APIs
- Shared rate limits on login, registration, resend and password reset
- No name or email sent to Groq; secure the email relay

========== PHASE 3: LOAD AND SCALABILITY ==========
- Gunicorn settings for Render free; /health/ without a database query
- Connection reuse that handles Neon sleeping, indexes, no N+1 queries
- Timeouts, limited retries, caching, partial-failure fallbacks
- Locust locally with mocked APIs: 10, 50, 100 users. Report real p95 and
  error rate. Targets: under 1s at 50 users, errors under 1%.

========== PHASE 4: DELIVERY ==========
- Full-flow and permission tests, error handling, logging
- Seed data, Neon backup guide, README with local setup (.venv, migrate)
- Render and Vercel guides, updated image.svg
- Remove outdated claims in docs (React, DRF, JWT, LLaMA)

========== PHASE 5: RELEASE ==========
Run all tests, check --deploy, fresh database migrate and a secret scan.
List Render and Vercel variable names (no values) and a manual test checklist.
Wait for "merge", then merge completion into main and push.

Start with Phase 2.
