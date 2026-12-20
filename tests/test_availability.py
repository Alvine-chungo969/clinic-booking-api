from tests.conftest import SATURDAY, TUESDAY, book


def slots_for(client, doctor_id, day):
    r = client.get(f"/doctors/{doctor_id}/availability", params={"date": day})
    assert r.status_code == 200
    return [s["start_time"] for s in r.json()["slots"]]


def test_full_day_has_twelve_slots_and_skips_lunch(client, ids):
    slots = slots_for(client, ids.doctor, TUESDAY)
    assert len(slots) == 12  # 09-12 = 6, 14-17 = 6
    assert f"{TUESDAY}T09:00:00" in slots
    assert f"{TUESDAY}T11:30:00" in slots
    assert f"{TUESDAY}T12:00:00" not in slots
    assert f"{TUESDAY}T16:30:00" in slots
    assert f"{TUESDAY}T17:00:00" not in slots


def test_booked_slot_disappears(client, ids):
    book(client, ids, f"{TUESDAY}T09:00:00")
    slots = slots_for(client, ids.doctor, TUESDAY)
    assert f"{TUESDAY}T09:00:00" not in slots
    assert len(slots) == 11


def test_other_doctors_slot_is_unaffected(client, ids):
    book(client, ids, f"{TUESDAY}T09:00:00")
    assert f"{TUESDAY}T09:00:00" in slots_for(client, ids.doctor2, TUESDAY)


def test_day_off_returns_empty_list_not_error(client, ids):
    assert slots_for(client, ids.doctor, SATURDAY) == []


def test_today_hides_slots_that_can_no_longer_be_booked(client, ids):
    # "now" is Monday 10:00, so the earliest bookable slot is 11:00
    slots = slots_for(client, ids.doctor, "2027-01-04")
    assert slots[0] == "2027-01-04T11:00:00"
    assert len(slots) == 2 + 6  # 11:00, 11:30 + the whole afternoon


def test_past_date_returns_empty(client, ids):
    assert slots_for(client, ids.doctor, "2027-01-03") == []


def test_unknown_doctor_is_404(client, ids):
    r = client.get("/doctors/999/availability", params={"date": TUESDAY})
    assert r.status_code == 404


def test_missing_or_bad_date_is_422(client, ids):
    assert client.get(f"/doctors/{ids.doctor}/availability").status_code == 422
    assert client.get(f"/doctors/{ids.doctor}/availability", params={"date": "not-a-date"}).status_code == 422
