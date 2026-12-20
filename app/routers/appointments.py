from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import AppointmentCreate, AppointmentOut, CancelRequest, RescheduleRequest
from app.services import booking

router = APIRouter(prefix="/appointments", tags=["appointments"])


@router.post("", response_model=AppointmentOut, status_code=201)
def book(payload: AppointmentCreate, db: Session = Depends(get_db)):
    return booking.book_appointment(db, payload.doctor_id, payload.patient_id, payload.start_time)


@router.patch("/{appointment_id}/cancel", response_model=AppointmentOut)
def cancel(appointment_id: int, payload: CancelRequest, db: Session = Depends(get_db)):
    return booking.cancel_appointment(db, appointment_id, payload.reason)


@router.patch("/{appointment_id}/reschedule", response_model=AppointmentOut)
def reschedule(appointment_id: int, payload: RescheduleRequest, db: Session = Depends(get_db)):
    return booking.reschedule_appointment(db, appointment_id, payload.start_time)
