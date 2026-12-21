# Clinic Booking API

REST API for a small clinic: patients see a doctor's free 30-minute slots, book one, cancel it, or move it.
Built with FastAPI, SQLAlchemy and SQLite (Postgres-ready), tested with pytest, deployed on Render through GitHub Actions.

- **Live app:** https://clinic-booking-api-fyk5.onrender.com
- **Interactive docs:** https://clinic-booking-api-fyk5.onrender.com/docs
- **Deploy branch:** `main` (see [CI/CD](#cicd))

---

## 1. System design

### What the system has to do

5 doctors, each with set working hours, 30-minute slots. A patient picks a doctor and a day, sees the free slots, books one. A booked slot disappears for everyone else. Patients can cancel (and I added reschedule, which the endpoints list asks for). "Starting small but want to grow."

### Models

| Model | What it holds |
|---|---|
| `Doctor` | name, specialty |
| `WorkingHours` | a weekly template: doctor, weekday (0=Mon), start, end. A lunch break is just two rows for that day |
| `Patient` | name, phone, email |
| `Appointment` | doctor, patient, start, end, status (`booked`/`cancelled`), cancel reason, timestamps |

### Components

```
HTTP request
   |
routers/        parse + validate the request, pick the status code   (thin)
   |
services/booking.py   ALL the booking rules (hours, past, lead time, taken)
   |
models.py + SQLAlchemy  ->  SQLite (local) / Postgres (set DATABASE_URL)
```

Routes stay thin on purpose. The rules live in one service module so they can be tested without HTTP and reused later (an admin UI, SMS booking, whatever).

### Key decisions (and why)

**1. Slots are calculated, not stored.**
I don't keep a table of every slot for every doctor for every day. Availability = the doctor's working blocks for that weekday, cut into 30-minute pieces, minus the booked appointments. This means a change in working hours needs no data migration, and cancelling needs no "free the slot" step: a cancelled appointment just stops counting. The cost is that availability is computed per request. For 5 doctors that is a handful of rows, so it's cheap. If it ever gets heavy, cache it per doctor+day.

**2. The database stops double booking, not just my code.**
The app checks if a slot is taken (so the user gets a friendly message), but two people can pass that check at the same moment. So there's also a **partial unique index** on `(doctor_id, start_time) WHERE status = 'booked'`. If two requests race, one commit succeeds and the other hits the index, which I catch and turn into a clean `409`. Because it only covers `booked` rows, cancelled appointments never block the slot from being booked again.

**3. Cancel is a status change, not a delete.**
The row stays with its reason and timestamp. The clinic will want that history (no-show/cancellation patterns), and it costs nothing.

**4. Reschedule edits the same appointment row.**
Same id, new time, one commit, so the old slot frees up and the new one is claimed together. If the new slot got taken a millisecond earlier, the index rejects the update and nothing changes. Trade-off: I don't keep a history of previous times. If the clinic wants that, add an `appointment_events` table.

**5. Times are clinic-local wall-clock time.**
Nairobi has no daylight saving, so I store naive local datetimes and treat "9:00" as 9:00 at the clinic. If a client sends a timezone (`...Z` or `+03:00`) I convert it to clinic time first. Trade-off: it would not be safe for a chain with clinics in several timezones. At that point store UTC plus a timezone per clinic.

**6. One error shape, correct status codes.**
Every failure returns `{"error": {"code": "...", "message": "..."}}`, so a frontend can branch on `code` instead of parsing sentences.

| Situation | Status | code |
|---|---|---|
| Doctor / patient / appointment doesn't exist | 404 | `*_not_found` |
| Slot already booked, or moved into a taken slot | 409 | `slot_taken` |
| Cancel an already cancelled appointment | 409 | `already_cancelled` |
| Reschedule a cancelled appointment | 409 | `appointment_cancelled` |
| Outside working hours / lunch / day off | 422 | `outside_working_hours` |
| Start time in the past | 422 | `slot_in_past` |
| Less than 1 hour from now | 422 | `too_soon` |
| Not on a :00 / :30 boundary | 422 | `invalid_slot_boundary` |
| Reschedule to the time it already has | 422 | `same_slot` |
| Malformed body / missing reason | 422 | `invalid_request` |

I used 409 for "the state of things conflicts with this request" and 422 for "this request is invalid on its own".

### Ambiguities I decided on

- **Slot start must be on :00 or :30.** A 09:15 start would break the 30-minute grid.
- **The 1-hour rule** (from the bonus) applies to booking *and* rescheduling. Availability also hides slots that are inside that hour, so the UI never offers a slot the API will refuse. A slot exactly 60 minutes away is allowed.
- **Working hours ending at 17:00** means the last slot is 16:30-17:00.
- **Availability for a past date or a day off** returns an empty list (200), not an error. Nothing is wrong, there's just nothing free.
- **`GET /patients/{id}/appointments`** returns only upcoming, non-cancelled appointments, soonest first.
- **No login.** `patient_id` comes in the request body. In production it should come from an auth token, otherwise anyone can book or cancel as anyone.
- **A patient can hold overlapping appointments with two different doctors.** Not prevented, I'd ask the clinic whether they care.
- Cancelling or rescheduling an appointment that is already in the past is not blocked. Easy to add, the spec didn't ask.

### How this grows

- Several clinics/branches: add a `clinic` table and timezone per clinic, doctors belong to a clinic.
- Time off and public holidays: a `time_off` table checked next to working hours.
- Different appointment lengths: move `SLOT_MINUTES` from config to the doctor or appointment type.
- Real database migrations (Alembic) instead of `create_all` on startup, once the schema starts changing on a live database.
- Auth (patients, receptionists, doctors), SMS/email reminders (a background worker), and caching availability.

---

## 2. API

Base URL: [https://clinic-booking-api-fyk5.onrender.com](https://clinic-booking-api-fyk5.onrender.com) (or `http://localhost:8000` locally). Full interactive docs at `/docs`.

| Method | Path | What it does |
|---|---|---|
| POST | `/appointments` | Book a slot. Body: `doctor_id`, `patient_id`, `start_time` |
| GET | `/doctors/{id}/availability?date=YYYY-MM-DD` | Free 30-minute slots for that day |
| PATCH | `/appointments/{id}/cancel` | Body: `reason` |
| PATCH | `/appointments/{id}/reschedule` | Body: `start_time` |
| GET | `/patients/{id}/appointments` | Upcoming appointments, sorted by date (bonus) |
| GET | `/doctors` | List doctors and their hours (helper) |
| POST | `/patients` | Create a patient (helper, so you can try the API) |
| GET | `/health` | Health check used by the deploy |

On first start the app seeds 5 demo doctors and 2 patients so you can try it straight away.

Quick try:

```bash
# free slots
curl "http://localhost:8000/doctors/1/availability?date=2027-01-05"

# book
curl -X POST http://localhost:8000/appointments \
  -H "content-type: application/json" \
  -d '{"doctor_id":1,"patient_id":1,"start_time":"2027-01-05T09:00:00"}'

# cancel
curl -X PATCH http://localhost:8000/appointments/1/cancel \
  -H "content-type: application/json" -d '{"reason":"Cannot make it"}'
```

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload      # http://localhost:8000/docs
```

Uses a local SQLite file (`clinic.db`) by default. To use Postgres, set `DATABASE_URL` (e.g. `postgresql://user:pass@host/db`).

Environment variables: `DATABASE_URL`, `CLINIC_TZ` (default `Africa/Nairobi`), `SEED_ON_STARTUP` (default `true`).

### Tests

```bash
pytest
```

36 tests, in-memory SQLite, and the clock is frozen to Monday 4 Jan 2027 10:00, so results never depend on the day you run them. They cover: valid booking, double booking, working-hours edges (first/last slot, lunch, weekend), past and under-1-hour slots, timezone input, availability (including booked/cancelled slots), cancel, reschedule (including failed reschedules leaving the original untouched), and a direct test that the database index refuses two active bookings.

---

## CI/CD

File: `.github/workflows/ci.yml` (GitHub Actions)

- **Every pull request:** installs dependencies and runs `pytest`. A failing test shows a red check on the PR.
- **Merge into `main`:** tests run again, and if they pass, the `deploy` job calls the Render deploy hook, which rebuilds the Docker image and releases it. It then polls `/health` on the live URL and fails the pipeline if the app doesn't come up.
- **Branch that triggers deployment:** `main`. Render's own auto-deploy is turned off, so a deploy only happens when the pipeline says tests passed.
- Setup: repo secret `RENDER_DEPLOY_HOOK_URL` (from the Render service settings) and repo variable `APP_URL` (the live URL).

Hosting: Render (Docker web service, free plan). Note: on the free plan the SQLite file is wiped on each deploy/restart and the app sleeps when idle, so the first request can be slow. For real use, point `DATABASE_URL` at Postgres.

---

## 4. AI reflection

See [REFLECTION.md](REFLECTION.md).
