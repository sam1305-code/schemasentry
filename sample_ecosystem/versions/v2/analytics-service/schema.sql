CREATE TABLE profile_events (
  id BIGINT NOT NULL,
  customer_id BIGINT,
  payload JSON,
  received_at TIMESTAMP,
  PRIMARY KEY (id)
);

