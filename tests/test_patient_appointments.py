from tests.conftest import TUESDAY, book


def test_upcoming_sorted_by_date_and_excludes_cancelled(client, ids):
    later = book(client, ids, "2027-01-07T15:00:00").json()["id"]
    sooner = book(client, ids, f"{TUESDAY}T09:00:00").json()["id"]
    cancelled = book(client, ids, f"{TUESDAY}T10:00:00").json()["id"]
    client.patch(f"/appointments/{cancelled}/cancel", json={"reason": "Not needed"})
    book(client, ids, f"{TUESDAY}T11:00:00", patient=ids.patient2)  # someone else's

    r = client.get(f"/patients/{ids.patient}/appointments")
    assert r.status_code == 200
    assert [a["id"] for a in r.json()] == [sooner, later]


def test_unknown_patient_is_404(client, ids):
    assert client.get("/patients/999/appointments").status_code == 404


def test_create_patient(client):
    r = client.post("/patients", json={"name": "New Person", "phone": "0711111111"})
    assert r.status_code == 201
    assert r.json()["id"] > 0
