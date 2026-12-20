import datetime as dt

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AppointmentCreate(BaseModel):
    doctor_id: int
    patient_id: int
    start_time: dt.datetime


class RescheduleRequest(BaseModel):
    start_time: dt.datetime


class CancelRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)

    @field_validator("reason")
    @classmethod
    def not_blank(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 3:
            raise ValueError("reason must be at least 3 characters")
        return v


class AppointmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    doctor_id: int
    patient_id: int
    start_time: dt.datetime
    end_time: dt.datetime
    status: str
    cancel_reason: str | None = None


class SlotOut(BaseModel):
    start_time: dt.datetime
    end_time: dt.datetime


class AvailabilityOut(BaseModel):
    doctor_id: int
    date: dt.date
    slot_minutes: int
    slots: list[SlotOut]


class WorkingHoursOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    weekday: int
    start_time: dt.time
    end_time: dt.time


class DoctorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    specialty: str | None = None
    working_hours: list[WorkingHoursOut] = []


class PatientCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str | None = None
    email: str | None = None


class PatientOut(PatientCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
