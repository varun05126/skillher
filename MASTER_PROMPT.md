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
  Render free, Groq, YouTube, Wikipedia, Nodemailer on Vercel for email only.
- Never print, log or commit secrets or .env values. Placeholders only in docs
  and .env.example.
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
verified with real email), Python 3.13 pin, merge into main (3d11d9a).

========== PHASE 1: FULL QA AND FIX ==========
Run the app locally with a test database. As a new user, an existing user and
an admin, try every page, link, form and button.
- Flow: register, verify, login, profile, assessment, resources,
  recommendations, roadmap, career guidance, dashboard
- History, edit, delete, regenerate, bookmarks, watched videos, search,
  filter, pagination, password reset/change, delete account, logout
- Wrong and empty input, double clicks, expired session, back button
- API failures: Groq, YouTube, Wikipedia, email relay, database
- Light and dark mode, mobile and desktop widths, browser console errors
First give a bug table: page, problem, cause, severity. Then fix all of them,
with a test for each fix. List anything you could not check.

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
- Full-flow and permission tests with mocked APIs
- Error handling, logging, seed data, backup guide
- README, Render and Vercel guides, updated image.svg
- Remove outdated claims in docs (React, DRF, JWT, LLaMA)

========== PHASE 5: RELEASE ==========
Run all tests, check --deploy, fresh database migrate and a secret scan.
List Render and Vercel variable names (no values) and a manual test checklist.
Wait for "merge", then merge completion into main and push.

Start with Phase 1.
