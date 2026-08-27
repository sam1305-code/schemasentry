CREATE TABLE orders (
  id VARCHAR(36) NOT NULL,
  customer_id BIGINT NOT NULL,
  total DECIMAL,
  channel VARCHAR(20),
  PRIMARY KEY (id)
);

