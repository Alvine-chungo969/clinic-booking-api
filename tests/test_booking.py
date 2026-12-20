import datetime as dt

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import BOOKED, CANCELLED, Appointment
from tests.conftest import SATURDAY, TUESDAY, book


def test_book_valid_slot(client, ids):
    r = book(client, ids, f"{TUESDAY}T09:00:00")
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "booked"
    assert body["start_time"] == f"{TUESDAY}T09:00:00"
    assert body["end_time"] == f"{TUESDAY}T09:30:00"


def test_double_booking_same_doctor_is_409(client, ids):
    assert book(client, ids, f"{TUESDAY}T09:00:00").status_code == 201
    r = book(client, ids, f"{TUESDAY}T09:00:00", patient=ids.patient2)
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "slot_taken"


def test_same_time_with_different_doctor_is_fine(client, ids):
    assert book(client, ids, f"{TUESDAY}T09:00:00").status_code == 201
    assert book(client, ids, f"{TUESDAY}T09:00:00", doctor=ids.doctor2, patient=ids.patient2).status_code == 201


@pytest.mark.parametrize(
    "start",
    [
        f"{TUESDAY}T08:30:00",  # before opening
        f"{TUESDAY}T12:00:00",  # lunch break
        f"{TUESDAY}T17:00:00",  # closing time: slot would end after 17:00
        f"{SATURDAY}T10:00:00",  # doctor doesn't work Saturdays
    ],
)
def test_outside_working_hours_is_422(client, ids, start):
    r = book(client, ids, start)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "outside_working_hours"


def test_first_and_last_slots_of_a_block_are_bookable(client, ids):
    assert book(client, ids, f"{TUESDAY}T09:00:00").status_code == 201
    assert book(client, ids, f"{TUESDAY}T11:30:00").status_code == 201  # ends exactly 12:00
    assert book(client, ids, f"{TUESDAY}T16:30:00").status_code == 201  # ends exactly 17:00


def test_past_slot_is_422(client, ids):
    r = book(client, ids, "2027-01-04T09:00:00")  # "now" is Monday 10:00
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "slot_in_past"


def test_slot_within_one_hour_is_rejected_but_exactly_one_hour_is_ok(client, ids):
    too_soon = book(client, ids, "2027-01-04T10:30:00")
    assert too_soon.status_code == 422
    assert too_soon.json()["error"]["code"] == "too_soon"
    assert book(client, ids, "2027-01-04T11:00:00").status_code == 201


def test_misaligned_start_is_422(client, ids):
    r = book(client, ids, f"{TUESDAY}T09:15:00")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_slot_boundary"


def test_timezone_aware_input_is_converted_to_clinic_time(client, ids):
    # 06:00 UTC == 09:00 in Nairobi (UTC+3)
    r = book(client, ids, f"{TUESDAY}T06:00:00Z")
    assert r.status_code == 201
    assert r.json()["start_time"] == f"{TUESDAY}T09:00:00"


def test_unknown_doctor_and_patient_are_404(client, ids):
    r = client.post("/appointments", json={"doctor_id": 999, "patient_id": ids.patient, "start_time": f"{TUESDAY}T09:00:00"})
    assert r.status_code == 404 and r.json()["error"]["code"] == "doctor_not_found"
    r = client.post("/appointments", json={"doctor_id": ids.doctor, "patient_id": 999, "start_time": f"{TUESDAY}T09:00:00"})
    assert r.status_code == 404 and r.json()["error"]["code"] == "patient_not_found"


def test_bad_payload_is_422_with_error_envelope(client, ids):
    r = client.post("/appointments", json={"doctor_id": ids.doctor})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_request"


def test_database_itself_refuses_two_active_bookings_for_one_slot(db, ids):
    """Even if the app-level check were skipped (a race), the unique index holds."""
    start = dt.datetime(2027, 1, 5, 9, 0)
    end = start + dt.timedelta(minutes=30)

    def row(status):
        return Appointment(doctor_id=ids.doctor, patient_id=ids.patient, start_time=start, end_time=end, status=status)

    db.add(row(BOOKED))
    db.commit()
    db.add(row(CANCELLED))  # cancelled duplicates are allowed
    db.commit()
    db.add(row(BOOKED))
    with pytest.raises(IntegrityError):
        db.commit()
