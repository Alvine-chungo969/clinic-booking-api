import datetime as dt

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Doctor, Patient, WorkingHours

T = dt.time


def seed(db: Session) -> None:
    """Demo data so the deployed app is usable straight away. Runs only on an empty DB."""
    if db.scalar(select(Doctor.id).limit(1)) is not None:
        return

    def weekdays(days, blocks):
        return [WorkingHours(weekday=d, start_time=s, end_time=e) for d in days for s, e in blocks]

    morning_afternoon = [(T(9, 0), T(13, 0)), (T(14, 0), T(17, 0))]  # lunch 13:00-14:00

    doctors = [
        Doctor(name="Dr. Amina Wanjiru", specialty="General Practice",
               working_hours=weekdays(range(0, 5), morning_afternoon)),
        Doctor(name="Dr. Brian Otieno", specialty="Paediatrics",
               working_hours=weekdays(range(0, 5), [(T(8, 0), T(12, 0)), (T(13, 0), T(16, 0))])),
        Doctor(name="Dr. Catherine Mwangi", specialty="Dermatology",
               working_hours=weekdays([1, 3], [(T(10, 0), T(16, 0))])),
        Doctor(name="Dr. David Kimani", specialty="Internal Medicine",
               working_hours=weekdays(range(0, 5), [(T(9, 0), T(17, 0))])),
        Doctor(name="Dr. Esther Njeri", specialty="Gynaecology",
               working_hours=weekdays(range(1, 6), [(T(10, 0), T(14, 0))])),  # Tue-Sat
    ]
    patients = [
        Patient(name="Test Patient One", phone="0700000001"),
        Patient(name="Test Patient Two", phone="0700000002"),
    ]
    db.add_all(doctors + patients)
    db.commit()
