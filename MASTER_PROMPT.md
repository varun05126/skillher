MASTER PROMPT: HerAscend, finish the whole project

Project: https://github.com/varun05126/skillher
Django AI skill development and career guidance platform for women.
Live site: https://skillher-7p1c.onrender.com
Replace MASTER_PROMPT.md with this prompt, then commit and push it.

========== EVERY SESSION ==========
Read MASTER_PROMPT.md, PROGRESS.md, git status and git log. Resume from the
first unfinished phase. Do not rebuild what already works.

========== RULES ==========
- Keep the current UI, colors, fonts and themes. Fix only what is broken.
- Stack: Django 5.2, Python 3.13, Tailwind CDN, vanilla JS, Neon PostgreSQL,
  Render free, Groq, YouTube, Wikipedia, Nodemailer on Vercel.
- Use .venv/bin/python. Local development uses SQLite.
- Never print, log or commit secrets. Never test against the live database.
- No TODOs, dummy buttons, fake data or invented links.
- Ask before adding dependencies or paid services, deleting data or files, or
  rewriting history. Never force push.
- Work on completion. Merge into main only when I reply "merge".
- Never say something works unless you checked it.
- After EACH phase: test, scan for secrets, update PROGRESS.md, commit as
  "Phase N: summary", push to origin/completion, report, then stop.

========== ALREADY DONE (do not redo) ==========
Audit, rename, main flow, features and pages, email relay code, QA fixes
(6b2b60b), security (7ade830). main is at 3d11d9a.

========== PHASES ==========
1. Login and accounts: verify registration, verification, resend, login by
   username or email, logout and password reset. Clear messages for unverified
   accounts and failed email.
2. Rate limits: correct client IP behind Render's proxy, forged headers cannot
   bypass it, users do not share limits, admin login is protected.
3. Performance: indexes, no N+1 queries, pagination, caching, connection reuse
   that handles Neon sleeping.
4. Reliability: timeouts, limited retries, 429/quota handling, partial-failure
   fallbacks, Gunicorn for Render free, /health/ without a database query.
5. Load test: local only, mocked APIs, 10, 50, 100 users. Ask before installing
   Locust. Report real p95 and error rate; local results are not Render results.
6. Browser QA: every page in light and dark mode, mobile and desktop, console
   errors, keyboard access. List anything you cannot check.
7. Email relay: guide me through Vercel deployment and one real verification
   and reset email. Keep verification off until both work.
8. Tests and errors: full-flow and permission tests, central error handling,
   logging without personal data or secrets.
9. Documentation: README, local setup, Render, Vercel and Neon backup guides,
   seed data, updated image.svg, remove React, DRF, JWT and LLaMA claims.
10. Release: run all tests, check --deploy, fresh migrate and secret scan. List
    variable names and a manual checklist. Wait for "merge", merge without
    force push, push main, then verify the live site with me.

Start with Phase 1.
