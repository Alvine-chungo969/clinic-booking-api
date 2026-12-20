"""All the booking rules live here, not in the route handlers.

Routes parse the request and call these functions; these functions decide what is
allowed. That keeps the rules testable and reusable (e.g. by a future CLI or UI).
"""
import datetime as dt

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import config
from app.errors import DomainError
from app.models import BOOKED, CANCELLED, Appointment, Doctor, Patient, utc_now

SLOT = dt.timedelta(minutes=config.SLOT_MINUTES)
LEAD = dt.timedelta(minutes=config.MIN_LEAD_MINUTES)


def clinic_now() -> dt.datetime:
    """Current time as naive clinic-local wall-clock time.
    Tests monkeypatch this function to get a fixed 'now'."""
    return dt.datetime.now(config.CLINIC_TZ).replace(tzinfo=None, microsecond=0)


def to_clinic_time(value: dt.datetime) -> dt.datetime:
    """Naive input is assumed to already be clinic time. Aware input is converted."""
    if value.tzinfo is not None:
        value = value.astimezone(config.CLINIC_TZ).replace(tzinfo=None)
    return value


# ---------- lookups ----------

def get_doctor(db: Session, doctor_id: int) -> Doctor:
    doctor = db.get(Doctor, doctor_id)
    if doctor is None:
        raise DomainError(404, "doctor_not_found", f"Doctor {doctor_id} does not exist.")
    return doctor


def get_patient(db: Session, patient_id: int) -> Patient:
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise DomainError(404, "patient_not_found", f"Patient {patient_id} does not exist.")
    return patient


def get_appointment(db: Session, appointment_id: int) -> Appointment:
    appt = db.get(Appointment, appointment_id)
    if appt is None:
        raise DomainError(404, "appointment_not_found", f"Appointment {appointment_id} does not exist.")
    return appt


# ---------- validation ----------

def _inside_working_hours(doctor: Doctor, start: dt.datetime, end: dt.datetime) -> bool:
    if end.date() != start.date():
        return False
    for block in doctor.working_hours:
        if block.weekday == start.weekday() and block.start_time <= start.time() and end.time() <= block.end_time:
            return True
    return False


def validate_slot(
    db: Session,
    doctor: Doctor,
    start: dt.datetime,
    exclude_appointment_id: int | None = None,
) -> tuple[dt.datetime, dt.datetime]:
    """Run every rule a new/moved appointment has to pass. Returns (start, end)."""
    start = to_clinic_time(start)

    if start.second or start.microsecond or start.minute % config.SLOT_MINUTES:
        raise DomainError(
            422,
            "invalid_slot_boundary",
            f"Appointments start on a {config.SLOT_MINUTES}-minute boundary (e.g. 09:00, 09:30).",
        )

    now = clinic_now()
    if start <= now:
        raise DomainError(422, "slot_in_past", "That time has already passed.")
    if start < now + LEAD:
        raise DomainError(
            422,
            "too_soon",
            f"Appointments must be booked at least {config.MIN_LEAD_MINUTES} minutes ahead.",
        )

    end = start + SLOT
    if not _inside_working_hours(doctor, start, end):
        raise DomainError(
            422,
            "outside_working_hours",
            f"{doctor.name} does not work at {start:%A %H:%M}. Check the doctor's availability for that day.",
        )

    query = select(Appointment.id).where(
        Appointment.doctor_id == doctor.id,
        Appointment.start_time == start,
        Appointment.status == BOOKED,
    )
    if exclude_appointment_id is not None:
        query = query.where(Appointment.id != exclude_appointment_id)
    if db.scalar(query) is not None:
        raise DomainError(409, "slot_taken", "That slot is already booked.")

    return start, end


# ---------- use cases ----------

def book_appointment(db: Session, doctor_id: int, patient_id: int, start_time: dt.datetime) -> Appointment:
    doctor = get_doctor(db, doctor_id)
    get_patient(db, patient_id)
    start, end = validate_slot(db, doctor, start_time)

    appt = Appointment(doctor_id=doctor_id, patient_id=patient_id, start_time=start, end_time=end, status=BOOKED)
    db.add(appt)
    try:
        db.commit()
    except IntegrityError:
        # Two people raced for the same slot; the unique index picked the winner.
        db.rollback()
        raise DomainError(409, "slot_taken", "That slot was just booked by someone else.")
    return appt


def cancel_appointment(db: Session, appointment_id: int, reason: str) -> Appointment:
    appt = get_appointment(db, appointment_id)
    if appt.status == CANCELLED:
        raise DomainError(409, "already_cancelled", "This appointment is already cancelled.")
    appt.status = CANCELLED
    appt.cancel_reason = reason
    appt.cancelled_at = utc_now()
    db.commit()
    return appt


def reschedule_appointment(db: Session, appointment_id: int, new_start: dt.datetime) -> Appointment:
    appt = get_appointment(db, appointment_id)
    if appt.status == CANCELLED:
        raise DomainError(409, "appointment_cancelled", "A cancelled appointment cannot be rescheduled. Book a new one.")

    start, end = validate_slot(db, appt.doctor, new_start, exclude_appointment_id=appt.id)
    if start == appt.start_time:
        raise DomainError(422, "same_slot", "The appointment is already at that time.")

    # Same row, new time. One commit, so the old slot frees up and the new one is
    # taken atomically. If another booking grabbed the new slot meanwhile, the
    # unique index rejects the update and nothing changes.
    appt.start_time = start
    appt.end_time = end
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise DomainError(409, "slot_taken", "That slot was just booked by someone else.")
    return appt


def get_availability(db: Session, doctor_id: int, day: dt.date) -> list[tuple[dt.datetime, dt.datetime]]:
    """Free slots = the doctor's working blocks for that weekday, cut into 30-minute
    pieces, minus booked ones, minus ones that can no longer be booked (past / <1h away)."""
    doctor = get_doctor(db, doctor_id)

    day_start = dt.datetime.combine(day, dt.time.min)
    day_end = day_start + dt.timedelta(days=1)
    booked = set(
        db.scalars(
            select(Appointment.start_time).where(
                Appointment.doctor_id == doctor_id,
                Appointment.status == BOOKED,
                Appointment.start_time >= day_start,
                Appointment.start_time < day_end,
            )
        )
    )

    earliest = clinic_now() + LEAD
    blocks = sorted(
        (b for b in doctor.working_hours if b.weekday == day.weekday()),
        key=lambda b: b.start_time,
    )

    slots = []
    for block in blocks:
        cursor = dt.datetime.combine(day, block.start_time)
        block_end = dt.datetime.combine(day, block.end_time)
        while cursor + SLOT <= block_end:
            if cursor not in booked and cursor >= earliest:
                slots.append((cursor, cursor + SLOT))
            cursor += SLOT
    return slots


def upcoming_appointments(db: Session, patient_id: int) -> list[Appointment]:
    get_patient(db, patient_id)
    return list(
        db.scalars(
            select(Appointment)
            .where(
                Appointment.patient_id == patient_id,
                Appointment.status == BOOKED,
                Appointment.start_time >= clinic_now(),
            )
            .order_by(Appointment.start_time)
        )
    )
