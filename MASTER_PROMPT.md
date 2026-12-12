MASTER PROMPT: HerAscend

Project: https://github.com/varun05126/skillher
Django AI skill development and career guidance platform for women.
Replace MASTER_PROMPT.md with this prompt.

========== EVERY SESSION ==========
Read MASTER_PROMPT.md, PROGRESS.md, git status and git log. Resume from the
first unfinished step. Do not redo completed work unless its test fails.

========== RULES ==========
- No changes to UI design, colors, fonts, layout or themes.
- Stack: Django, Tailwind CDN, vanilla JS, PostgreSQL, Render, Groq, YouTube,
  Wikipedia. Nodemailer on Vercel for email only.
- Never print or commit secrets. .env.example holds placeholders only.
- No TODOs, dummy buttons, fake data or invented links.
- Ask before adding dependencies or paid services, deleting data or files, or
  rewriting pushed history. Never force push.
- Work on the completion branch. Merge into main only when I approve.
- After each step: test, update PROGRESS.md, commit, push and report.

========== DONE ==========
Audit, fixes, rename, full main flow, Phase 4 features and pages, and the
email relay code (email-relay/, not yet verified with a real email).

========== STEP A: DEPLOY NOW (merge approved, this time only) ==========
1. On completion: when email delivery fails and
   EMAIL_VERIFICATION_REQUIRED=True, do not mark the account verified. Keep it
   unverified, show a clear error and allow resend. Add a test.
2. Run all tests, check --deploy, fresh database migrate and a secret scan.
   Stop if tests, migration or the scan fail.
3. Confirm .env, db.sqlite3, .venv, logs, node_modules and .vercel are not
   tracked.
4. Merge completion into main and push main.
5. Report the merge commit. Do not claim the live site works unless checked.
   Then stop until I confirm the deploy.

========== STEP B: SECURITY ==========
- HSTS (short duration first), secure cookies, CSRF, security headers
- Owner checks on every user route; XSS and SQL injection review
- Shared rate limits on login, registration, resend and password reset
- No name or email sent to Groq; no unsafe HTML from AI or APIs

========== STEP C: LOAD AND SCALABILITY ==========
- Gunicorn workers, threads and timeout suited to Render free
- /health/, connection reuse, indexes, no N+1 queries
- Timeouts, limited retries, caching, partial-failure fallbacks
- Locust locally with mocked APIs: 10, 50, 100 users. Report real p95 and
  error rate. Targets: under 1s at 50 users, errors under 1%.

========== STEP D: DELIVERY ==========
- Full-flow and permission tests with mocked APIs
- Error handling, logging, seed data, backup guide
- README, Render and Vercel guides, updated image.svg

Stop after each step. Start with Step A.
