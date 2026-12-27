# Author / Owner: Muhammet Serhat Baskan (820210311)

import os
import urllib.request
import zipfile
import random
from datetime import datetime, timedelta
import pandas as pd
from werkzeug.security import generate_password_hash
from db import get_connection

UCI_ZIP_URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
LOCAL_ZIP = "online_retail_II.zip"
LOCAL_XLSX = "online_retail_II.xlsx"

def ensure_dataset():
    if os.path.exists(LOCAL_XLSX):
        print(f"[1/4] Yerel veri seti bulundu: {LOCAL_XLSX}")
        return LOCAL_XLSX

    print("[1/4] Veri seti klasorde bulunamadi, UCI sunucusundan otomatik indiriliyor...")
    try:
        urllib.request.urlretrieve(UCI_ZIP_URL, LOCAL_ZIP)
        with zipfile.ZipFile(LOCAL_ZIP, "r") as zf:
            for name in zf.namelist():
                if name.endswith(".xlsx"):
                    zf.extract(name, ".")
                    if name != LOCAL_XLSX:
                        os.replace(name, LOCAL_XLSX)
                    break
        print(f"Indirme ve cikarma tamamlandi: {LOCAL_XLSX}")
        return LOCAL_XLSX
    except Exception as e:
        print(f"Otomatik indirme basarisiz oldu: {e}")
        print("Lutfen https://archive.ics.uci.edu/dataset/502/online+retail+ii adresinden indirip")
        print("online_retail_II.xlsx dosyasini proje klasorune kopyalayin.")
        return None

