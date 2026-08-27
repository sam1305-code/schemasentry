"""Generated customer profile client usage retained to test contract inference."""
CUSTOMER_PROFILE_SERVICE = "customer-profile-service"

def profile_key(response: dict) -> str:
    # Direct v1 contract dependency: no compatibility adapter exists here.
    return response["customerId"]

