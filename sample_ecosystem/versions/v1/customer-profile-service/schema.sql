CREATE TABLE customers (
  customer_id VARCHAR(36) NOT NULL,
  display_name VARCHAR(200),
  legacy_code VARCHAR(30),
  email VARCHAR(255),
  PRIMARY KEY (customer_id)
);