def seed_database():
    xlsx_path = ensure_dataset()
    if not xlsx_path or not os.path.exists(xlsx_path):
        return

    print("[2/4] Excel dosyasi okunuyor (ilk 15.000 satir isleniyor)...")
    df = pd.read_excel(xlsx_path, sheet_name=0, nrows=15000)

    # Veri temizligi
    df = df.dropna(subset=["StockCode", "Description", "Price", "Quantity", "Invoice"])
    df = df[(df["Price"] > 0.5) & (df["Quantity"] > 0)]
    df["StockCode"] = df["StockCode"].astype(str).str.strip()
    df["Description"] = df["Description"].astype(str).str.strip()
    df = df[~df["Invoice"].astype(str).str.startswith("C")]

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            # Mevcut verileri temizle (tekrar calistirmaya uygun)
            cur.execute("TRUNCATE TABLE order_items, orders, product_reviews, products, customer_addresses, customers RESTART IDENTITY CASCADE;")

            # 1. CUSTOMERS (Demo hesaplar + Veri setindeki Customer ID'lerden ornekler)
            print("[3/4] Musteriler ve adresler ekleniyor...")
            demo_password = generate_password_hash("123456")
            demo_customers = [
                ("Muhammet Serhat Baskan", "serhat@itu.edu.tr", demo_password, "+90 555 111 2233", 450),
                ("Ahmet Ekici", "ahmet.ekici@itu.edu.tr", demo_password, "+90 555 222 3344", 320),
                ("Ahmet Emin Tepe", "ahmet.tepe@itu.edu.tr", demo_password, "+90 555 333 4455", 280),
                ("Elif Yilmaz", "elif.yilmaz@example.com", demo_password, "+90 532 444 5566", 150),
                ("Caner Demir", "caner.demir@example.com", demo_password, "+90 533 555 6677", 90),
            ]

            raw_cust_ids = df["Customer ID"].dropna().unique()[:25]
            countries = df.dropna(subset=["Customer ID", "Country"]).drop_duplicates("Customer ID").set_index("Customer ID")["Country"].to_dict()

            for idx, cid in enumerate(raw_cust_ids, start=1):
                cid_int = int(cid)
                country = str(countries.get(cid, "United Kingdom"))
                demo_customers.append((
                    f"Customer #{cid_int} ({country})",
                    f"customer{cid_int}@retail-demo.com",
                    demo_password,
                    f"+44 7700 900{idx:03d}",
                    random.randint(10, 500)
                ))

            customer_ids = []
            for full_name, email, pw_hash, phone, points in demo_customers:
                cur.execute(
                    """
                    INSERT INTO customers (full_name, email, password_hash, phone_number, loyalty_points)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING customer_id;
                    """,
                    (full_name, email, pw_hash, phone, points)
                )
                customer_ids.append(cur.fetchone()[0])

            # 2. CUSTOMER_ADDRESSES
            cities = [
                ("Istanbul", "Avcilar", "34320", "Universite Mah. Kampus Yolu No:12"),
                ("Istanbul", "Sariyer", "34469", "ITU Ayazaga Kampusu Bilgisayar Fak."),
                ("London", "Westminster", "SW1A 1AA", "221B Baker Street"),
                ("Manchester", "Deansgate", "M3 2BW", "45 King Street"),
                ("Ankara", "Cankaya", "06680", "Ataturk Bulvari No:88")
            ]
            for cid in customer_ids:
                city, dist, pcode, street = random.choice(cities)
                cur.execute(
                    """
                    INSERT INTO customer_addresses (customer_id, address_title, city, district, postal_code, street_address, is_default)
                    VALUES (%s, %s, %s, %s, %s, %s, %s);
                    """,
                    (cid, "Home Address", city, dist, pcode, street, True)
                )
                if cid <= 5:
                    cur.execute(
                        """
                        INSERT INTO customer_addresses (customer_id, address_title, city, district, postal_code, street_address, is_default)
                        VALUES (%s, %s, %s, %s, %s, %s, %s);
                        """,
                        (cid, "Campus / Office", "Istanbul", "Maslak", "34485", "ITU Teknokent ARI-3 No:4", False)
                    )

            # 3. PRODUCTS (UCI Online Retail II icinden benzersiz 120 urun)
            print("[4/4] Urunler, siparisler ve yorumlar aktariliyor...")
            unique_products = df.drop_duplicates(subset=["StockCode"]).head(120)
            categories = ["Home & Decor", "Kitchen & Dining", "Gifts & Novelties", "Stationery", "Lighting", "Seasonal"]
            product_map = {}  # stock_code -> (product_id, unit_price)

            for _, row in unique_products.iterrows():
                scode = row["StockCode"][:40]
                pname = row["Description"].title()[:200]
                price = round(float(row["Price"]), 2)
                cat = random.choice(categories)
                stock = random.randint(25, 250)
                desc = f"Authentic {pname} sourced from UCI Online Retail II catalog. High quality {cat.lower()} item."

                cur.execute(
                    """
                    INSERT INTO products (stock_code, product_name, description, unit_price, stock_quantity, category_name, is_active)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING product_id;
                    """,
                    (scode, pname, desc, price, stock, cat, True)
                )
                pid = cur.fetchone()[0]
                product_map[scode] = (pid, price)

            all_product_ids = [v[0] for v in product_map.values()]

            # 4. PRODUCT_REVIEWS
            sample_reviews = [
                (5, "Great quality!", "Exactly as described, fast shipping and sturdy packaging."),
                (4, "Very nice item", "Good value for the price, looks great on my desk."),
                (5, "Exceeded expectations", "Bought two of these as gifts and everyone loved them."),
                (3, "Decent product", "Average build quality, took a few extra days to arrive."),
                (4, "Solid purchase", "Would definitely order again from this store.")
            ]
            for _ in range(45):
                pid = random.choice(all_product_ids)
                cid = random.choice(customer_ids)
                rating, title, comment = random.choice(sample_reviews)
                cur.execute(
                    """
                    INSERT INTO product_reviews (product_id, customer_id, rating, review_title, comment_text, helpful_votes)
                    VALUES (%s, %s, %s, %s, %s, %s);
                    """,
                    (pid, cid, rating, title, comment, random.randint(0, 18))
                )

            # 5. ORDERS & ORDER_ITEMS (Gercek fatura numaralariyla 50 siparis)
            invoices = df[df["StockCode"].isin(product_map.keys())].groupby("Invoice")
            payment_methods = ["Credit Card", "Bank Transfer", "Cash on Delivery"]
            statuses = ["Delivered", "Shipped", "Preparing"]
            order_count = 0

            for inv_no, group in invoices:
                if order_count >= 50:
                    break
                cid = customer_ids[order_count % len(customer_ids)]
                inv_str = str(inv_no)[:40]
                order_dt = pd.to_datetime(group["InvoiceDate"].iloc[0]).to_pydatetime()
                pay_method = random.choice(payment_methods)
                status = random.choice(statuses)
                tracking = f"TRK-{random.randint(10000000, 99999999)}"
                ship_addr = "Universite Mah. Kampus Yolu No:12, Avcilar / Istanbul"

                cur.execute(
                    """
                    INSERT INTO orders (customer_id, invoice_no, order_date, total_amount, shipping_address, payment_method, order_status, tracking_number)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING order_id;
                    """,
                    (cid, inv_str, order_dt, 0.00, ship_addr, pay_method, status, tracking)
                )
                oid = cur.fetchone()[0]

                total_order_amount = 0.0
                for _, item_row in group.head(5).iterrows():
                    scode = item_row["StockCode"]
                    pid, uprice = product_map[scode]
                    qty = max(1, min(int(item_row["Quantity"]), 10))
                    subtotal = round(qty * uprice, 2)
                    total_order_amount += subtotal

                    cur.execute(
                        """
                        INSERT INTO order_items (order_id, product_id, quantity, unit_price, discount_rate, subtotal, item_notes)
                        VALUES (%s, %s, %s, %s, %s, %s, %s);
                        """,
                        (oid, pid, qty, uprice, 0.00, subtotal, "Verified UCI Retail item")
                    )

                cur.execute(
                    "UPDATE orders SET total_amount = %s WHERE order_id = %s;",
                    (round(total_order_amount, 2), oid)
                )
                order_count += 1

        conn.commit()
        print("TAMAMLANDI: Tum tablolar UCI Online Retail II verileriyle basariyla dolduruldu!")
        print("Demo Giris Bilgisi -> Email: serhat@itu.edu.tr | Sifre: 123456")
    except Exception as e:
        conn.rollback()
        print("Hata olustu:", e)
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    seed_database()
