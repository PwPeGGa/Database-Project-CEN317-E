-- Author / Owner: Muhammet Serhat Baskan (820210311)
-- Tables: customers & customer_addresses (Serhat), products & product_reviews (Ahmet Ekici), orders & order_items (Ahmet Emin Tepe)

DROP TABLE IF EXISTS order_items CASCADE;
DROP TABLE IF EXISTS orders CASCADE;
DROP TABLE IF EXISTS product_reviews CASCADE;
DROP TABLE IF EXISTS products CASCADE;
DROP TABLE IF EXISTS customer_addresses CASCADE;
DROP TABLE IF EXISTS customers CASCADE;

-- 1. Member 1 (Serhat): Customers (6 non-key columns)
CREATE TABLE customers (
    customer_id SERIAL PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    phone_number VARCHAR(30) NOT NULL,
    registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    loyalty_points INTEGER DEFAULT 0 NOT NULL CHECK (loyalty_points >= 0)
);

-- 2. Member 1 (Serhat): Customer_Addresses (6 non-key columns + 1 FK)
CREATE TABLE customer_addresses (
    address_id SERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id) ON DELETE CASCADE,
    address_title VARCHAR(50) NOT NULL,
    city VARCHAR(80) NOT NULL,
    district VARCHAR(80) NOT NULL,
    postal_code VARCHAR(20) NOT NULL,
    street_address TEXT NOT NULL,
    is_default BOOLEAN DEFAULT FALSE NOT NULL
);

-- 3. Member 2 (Ahmet Ekici): Products (7 non-key columns)
CREATE TABLE products (
    product_id SERIAL PRIMARY KEY,
    stock_code VARCHAR(40) UNIQUE NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,
    unit_price NUMERIC(10, 2) NOT NULL CHECK (unit_price >= 0),
    stock_quantity INTEGER NOT NULL DEFAULT 50 CHECK (stock_quantity >= 0),
    category_name VARCHAR(80) NOT NULL,
    is_active BOOLEAN DEFAULT TRUE NOT NULL
);

-- 4. Member 2 (Ahmet Ekici): Product_Reviews (5 non-key columns + 2 FKs)
CREATE TABLE product_reviews (
    review_id SERIAL PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES products(product_id) ON DELETE CASCADE,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id) ON DELETE CASCADE,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    review_title VARCHAR(150) NOT NULL,
    comment_text TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    helpful_votes INTEGER DEFAULT 0 NOT NULL CHECK (helpful_votes >= 0)
);

-- 5. Member 3 (Ahmet Emin Tepe): Orders (7 non-key columns + 1 FK)
CREATE TABLE orders (
    order_id SERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id) ON DELETE CASCADE,
    invoice_no VARCHAR(40) NOT NULL,
    order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL DEFAULT 0.00 CHECK (total_amount >= 0),
    shipping_address TEXT NOT NULL,
    payment_method VARCHAR(40) NOT NULL,
    order_status VARCHAR(30) NOT NULL DEFAULT 'Preparing',
    tracking_number VARCHAR(60) NOT NULL
);

-- 6. Member 3 (Ahmet Emin Tepe): Order_Items (5 non-key columns + 2 FKs)
CREATE TABLE order_items (
    order_item_id SERIAL PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(product_id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(10, 2) NOT NULL CHECK (unit_price >= 0),
    discount_rate NUMERIC(4, 2) NOT NULL DEFAULT 0.00 CHECK (discount_rate BETWEEN 0 AND 1),
    subtotal NUMERIC(12, 2) NOT NULL CHECK (subtotal >= 0),
    item_notes VARCHAR(255) NOT NULL DEFAULT 'Standard packaging'
);
