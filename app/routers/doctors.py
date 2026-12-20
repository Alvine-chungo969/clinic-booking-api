import datetime as dt

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config
from app.database import get_db
from app.models import Doctor
from app.schemas import AvailabilityOut, DoctorOut, SlotOut
from app.services import booking

router = APIRouter(prefix="/doctors", tags=["doctors"])


@router.get("", response_model=list[DoctorOut])
def list_doctors(db: Session = Depends(get_db)):
    return db.scalars(select(Doctor).order_by(Doctor.id)).all()


@router.get("/{doctor_id}/availability", response_model=AvailabilityOut)
def availability(
    doctor_id: int,
    date: dt.date = Query(..., description="YYYY-MM-DD, in clinic local time"),
    db: Session = Depends(get_db),
):
    slots = booking.get_availability(db, doctor_id, date)
    return AvailabilityOut(
        doctor_id=doctor_id,
        date=date,
        slot_minutes=config.SLOT_MINUTES,
        slots=[SlotOut(start_time=s, end_time=e) for s, e in slots],
    )
