from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_split_day_over_http_and_a_mixed_day_is_rejected():
    ok = client.post("/api/calculate", json={
        "pay_basis": "monthly",
        "rate": "2600",
        "normal_hours_per_day": "8",
        "shifts": [
            {"date": "2026-12-28", "kind": "normal", "hours": "6"},
            {"date": "2026-12-28", "kind": "normal", "hours": "4"},
        ],
    })
    assert ok.status_code == 200
    assert ok.json()["sure"] == "37.50"

    bad = client.post("/api/calculate", json={
        "pay_basis": "monthly",
        "rate": "2600",
        "normal_hours_per_day": "8",
        "shifts": [
            {"date": "2026-12-28", "kind": "normal", "hours": "4"},
            {"date": "2026-12-28", "kind": "rest", "hours": "4"},
        ],
    })
    assert bad.status_code == 422
    assert "2026-12-28" in bad.json()["detail"]["en"]


def test_two_months_are_not_one_cap_over_http():
    shifts = []
    for day in range(1, 5):
        shifts.append({"date": f"2026-01-0{day}", "kind": "normal", "hours": "23"})
        shifts.append({"date": f"2026-02-0{day}", "kind": "normal", "hours": "23"})
    response = client.post("/api/calculate", json={
        "pay_basis": "monthly",
        "rate": "2600",
        "normal_hours_per_day": "8",
        "ot_hours_already_this_month": "100",
        "shifts": shifts,
    })
    body = response.json()
    assert body["sure"] == "2250.00"
    cap = [note for note in body["notes"] if "ea-hours-ot/ot-cap" in note["rule_ids"]]
    assert len(cap) == 1
    assert "104" not in cap[0]["story_en"]
    assert "will not guess" not in cap[0]["story_en"]
