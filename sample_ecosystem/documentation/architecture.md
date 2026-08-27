# Ecosystem architecture

The customer profile API is the canonical source for customer identifiers and tier. Recommendation,
order, notification, loyalty, and campaign integrations consume profile data. Order is on the critical
purchase path and calls payment. Analytics ingests order events; reporting reads analytics and payment.
Consumers must tolerate additive optional properties, but required fields, removals, identifier type
changes, and removed enum values require a coordinated compatibility window.

