from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Patient
from app.schemas import AppointmentOut, PatientCreate, PatientOut
from app.services import booking

router = APIRouter(prefix="/patients", tags=["patients"])


@router.post("", response_model=PatientOut, status_code=201)
def create_patient(payload: PatientCreate, db: Session = Depends(get_db)):
    patient = Patient(**payload.model_dump())
    db.add(patient)
    db.commit()
    return patient


@router.get("/{patient_id}/appointments", response_model=list[AppointmentOut])
def upcoming(patient_id: int, db: Session = Depends(get_db)):
    return booking.upcoming_appointments(db, patient_id)
