# Author / Owner: Muhammet Serhat Baskan (820210311)

from flask import Flask, redirect, url_for
from routes.auth_routes import auth_bp
from routes.product_routes import product_bp
from routes.order_routes import order_bp

app = Flask(__name__)
app.secret_key = "itu_blg_db_systems_secret_key_2026"

app.register_blueprint(auth_bp)
app.register_blueprint(product_bp)
app.register_blueprint(order_bp)

@app.route("/")
def index():
    return redirect(url_for("product.catalog"))

if __name__ == "__main__":
    app.run(debug=True, port=5000)
