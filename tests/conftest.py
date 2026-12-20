import datetime as dt
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Doctor, Patient, WorkingHours
from app.services import booking

# Monday 4 Jan 2027, 10:00 clinic time. Every test runs "at" this moment,
# so results never depend on when the suite is run.
FAKE_NOW = dt.datetime(2027, 1, 4, 10, 0, 0)
TUESDAY = "2027-01-05"
SATURDAY = "2027-01-09"


@pytest.fixture(autouse=True)
def fixed_now(monkeypatch):
    monkeypatch.setattr(booking, "clinic_now", lambda: FAKE_NOW)


@pytest.fixture()
def session_factory():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    engine.dispose()


@pytest.fixture()
def db(session_factory):
    session = session_factory()
    yield session
    session.close()


@pytest.fixture()
def client(session_factory):
    def override():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def ids(db):
    """Two doctors (Mon-Fri 09-12 and 14-17) and two patients."""

    def make_doctor(name):
        d = Doctor(name=name, specialty="GP")
        for weekday in range(5):
            d.working_hours.append(WorkingHours(weekday=weekday, start_time=dt.time(9), end_time=dt.time(12)))
            d.working_hours.append(WorkingHours(weekday=weekday, start_time=dt.time(14), end_time=dt.time(17)))
        return d

    d1, d2 = make_doctor("Dr. One"), make_doctor("Dr. Two")
    p1, p2 = Patient(name="Patient One"), Patient(name="Patient Two")
    db.add_all([d1, d2, p1, p2])
    db.commit()
    return SimpleNamespace(doctor=d1.id, doctor2=d2.id, patient=p1.id, patient2=p2.id)


def book(client, ids, start, *, doctor=None, patient=None):
    return client.post(
        "/appointments",
        json={
            "doctor_id": doctor or ids.doctor,
            "patient_id": patient or ids.patient,
            "start_time": start,
        },
    )
