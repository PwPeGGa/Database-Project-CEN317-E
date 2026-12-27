# Author / Owner: Ahmet Ekici (820220310)
# Tables: products, product_reviews

from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from db import fetch_all, fetch_one, execute_query

product_bp = Blueprint("product", __name__, url_prefix="/products")

@product_bp.route("/")
def catalog():
    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()
    only_in_stock = request.args.get("in_stock") == "on"

    sql = """
        SELECT p.product_id, p.stock_code, p.product_name, p.description,
               p.unit_price, p.stock_quantity, p.category_name, p.is_active,
               COALESCE(ROUND(AVG(r.rating), 1), 0) AS avg_rating,
               COUNT(r.review_id) AS review_count
        FROM products p
        LEFT JOIN product_reviews r ON p.product_id = r.product_id
        WHERE p.is_active = TRUE
    """
    params = []

    if search:
        sql += " AND (LOWER(p.product_name) LIKE %s OR LOWER(p.stock_code) LIKE %s)"
        params.extend([f"%{search.lower()}%", f"%{search.lower()}%"])
    if category:
        sql += " AND p.category_name = %s"
        params.append(category)
    if only_in_stock:
        sql += " AND p.stock_quantity > 0"

    sql += """
        GROUP BY p.product_id
        ORDER BY p.product_id ASC
        LIMIT 60;
    """
    products = fetch_all(sql, tuple(params))
    categories = fetch_all("SELECT DISTINCT category_name FROM products ORDER BY category_name ASC;")
    return render_template(
        "products/catalog.html",
        products=products,
        categories=[c["category_name"] for c in categories],
        search=search,
        selected_category=category,
        only_in_stock=only_in_stock
    )

@product_bp.route("/manage", methods=["GET", "POST"])
def manage_products():
    if request.method == "POST":
        stock_code = request.form.get("stock_code", "").strip().upper()
        product_name = request.form.get("product_name", "").strip()
        description = request.form.get("description", "").strip()
        unit_price = request.form.get("unit_price", "0").strip()
        stock_quantity = request.form.get("stock_quantity", "0").strip()
        category_name = request.form.get("category_name", "").strip()
        is_active = True if request.form.get("is_active") == "on" else False

        try:
            price_val = float(unit_price)
            stock_val = int(stock_quantity)
            if not all([stock_code, product_name, description, category_name]) or price_val < 0 or stock_val < 0:
                raise ValueError("Invalid input")

            execute_query(
                """
                INSERT INTO products (stock_code, product_name, description, unit_price, stock_quantity, category_name, is_active)
                VALUES (%s, %s, %s, %s, %s, %s, %s);
                """,
                (stock_code, product_name, description, price_val, stock_val, category_name, is_active)
            )
            flash("Product added to catalog.", "success")
        except Exception as e:
            flash(f"Could not add product: {e}", "danger")
        return redirect(url_for("product.manage_products"))

    products = fetch_all("SELECT * FROM products ORDER BY product_id DESC LIMIT 50;")
    return render_template("products/manage_products.html", products=products)

@product_bp.route("/update/<int:product_id>", methods=["POST"])
def update_product(product_id):
    product_name = request.form.get("product_name", "").strip()
    unit_price = float(request.form.get("unit_price", 0))
    stock_quantity = int(request.form.get("stock_quantity", 0))
    category_name = request.form.get("category_name", "").strip()
    is_active = True if request.form.get("is_active") == "on" else False

    execute_query(
        """
        UPDATE products
        SET product_name = %s, unit_price = %s, stock_quantity = %s, category_name = %s, is_active = %s
        WHERE product_id = %s;
        """,
        (product_name, unit_price, stock_quantity, category_name, is_active, product_id)
    )
    flash("Product updated.", "success")
    return redirect(url_for("product.manage_products"))

@product_bp.route("/delete/<int:product_id>", methods=["POST"])
def delete_product(product_id):
    try:
        execute_query("DELETE FROM products WHERE product_id = %s;", (product_id,))
        flash("Product deleted.", "info")
    except Exception:
        flash("Cannot delete product referenced by existing orders. Set it inactive instead.", "warning")
    return redirect(url_for("product.manage_products"))

@product_bp.route("/<int:product_id>", methods=["GET", "POST"])
def product_detail(product_id):
    product = fetch_one("SELECT * FROM products WHERE product_id = %s;", (product_id,))
    if not product:
        flash("Product not found.", "danger")
        return redirect(url_for("product.catalog"))

    if request.method == "POST":
        if "customer_id" not in session:
            flash("Please log in to write a review.", "warning")
            return redirect(url_for("auth.login"))

        rating = int(request.form.get("rating", 5))
        review_title = request.form.get("review_title", "").strip()
        comment_text = request.form.get("comment_text", "").strip()

        if not review_title or not comment_text or not (1 <= rating <= 5):
            flash("Please complete review title, rating, and comment.", "danger")
        else:
            execute_query(
                """
                INSERT INTO product_reviews (product_id, customer_id, rating, review_title, comment_text, helpful_votes)
                VALUES (%s, %s, %s, %s, %s, 0);
                """,
                (product_id, session["customer_id"], rating, review_title, comment_text)
            )
            flash("Review submitted!", "success")
        return redirect(url_for("product.product_detail", product_id=product_id))

    reviews = fetch_all(
        """
        SELECT r.review_id, r.customer_id, r.rating, r.review_title, r.comment_text,
               r.created_at, r.helpful_votes, c.full_name
        FROM product_reviews r
        JOIN customers c ON r.customer_id = c.customer_id
        WHERE r.product_id = %s
        ORDER BY r.created_at DESC;
        """,
        (product_id,)
    )
    return render_template("products/product_detail.html", product=product, reviews=reviews)

@product_bp.route("/reviews/update/<int:review_id>", methods=["POST"])
def update_review(review_id):
    if "customer_id" not in session:
        return redirect(url_for("auth.login"))

    product_id = int(request.form.get("product_id"))
    rating = int(request.form.get("rating", 5))
    review_title = request.form.get("review_title", "").strip()
    comment_text = request.form.get("comment_text", "").strip()

    execute_query(
        """
        UPDATE product_reviews
        SET rating = %s, review_title = %s, comment_text = %s
        WHERE review_id = %s AND customer_id = %s;
        """,
        (rating, review_title, comment_text, review_id, session["customer_id"])
    )
    flash("Review updated.", "success")
    return redirect(url_for("product.product_detail", product_id=product_id))

@product_bp.route("/reviews/helpful/<int:review_id>", methods=["POST"])
def helpful_review(review_id):
    product_id = int(request.form.get("product_id"))
    execute_query(
        "UPDATE product_reviews SET helpful_votes = helpful_votes + 1 WHERE review_id = %s;",
        (review_id,)
    )
    return redirect(url_for("product.product_detail", product_id=product_id))

@product_bp.route("/reviews/delete/<int:review_id>", methods=["POST"])
def delete_review(review_id):
    if "customer_id" not in session:
        return redirect(url_for("auth.login"))
    product_id = int(request.form.get("product_id"))
    execute_query(
        "DELETE FROM product_reviews WHERE review_id = %s AND customer_id = %s;",
        (review_id, session["customer_id"])
    )
    flash("Review deleted.", "info")
    return redirect(url_for("product.product_detail", product_id=product_id))
