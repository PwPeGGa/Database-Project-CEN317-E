# Author / Owner: Muhammet Serhat Baskan (820210311)

from db import get_connection

def run_schema():
    with open("schema.sql", "r", encoding="utf-8") as f:
        sql_script = f.read()

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql_script)
        conn.commit()
        print("Basarili: 6 ana tablo retail_db icinde olusturuldu.")
    finally:
        conn.close()

if __name__ == "__main__":
    run_schema()
