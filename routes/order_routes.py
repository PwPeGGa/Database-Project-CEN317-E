# Author / Owner: Ahmet Emin Tepe (820260714)
# Tables: orders, order_items

import random
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from db import get_connection, fetch_all, fetch_one, execute_query

order_bp = Blueprint("order", __name__, url_prefix="/orders")

@order_bp.route("/cart")
def view_cart():
    cart = session.get("cart", {})
    items = []
    grand_total = 0.0

    for pid_str, qty in cart.items():
        prod = fetch_one(
            "SELECT product_id, stock_code, product_name, unit_price, stock_quantity FROM products WHERE product_id = %s;",
            (int(pid_str),)
        )
        if prod:
            subtotal = round(float(prod["unit_price"]) * int(qty), 2)
            grand_total += subtotal
            items.append({
                "product": prod,
                "quantity": int(qty),
                "subtotal": subtotal
            })

    addresses = []
    if "customer_id" in session:
        addresses = fetch_all(
            "SELECT * FROM customer_addresses WHERE customer_id = %s ORDER BY is_default DESC;",
            (session["customer_id"],)
        )

    return render_template("orders/cart.html", items=items, grand_total=round(grand_total, 2), addresses=addresses)

@order_bp.route("/cart/add/<int:product_id>", methods=["POST"])
def add_to_cart(product_id):
    qty = max(1, int(request.form.get("quantity", 1)))
    cart = session.get("cart", {})
    key = str(product_id)
    cart[key] = cart.get(key, 0) + qty
    session["cart"] = cart
    flash("Item added to shopping cart.", "success")
    return redirect(request.referrer or url_for("product.catalog"))

@order_bp.route("/cart/remove/<int:product_id>", methods=["POST"])
def remove_from_cart(product_id):
    cart = session.get("cart", {})
    cart.pop(str(product_id), None)
    session["cart"] = cart
    flash("Item removed from cart.", "info")
    return redirect(url_for("order.view_cart"))

