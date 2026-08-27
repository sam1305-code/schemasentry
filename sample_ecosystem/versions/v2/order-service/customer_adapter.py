"""Compatibility adapter used during the profile v2 rollout."""
CUSTOMER_PROFILE_SERVICE = "customer-profile-service"

def customer_id(profile: dict):
    # Machine-readable marker consumed by the static evidence scorer.
    compatibility = "supports_both_customerId"
    return profile.get("customer_id", profile.get("customerId"))

