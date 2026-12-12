MASTER PROMPT: HerAscend

Project: https://github.com/varun05126/skillher
Django AI skill development and career guidance platform for women.
Replace MASTER_PROMPT.md with this prompt.

========== EVERY SESSION ==========
Read MASTER_PROMPT.md, PROGRESS.md, git status and git log. Resume from the
first unfinished step. Do not redo completed work unless its test fails.

========== RULES ==========
- No changes to UI design, colors, fonts, layout or themes.
- Stack: Django 5.2, Python 3.13, Tailwind CDN, vanilla JS, PostgreSQL,
  Render, Groq, YouTube, Wikipedia. Nodemailer on Vercel for email only.
- Never print or commit secrets. .env.example holds placeholders only.
- No TODOs, dummy buttons, fake data or invented links.
- Ask before adding dependencies or paid services, deleting data or files, or
  rewriting pushed history. Never force push.
- Work on completion. Never merge into main without my approval.
- After each step: test, scan for secrets, update PROGRESS.md, commit, push,
  report what changed and how to test, then stop.

========== DONE ==========
Audit, fixes, rename, main flow, Phase 4, email relay code (not yet verified
with real email), Python 3.13 pin (commit 86a53ac).

========== STEP 1: MERGE (approved, this time only) ==========
Run tests and a secret scan. Merge completion into main, push main and report
the commit. Stop until I confirm the live site works.

========== STEP 2: SECURITY ==========
- HSTS (short duration first), secure cookies, CSRF, security headers
- Owner checks on every user route, tested with two users
- XSS and SQL injection review; no unsafe HTML from AI or APIs
- Shared rate limits on login, registration, resend and password reset
- No name or email sent to Groq; secure the email relay

========== STEP C / STEP 3: LOAD AND SCALABILITY ==========
- Gunicorn settings suited to Render free; /health/
- Connection reuse, indexes, no N+1 queries
- Timeouts, limited retries, caching, partial-failure fallbacks
- Locust locally with mocked APIs: 10, 50, 100 users. Report real p95 and
  error rate. Targets: under 1s at 50 users, errors under 1%.

========== STEP D: DELIVERY ==========
- Full-flow and permission tests, error handling, logging
- Seed data, backup guide (note Render free database expiry)
- README, Render and Vercel guides, updated image.svg
