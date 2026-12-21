# AI Reflection

## 1. What did you use AI for across the four sections?

- **Section 1 (System Design):** Used AI as a sounding board to sanity-check my data model (`WorkingHours` as weekly blocks vs. pre-generated slot rows) and edge cases around rescheduling and timezones.
- **Section 2 (API Implementation):** Used AI to speed up boilerplate—Pydantic schemas, FastAPI router wiring, seed data, and drafting repetitive pytest cases once the core booking rules were clear.
- **Section 3 (Deployment & CI/CD):** Used AI to draft the initial `Dockerfile` and GitHub Actions workflow (`pytest` on PRs, Render deploy hook + `/health` polling on merge to `main`).
- **Section 4 / README:** Used AI to review my README for clarity and check that I hadn't missed any endpoint or requirement from the brief.

## 2. One example where an AI suggestion improved your work. What did you prompt it with?

- **Prompt:** *"How do I prevent two patients from booking the same 30-minute slot at the exact same time in FastAPI + SQLAlchemy, without breaking rebooking after a cancellation?"*
- **What improved:** My first instinct was just to query `Appointment` before inserting. AI suggested pairing that check with a database-level **partial unique index** on `(doctor_id, start_time) WHERE status = 'booked'` and catching `IntegrityError` to return `409`. That handles real race conditions at the DB level while still letting cancelled slots be booked again.

## 3. One example where AI output was wrong or incomplete. How did you catch it?

- In the initial `config.py` / Render setup, SQLAlchemy 2 rejected Render-style `postgres://` connection strings unless rewritten to `postgresql+psycopg2://`. Also, the first draft of `validate_slot` didn't check `start.second` / `start.microsecond` or convert timezone-aware timestamps (`Z` / `+03:00`) before comparing against `clinic_now()`, which caused naive-vs-aware `TypeError` failures when testing ISO timestamps with offsets. I caught both while testing with Swagger UI and added explicit `to_clinic_time()` normalization and boundary checks.

## 4. Two decisions you made without AI. Why did you trust your own judgment?

1. **Keeping the clinic on `Africa/Nairobi` local wall-clock time instead of full multi-timezone UTC storage.** For a single clinic in Nairobi (no DST), naive local datetimes keep availability math and debugging simple and readable. Adding per-clinic timezones now would have been premature complexity for 5 doctors.
2. **Deploying on Render with Docker + GitHub Actions deploy hook instead of Render's built-in auto-deploy.** I wanted deployments gated behind `pytest` passing in CI on `main`, with a `/health` smoke check afterwards, rather than Render deploying every push automatically even if tests broke.
