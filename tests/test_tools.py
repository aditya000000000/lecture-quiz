from app.tools import estimate_motor_premium, get_policy_status, required_documents


def test_known_policy():
    assert get_policy_status.invoke({"policy_id": "pol-1001"})["status"] == "active"


def test_unknown_policy_returns_error():
    assert "error" in get_policy_status.invoke({"policy_id": "NOPE"})


def test_young_driver_loading():
    r = estimate_motor_premium.invoke({"driver_age": 22, "vehicle_value": 500000, "cover_type": "comprehensive"})
    assert r["age_loading_applied"] is True
    assert r["yearly_premium"] == 22750.0


def test_invalid_cover_type():
    r = estimate_motor_premium.invoke({"driver_age": 30, "vehicle_value": 1000, "cover_type": "gold"})
    assert "error" in r


def test_required_documents():
    assert "Driving licence" in required_documents.invoke({"policy_type": "motor"})["documents"]
