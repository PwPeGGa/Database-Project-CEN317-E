# Author / Owner: Muhammet Serhat Baskan (820210311)
# Tables: customers, customer_addresses

import re
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from db import fetch_one, fetch_all, execute_query

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        phone_number = request.form.get("phone_number", "").strip()

        if len(full_name) < 3 or not EMAIL_REGEX.match(email) or len(password) < 6 or len(phone_number) < 7:
            flash("Please fill all fields validly (password min 6 chars).", "danger")
            return render_template("auth/register.html")

        existing = fetch_one("SELECT customer_id FROM customers WHERE email = %s;", (email,))
        if existing:
            flash("This email address is already registered.", "warning")
            return render_template("auth/register.html")

        pw_hash = generate_password_hash(password)
        new_id = execute_query(
            """
            INSERT INTO customers (full_name, email, password_hash, phone_number, loyalty_points)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING customer_id;
            """,
            (full_name, email, pw_hash, phone_number, 50),
            return_id=True
        )
        session["customer_id"] = new_id
        session["full_name"] = full_name
        session["email"] = email
        flash("Registration successful! Welcome (+50 bonus loyalty points).", "success")
        return redirect(url_for("product.catalog"))

    return render_template("auth/register.html")

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = fetch_one(
            "SELECT customer_id, full_name, email, password_hash FROM customers WHERE email = %s;",
            (email,)
        )
        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "danger")
            return render_template("auth/login.html")

        session["customer_id"] = user["customer_id"]
        session["full_name"] = user["full_name"]
        session["email"] = user["email"]
        flash(f"Welcome back, {user['full_name']}!", "success")
        return redirect(url_for("product.catalog"))

    return render_template("auth/login.html")

@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))

@auth_bp.route("/profile", methods=["GET", "POST"])
def profile():
    if "customer_id" not in session:
        flash("Please log in to view your profile.", "warning")
        return redirect(url_for("auth.login"))

    cid = session["customer_id"]

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        phone_number = request.form.get("phone_number", "").strip()
        loyalty_points = request.form.get("loyalty_points", "0").strip()

        if len(full_name) < 3 or len(phone_number) < 7 or not loyalty_points.isdigit():
            flash("Invalid profile input values.", "danger")
        else:
            execute_query(
                """
                UPDATE customers
                SET full_name = %s, phone_number = %s, loyalty_points = %s
                WHERE customer_id = %s;
                """,
                (full_name, phone_number, int(loyalty_points), cid)
            )
            session["full_name"] = full_name
            flash("Profile updated successfully.", "success")

    customer = fetch_one(
        """
        SELECT customer_id, full_name, email, phone_number, registration_date, loyalty_points
        FROM customers WHERE customer_id = %s;
        """,
        (cid,)
    )
    all_customers = fetch_all(
        "SELECT customer_id, full_name, email, phone_number, loyalty_points FROM customers ORDER BY customer_id ASC LIMIT 20;"
    )
    return render_template("auth/profile.html", customer=customer, all_customers=all_customers)

@auth_bp.route("/profile/delete", methods=["POST"])
def delete_account():
    if "customer_id" not in session:
        return redirect(url_for("auth.login"))
    cid = session["customer_id"]
    execute_query("DELETE FROM customers WHERE customer_id = %s;", (cid,))
    session.clear()
    flash("Your account and associated records have been deleted.", "info")
    return redirect(url_for("auth.register"))

@auth_bp.route("/addresses", methods=["GET", "POST"])
def addresses():
    if "customer_id" not in session:
        flash("Please log in to manage addresses.", "warning")
        return redirect(url_for("auth.login"))

    cid = session["customer_id"]

    if request.method == "POST":
        address_title = request.form.get("address_title", "").strip()
        city = request.form.get("city", "").strip()
        district = request.form.get("district", "").strip()
        postal_code = request.form.get("postal_code", "").strip()
        street_address = request.form.get("street_address", "").strip()
        is_default = True if request.form.get("is_default") == "on" else False

        if not all([address_title, city, district, postal_code, street_address]):
            flash("All address fields are required.", "danger")
        else:
            if is_default:
                execute_query("UPDATE customer_addresses SET is_default = FALSE WHERE customer_id = %s;", (cid,))
            execute_query(
                """
                INSERT INTO customer_addresses (customer_id, address_title, city, district, postal_code, street_address, is_default)
                VALUES (%s, %s, %s, %s, %s, %s, %s);
                """,
                (cid, address_title, city, district, postal_code, street_address, is_default)
            )
            flash("New address added.", "success")
        return redirect(url_for("auth.addresses"))

    user_addresses = fetch_all(
        """
        SELECT address_id, address_title, city, district, postal_code, street_address, is_default
        FROM customer_addresses
        WHERE customer_id = %s
        ORDER BY is_default DESC, address_id ASC;
        """,
        (cid,)
    )
    return render_template("auth/addresses.html", addresses=user_addresses)

@auth_bp.route("/addresses/update/<int:address_id>", methods=["POST"])
def update_address(address_id):
    if "customer_id" not in session:
        return redirect(url_for("auth.login"))
    cid = session["customer_id"]

    address_title = request.form.get("address_title", "").strip()
    city = request.form.get("city", "").strip()
    district = request.form.get("district", "").strip()
    postal_code = request.form.get("postal_code", "").strip()
    street_address = request.form.get("street_address", "").strip()
    is_default = True if request.form.get("is_default") == "on" else False

    if is_default:
        execute_query("UPDATE customer_addresses SET is_default = FALSE WHERE customer_id = %s;", (cid,))

    execute_query(
        """
        UPDATE customer_addresses
        SET address_title = %s, city = %s, district = %s, postal_code = %s, street_address = %s, is_default = %s
        WHERE address_id = %s AND customer_id = %s;
        """,
        (address_title, city, district, postal_code, street_address, is_default, address_id, cid)
    )
    flash("Address updated.", "success")
    return redirect(url_for("auth.addresses"))

@auth_bp.route("/addresses/delete/<int:address_id>", methods=["POST"])
def delete_address(address_id):
    if "customer_id" not in session:
        return redirect(url_for("auth.login"))
    cid = session["customer_id"]
    execute_query("DELETE FROM customer_addresses WHERE address_id = %s AND customer_id = %s;", (address_id, cid))
    flash("Address deleted.", "info")
    return redirect(url_for("auth.addresses"))