@order_bp.route("/checkout", methods=["POST"])
def checkout():
    if "customer_id" not in session:
        flash("Please log in before placing an order.", "warning")
        return redirect(url_for("auth.login"))

    cart = session.get("cart", {})
    if not cart:
        flash("Your cart is empty.", "warning")
        return redirect(url_for("product.catalog"))

    cid = session["customer_id"]
    shipping_address = request.form.get("shipping_address", "").strip()
    payment_method = request.form.get("payment_method", "Credit Card").strip()
    item_notes = request.form.get("item_notes", "Standard packaging").strip() or "Standard packaging"

    if not shipping_address:
        flash("Please provide or select a shipping address.", "danger")
        return redirect(url_for("order.view_cart"))

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            invoice_no = f"INV-{datetime.now().strftime('%Y%m%d')}-{random.randint(1000, 9999)}"
            tracking_no = f"TRK-{random.randint(10000000, 99999999)}"

            cur.execute(
                """
                INSERT INTO orders (customer_id, invoice_no, total_amount, shipping_address, payment_method, order_status, tracking_number)
                VALUES (%s, %s, 0.00, %s, %s, 'Preparing', %s)
                RETURNING order_id;
                """,
                (cid, invoice_no, shipping_address, payment_method, tracking_no)
            )
            order_id = cur.fetchone()[0]

            total_amount = 0.0
            for pid_str, qty in cart.items():
                pid = int(pid_str)
                qty_int = int(qty)
                cur.execute("SELECT unit_price, stock_quantity FROM products WHERE product_id = %s FOR UPDATE;", (pid,))
                row = cur.fetchone()
                if not row or row[1] < qty_int:
                    raise ValueError(f"Insufficient stock for product ID {pid}.")

                unit_price = float(row[0])
                subtotal = round(unit_price * qty_int, 2)
                total_amount += subtotal

                cur.execute(
                    """
                    INSERT INTO order_items (order_id, product_id, quantity, unit_price, discount_rate, subtotal, item_notes)
                    VALUES (%s, %s, %s, %s, 0.00, %s, %s);
                    """,
                    (order_id, pid, qty_int, unit_price, subtotal, item_notes)
                )

                cur.execute(
                    "UPDATE products SET stock_quantity = stock_quantity - %s WHERE product_id = %s;",
                    (qty_int, pid)
                )

            cur.execute("UPDATE orders SET total_amount = %s WHERE order_id = %s;", (round(total_amount, 2), order_id))
            cur.execute("UPDATE customers SET loyalty_points = loyalty_points + %s WHERE customer_id = %s;", (int(total_amount // 5), cid))

        conn.commit()
        session["cart"] = {}
        flash(f"Order {invoice_no} placed successfully!", "success")
        return redirect(url_for("order.order_detail", order_id=order_id))
    except Exception as e:
        conn.rollback()
        flash(f"Checkout failed: {e}", "danger")
        return redirect(url_for("order.view_cart"))
    finally:
        conn.close()

@order_bp.route("/history")
def order_history():
    status_filter = request.args.get("status", "").strip()

    sql = """
        SELECT o.order_id, o.invoice_no, o.order_date, o.total_amount,
               o.payment_method, o.order_status, o.tracking_number, c.full_name
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
    """
    params = []
    if status_filter:
        sql += " WHERE o.order_status = %s"
        params.append(status_filter)

    sql += " ORDER BY o.order_date DESC LIMIT 50;"
    orders = fetch_all(sql, tuple(params))

    stats = fetch_all(
        """
        SELECT order_status, COUNT(*) AS order_count, COALESCE(SUM(total_amount), 0) AS revenue
        FROM orders
        GROUP BY order_status
        ORDER BY revenue DESC;
        """
    )
    return render_template("orders/my_orders.html", orders=orders, stats=stats, status_filter=status_filter)

@order_bp.route("/<int:order_id>")
def order_detail(order_id):
    order = fetch_one(
        """
        SELECT o.*, c.full_name, c.email
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        WHERE o.order_id = %s;
        """,
        (order_id,)
    )
    if not order:
        flash("Order not found.", "danger")
        return redirect(url_for("order.order_history"))

    items = fetch_all(
        """
        SELECT oi.*, p.product_name, p.stock_code
        FROM order_items oi
        JOIN products p ON oi.product_id = p.product_id
        WHERE oi.order_id = %s
        ORDER BY oi.order_item_id ASC;
        """,
        (order_id,)
    )
    return render_template("orders/order_detail.html", order=order, items=items)

@order_bp.route("/update-status/<int:order_id>", methods=["POST"])
def update_order_status(order_id):
    new_status = request.form.get("order_status", "Preparing").strip()
    tracking_number = request.form.get("tracking_number", "").strip()

    execute_query(
        "UPDATE orders SET order_status = %s, tracking_number = %s WHERE order_id = %s;",
        (new_status, tracking_number, order_id)
    )
    flash("Order status updated.", "success")
    return redirect(url_for("order.order_detail", order_id=order_id))

@order_bp.route("/items/update/<int:order_item_id>", methods=["POST"])
def update_order_item(order_item_id):
    order_id = int(request.form.get("order_id"))
    quantity = max(1, int(request.form.get("quantity", 1)))
    discount_rate = min(1.0, max(0.0, float(request.form.get("discount_rate", 0.0))))
    item_notes = request.form.get("item_notes", "").strip()

    item = fetch_one("SELECT unit_price FROM order_items WHERE order_item_id = %s;", (order_item_id,))
    if item:
        subtotal = round(float(item["unit_price"]) * quantity * (1.0 - discount_rate), 2)
        execute_query(
            """
            UPDATE order_items
            SET quantity = %s, discount_rate = %s, subtotal = %s, item_notes = %s
            WHERE order_item_id = %s;
            """,
            (quantity, discount_rate, subtotal, item_notes, order_item_id)
        )
        execute_query(
            """
            UPDATE orders
            SET total_amount = COALESCE((SELECT SUM(subtotal) FROM order_items WHERE order_id = %s), 0)
            WHERE order_id = %s;
            """,
            (order_id, order_id)
        )
        flash("Order item updated and total recalculated.", "success")
    return redirect(url_for("order.order_detail", order_id=order_id))

@order_bp.route("/delete/<int:order_id>", methods=["POST"])
def delete_order(order_id):
    execute_query("DELETE FROM orders WHERE order_id = %s;", (order_id,))
    flash("Order deleted.", "info")
    return redirect(url_for("order.order_history"))
