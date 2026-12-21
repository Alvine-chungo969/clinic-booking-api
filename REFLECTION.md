# AI Reflection

## 1. What did you use AI for across the four sections?

- **Section 1 (System Design):** Used AI to structure the initial data model (`Doctor`, `WorkingHours`, `Patient`, `Appointment`) and document the trade-offs around computed slots and local timezones.
- **Section 2 (API Implementation):** Used AI to generate the FastAPI endpoints, SQLAlchemy models, Pydantic schemas, and pytest suite, which I then reviewed and tested against every requirement in the brief.
- **Section 3 (Deployment & CI/CD):** Used AI to draft the `Dockerfile` and `.github/workflows/ci.yml` pipeline, while I handled the GitHub repository setup, secrets/variables, Render service configuration, and debugging the build.
- **Section 4 / README:** Used AI to tighten the README wording and verify nothing from the assessment checklist was missed.

## 2. One example where an AI suggestion improved your work. What did you prompt it with?

- **Prompt:** Shared the assessment requirements and asked how to design the booking API so two patients can't book the same slot at the same time without breaking rebooking after a cancellation.
- **What improved:** Pairing the application-level check with a database-level **partial unique index** (`uq_active_slot` on `(doctor_id, start_time) WHERE status = 'booked'`). Even if two requests race at the same millisecond, the database rejects the second one cleanly (`409 Conflict`), while cancelled rows never block future bookings.

## 3. One example where AI output was wrong or incomplete. How did you catch it?

- **GitHub & Render deployment:** The initial instructions to drag folders into GitHub's web UI skipped hidden/nested directories (`.github/` and `app/`), which caused the first Render build to fail. I caught it from the Render build logs and switched to GitHub Desktop with a proper branch/PR workflow.
- **Live URL & health check:** After deploying, opening the root Render URL (`/`) returned `404 Not Found`, and `/health` returned `{"status":"ok"}` without checking the database. I caught both while testing the live deployment and added a `/` → `/docs` redirect plus a `SELECT 1` database check in `/health`.

## 4. Two decisions you made without AI. Why did you trust your own judgment?

1. **Hosting on Render's free tier for the assessment.** Instead of spinning up a paid Postgres instance for a take-home demo, I chose Render's free Docker tier with SQLite and documented the trade-off (cold starts and data reset on redeploy) clearly in the README.
2. **Testing and polishing the live reviewer experience.** After deploying, I tested the live Swagger UI with both valid and invalid inputs (such as `doctor_id: 0` returning `404`) and decided to add the `/` → `/docs` redirect and real DB health check so anyone clicking the submitted URL lands directly on a working interface.
