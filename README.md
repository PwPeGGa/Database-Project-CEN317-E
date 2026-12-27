# UCI Online Retail II — E-Commerce Web Application

BLG 317E Database Systems Term Project (Group 2)

## Team Members
- **Muhammet Serhat Başkan** (820210311) — `customers`, `customer_addresses`
- **Ahmet Ekici** (820220310) — `products`, `product_reviews`
- **Ahmet Emin Tepe** (820260714) — `orders`, `order_items`

## Tech Stack
- **Database:** PostgreSQL
- **Backend:** Python 3, Flask, `psycopg2` (Raw SQL, no ORM)
- **Frontend:** HTML, Bootstrap 5, JavaScript

## Setup & Run
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Configure your PostgreSQL connection in `db.py` and initialize the schema:
   ```bash
   python init_db.py
   ```
3. Load the UCI Online Retail II dataset (`online_retail_II.xlsx`):
   ```bash
   python seed.py
   ```
4. Start the application:
   ```bash
   python app.py
   ```
