# Customer Profile Service

V2 migrates `customerId` string identifiers to the integer `customer_id` field. During rollout,
consumers should accept both names and serialize the new numeric identifier. The SILVER tier and
legacy code are retired. `/customers/search` is replaced by `/customers/lookup`. Recommendation,
orders, notifications, loyalty, and campaigns are known profile consumers.

