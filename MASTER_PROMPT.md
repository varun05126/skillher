MASTER PROMPT: HerAscend

Project: https://github.com/varun05126/skillher
Django AI skill development and career guidance platform for women.
Replace MASTER_PROMPT.md with this prompt.

========== EVERY SESSION ==========
Read MASTER_PROMPT.md, PROGRESS.md, git status and git log. Resume from the
first unfinished step. Do not redo completed work unless its test fails.

========== RULES ==========
- No changes to UI design, colors, fonts, layout or themes.
- Stack: Django 5.2, Tailwind CDN, vanilla JS, PostgreSQL, Render, Groq,
  YouTube, Wikipedia. Nodemailer on Vercel for email only.
- Never print or commit secrets. .env.example holds placeholders only.
- No TODOs, dummy buttons, fake data or invented links.
- Ask before adding dependencies or paid services, deleting data or files, or
  rewriting pushed history. Never force push.
- Work on completion. Never merge into main without my approval.
- After each step: test, scan for secrets, update PROGRESS.md, commit, push,
  report what changed and how to test, then stop.

========== CURRENT STATE ==========
Audit, fixes, rename, main flow, Phase 4 and email relay code are done and
merged into main. The first Render build failed because DATABASE_URL was not
set; I am adding it on Render. The relay is not yet verified with real email.

========== STEP A: DEPLOY SUPPORT ==========
- Pin Python 3.13 with a .python-version file.
- Make sure the Render web build is not affected by email-relay/package.json.
- Confirm build.sh runs install, collectstatic and migrate.
- Run tests, then ask before merging into main.

========== STEP B: SECURITY ==========
- HSTS (short duration first), secure cookies, CSRF, security headers
- Owner checks on every user route, tested with two users
- XSS and SQL injection review; no unsafe HTML from AI or APIs
- Shared rate limits on login, registration, resend and password reset
- No name or email sent to Groq; secure the email relay

========== STEP C: LOAD AND SCALABILITY ==========
- Gunicorn settings suited to Render free; /health/
- Connection reuse, indexes, no N+1 queries
- Timeouts, limited retries, caching, partial-failure fallbacks
- Locust locally with mocked APIs: 10, 50, 100 users. Report real p95 and
  error rate. Targets: under 1s at 50 users, errors under 1%.

========== STEP D: DELIVERY ==========
- Full-flow and permission tests with mocked APIs
- Error handling, logging, seed data, backup guide
- README, Render and Vercel guides, updated image.svg

========== STEP E: FINAL MERGE ==========
Run all checks, list the settings needed, and wait until I reply "merge".

Start with Step A.
