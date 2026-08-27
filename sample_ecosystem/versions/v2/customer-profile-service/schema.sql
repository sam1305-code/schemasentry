CREATE TABLE customers (
  customer_id BIGINT NOT NULL,
  display_name VARCHAR(200) NOT NULL,
  email VARCHAR(255),
  region VARCHAR(20),
  PRIMARY KEY (customer_id)
);

