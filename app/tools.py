"""Tools the agent can call.

All data here is MOCK data, so the project runs without any real backend.
In a real system each tool would call a REST API or database.
"""
from langchain_core.tools import tool

MOCK_POLICIES = {
    "POL-1001": {"holder": "A. Sharma", "type": "motor", "status": "active", "renewal_date": "2027-03-15"},
    "POL-1002": {"holder": "R. Iyer", "type": "health", "status": "lapsed", "renewal_date": "2026-09-01"},
}

REQUIRED_DOCUMENTS = {
    "motor": ["Registration certificate (RC)", "Driving licence", "Previous policy (if renewal)"],
    "health": ["Government ID", "Address proof", "Medical history form"],
}

COVER_FACTORS = {"third_party": 0.015, "comprehensive": 0.035}


@tool
def get_policy_status(policy_id: str) -> dict:
    """Look up a policy by its ID (for example POL-1001) and return its status."""
    policy = MOCK_POLICIES.get(policy_id.upper())
    if policy is None:
        return {"error": f"No policy found with id {policy_id}"}
    return policy


@tool
def estimate_motor_premium(driver_age: int, vehicle_value: float, cover_type: str) -> dict:
    """Estimate the yearly motor insurance premium.

    cover_type must be 'third_party' or 'comprehensive'.
    """
    factor = COVER_FACTORS.get(cover_type)
    if factor is None:
        return {"error": "cover_type must be 'third_party' or 'comprehensive'"}
    if driver_age < 18:
        return {"error": "Driver must be at least 18"}
    age_loading = 1.3 if driver_age < 25 else 1.0
    premium = round(vehicle_value * factor * age_loading, 2)
    return {"yearly_premium": premium, "cover_type": cover_type, "age_loading_applied": age_loading > 1}


@tool
def required_documents(policy_type: str) -> dict:
    """List the documents needed to buy a policy of the given type ('motor' or 'health')."""
    docs = REQUIRED_DOCUMENTS.get(policy_type.lower())
    if docs is None:
        return {"error": f"Unknown policy type {policy_type}"}
    return {"policy_type": policy_type.lower(), "documents": docs}


TOOLS = [get_policy_status, estimate_motor_premium, required_documents]
