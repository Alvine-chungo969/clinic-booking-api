from tests.conftest import SATURDAY, TUESDAY, book


def make(client, ids, start=f"{TUESDAY}T09:00:00", **kw):
    r = book(client, ids, start, **kw)
    assert r.status_code == 201
    return r.json()["id"]


# ---------- cancel ----------

def test_cancel_stores_reason_and_frees_the_slot(client, ids):
    appt_id = make(client, ids)
    r = client.patch(f"/appointments/{appt_id}/cancel", json={"reason": "Feeling better"})
    assert r.status_code == 200
    assert r.json()["status"] == "cancelled"
    assert r.json()["cancel_reason"] == "Feeling better"
    # someone else can now take it
    assert book(client, ids, f"{TUESDAY}T09:00:00", patient=ids.patient2).status_code == 201


def test_cancel_twice_is_409(client, ids):
    appt_id = make(client, ids)
    client.patch(f"/appointments/{appt_id}/cancel", json={"reason": "Changed plans"})
    r = client.patch(f"/appointments/{appt_id}/cancel", json={"reason": "Changed plans"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "already_cancelled"


def test_cancel_requires_a_reason(client, ids):
    appt_id = make(client, ids)
    assert client.patch(f"/appointments/{appt_id}/cancel", json={}).status_code == 422
    assert client.patch(f"/appointments/{appt_id}/cancel", json={"reason": "   "}).status_code == 422


def test_cancel_unknown_appointment_is_404(client, ids):
    r = client.patch("/appointments/999/cancel", json={"reason": "whatever"})
    assert r.status_code == 404


# ---------- reschedule ----------

def test_reschedule_moves_appointment_and_frees_old_slot(client, ids):
    appt_id = make(client, ids)
    r = client.patch(f"/appointments/{appt_id}/reschedule", json={"start_time": f"{TUESDAY}T10:00:00"})
    assert r.status_code == 200
    assert r.json()["id"] == appt_id
    assert r.json()["start_time"] == f"{TUESDAY}T10:00:00"
    assert r.json()["end_time"] == f"{TUESDAY}T10:30:00"

    slots = [s["start_time"] for s in client.get(f"/doctors/{ids.doctor}/availability", params={"date": TUESDAY}).json()["slots"]]
    assert f"{TUESDAY}T09:00:00" in slots      # old slot is free again
    assert f"{TUESDAY}T10:00:00" not in slots  # new slot is taken


def test_reschedule_into_taken_slot_is_409_and_changes_nothing(client, ids):
    first = make(client, ids, f"{TUESDAY}T09:00:00")
    make(client, ids, f"{TUESDAY}T10:00:00", patient=ids.patient2)
    r = client.patch(f"/appointments/{first}/reschedule", json={"start_time": f"{TUESDAY}T10:00:00"})
    assert r.status_code == 409
    # still where it was: 09:00 is still occupied
    assert book(client, ids, f"{TUESDAY}T09:00:00", patient=ids.patient2).status_code == 409


def test_reschedule_cancelled_appointment_is_409(client, ids):
    appt_id = make(client, ids)
    client.patch(f"/appointments/{appt_id}/cancel", json={"reason": "Changed plans"})
    r = client.patch(f"/appointments/{appt_id}/reschedule", json={"start_time": f"{TUESDAY}T10:00:00"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "appointment_cancelled"


def test_reschedule_gets_the_same_validation_as_a_new_booking(client, ids):
    appt_id = make(client, ids)
    cases = {
        f"{TUESDAY}T12:30:00": "outside_working_hours",
        f"{SATURDAY}T10:00:00": "outside_working_hours",
        "2027-01-04T08:00:00": "slot_in_past",
        "2027-01-04T10:30:00": "too_soon",
        f"{TUESDAY}T10:10:00": "invalid_slot_boundary",
    }
    for start, code in cases.items():
        r = client.patch(f"/appointments/{appt_id}/reschedule", json={"start_time": start})
        assert r.status_code == 422, start
        assert r.json()["error"]["code"] == code, start
    # original booking untouched
    assert book(client, ids, f"{TUESDAY}T09:00:00", patient=ids.patient2).status_code == 409


def test_reschedule_to_same_time_is_422(client, ids):
    appt_id = make(client, ids)
    r = client.patch(f"/appointments/{appt_id}/reschedule", json={"start_time": f"{TUESDAY}T09:00:00"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "same_slot"


def test_reschedule_unknown_appointment_is_404(client, ids):
    r = client.patch("/appointments/999/reschedule", json={"start_time": f"{TUESDAY}T10:00:00"})
    assert r.status_code == 404
