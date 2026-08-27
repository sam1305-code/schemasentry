CREATE TABLE customer_events (
  id BIGINT NOT NULL,
  customer_id VARCHAR(36),
  payload JSON,
  PRIMARY KEY (id)
);

