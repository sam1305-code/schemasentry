# Recommendation Service

Calls customer-profile-service `/customers/{id}` and directly reads `customerId` and `tier` through
the generated client. Analytics consumes the resulting recommendation event, including customerId.

