CREATE TABLE orders (
  id VARCHAR(36) NOT NULL,
  customer_id VARCHAR(36),
  total DECIMAL,
  PRIMARY KEY (id)
);

