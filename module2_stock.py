# module2_stock.py
# MODULE 2: Stock and Money
# Pages: purchases, stock list, simulation, expenses, profit

import math
import datetime
from flask import Blueprint, render_template, request, redirect, flash
from database import get_db
from helpers import log_activity, add_alert, is_admin

module2 = Blueprint("module2", __name__)


# ------------------------------------------------------------
# SHARED FUNCTIONS (Module 1 and Module 3 call these)
# ------------------------------------------------------------

def get_stock(product_id):
    # returns how many pieces of this product we have
    db = get_db()
    product = db.execute("SELECT stock FROM products WHERE id = ?", (product_id,)).fetchone()
    db.close()
    if product is None:
        return 0
    return product["stock"]


def reduce_stock(product_id, quantity):
    # called when an order is placed
    db = get_db()
    db.execute("UPDATE products SET stock = stock - ? WHERE id = ?", (quantity, product_id))
    db.commit()
    db.close()
    check_low_stock(product_id)


def add_stock(product_id, quantity):
    # called for purchases, cancelled orders and resellable returns
    db = get_db()
    db.execute("UPDATE products SET stock = stock + ? WHERE id = ?", (quantity, product_id))
    db.commit()
    db.close()


def check_low_stock(product_id):
    # makes an alert if the stock is at or below the reorder point
    db = get_db()
    product = db.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    db.close()
    if product["stock"] <= product["reorder_point"]:
        add_alert("Low stock: " + product["name"] + " has only " + str(product["stock"])
                  + " left (reorder point is " + str(product["reorder_point"]) + ")")


def calculate_profit(start_date, end_date):
    # Profit = Sales after discounts - Cost of products sold - Expenses
    # Returned and cancelled orders are not counted as sales.
    # Dates are text like "2026-12-01".
    db = get_db()

    orders = db.execute("""SELECT id, total FROM orders
                           WHERE status IN ('Placed', 'Delivered')
                           AND order_date >= ? AND order_date <= ?""", (start_date, end_date)).fetchall()
    sales = 0
    cost = 0
    for o in orders:
        sales = sales + o["total"]
        items = db.execute("SELECT quantity, cost FROM order_items WHERE order_id = ?", (o["id"],)).fetchall()
        for item in items:
            cost = cost + item["quantity"] * item["cost"]

    expenses = db.execute("""SELECT SUM(amount) FROM expenses
                             WHERE expense_date >= ? AND expense_date <= ?""",
                          (start_date, end_date)).fetchone()[0]
    if expenses is None:
        expenses = 0
    db.close()

    profit = sales - cost - expenses
    return {"sales": sales, "cost": cost, "expenses": expenses, "profit": profit}


# ------------------------------------------------------------
# SUPPLIER PURCHASES
# ------------------------------------------------------------

@module2.route("/purchases", methods=["GET", "POST"])
def purchases():
    if request.method == "POST":
        try:
            product_id = int(request.form["product_id"])
            quantity = int(request.form["quantity"])
            unit_cost = float(request.form["unit_cost"])
        except ValueError:
            flash("Please enter valid numbers.")
            return redirect("/purchases")

        supplier = request.form["supplier"].strip()
        if quantity <= 0 or unit_cost < 0 or supplier == "":
            flash("Please fill the form correctly.")
            return redirect("/purchases")

        db = get_db()
        db.execute("""INSERT INTO purchases (product_id, supplier, quantity, unit_cost, purchase_date)
                      VALUES (?, ?, ?, ?, date('now'))""", (product_id, supplier, quantity, unit_cost))
        db.commit()
        db.close()

        add_stock(product_id, quantity)   # stock goes up automatically
        log_activity("Purchase of " + str(quantity) + " pieces from " + supplier)
        flash("Purchase saved and stock updated.")
        return redirect("/purchases")

    db = get_db()
    all_products = db.execute("SELECT * FROM products ORDER BY name").fetchall()
    history = db.execute("""SELECT purchases.*, products.name AS product_name
                            FROM purchases JOIN products ON purchases.product_id = products.id
                            ORDER BY purchases.id DESC""").fetchall()
    db.close()
    return render_template("module2/purchases.html", products=all_products, history=history)


# ------------------------------------------------------------
# STOCK LIST
# ------------------------------------------------------------

@module2.route("/stock")
def stock():
    db = get_db()
    all_products = db.execute("SELECT * FROM products ORDER BY name").fetchall()
    db.close()
    return render_template("module2/stock.html", products=all_products)


# ------------------------------------------------------------
# INVENTORY SIMULATION
# Reorder Point = Average Daily Sales x Delivery Days + Safety Stock
# ------------------------------------------------------------

@module2.route("/simulation", methods=["GET", "POST"])
def simulation():
    # read the numbers from the form (or use default numbers the first time)
    try:
        delivery_days = float(request.form.get("delivery_days", 3))
        safety_stock = float(request.form.get("safety_stock", 5))
        increase = float(request.form.get("increase", 30))
    except ValueError:
        delivery_days = 3
        safety_stock = 5
        increase = 30

    # we look at the last 30 days of sales
    start = (datetime.date.today() - datetime.timedelta(days=30)).isoformat()

    db = get_db()
    all_products = db.execute("SELECT * FROM products ORDER BY name").fetchall()
    rows = []
    for p in all_products:
        sold = db.execute("""SELECT SUM(order_items.quantity)
                             FROM order_items JOIN orders ON order_items.order_id = orders.id
                             WHERE order_items.product_id = ?
                             AND orders.status IN ('Placed', 'Delivered')
                             AND orders.order_date >= ?""", (p["id"], start)).fetchone()[0]
        if sold is None:
            sold = 0

        average_daily = sold / 30
        normal_point = math.ceil(average_daily * delivery_days + safety_stock)
        whatif_point = math.ceil(average_daily * (1 + increase / 100) * delivery_days + safety_stock)

        if p["stock"] <= whatif_point:
            advice = "Order more stock"
        else:
            advice = "Stock is enough"

        row = {"name": p["name"], "stock": p["stock"], "sold": sold,
               "average_daily": round(average_daily, 2),
               "normal_point": normal_point, "whatif_point": whatif_point, "advice": advice}
        rows.append(row)
    db.close()

    return render_template("module2/simulation.html", rows=rows, delivery_days=delivery_days,
                           safety_stock=safety_stock, increase=increase)


# ------------------------------------------------------------
# EXPENSES AND INVESTED MONEY
# ------------------------------------------------------------

@module2.route("/expenses", methods=["GET", "POST"])
def expenses():
    if request.method == "POST":
        form_type = request.form["form_type"]
        try:
            amount = float(request.form["amount"])
        except ValueError:
            flash("Please enter a valid amount.")
            return redirect("/expenses")
        note = request.form.get("note", "").strip()

        if amount <= 0:
            flash("Amount must be more than 0.")
            return redirect("/expenses")

        db = get_db()
        if form_type == "expense":
            category = request.form["category"].strip()
            db.execute("INSERT INTO expenses (expense_date, category, amount, note) VALUES (date('now'), ?, ?, ?)",
                       (category, amount, note))
            message = "Added expense " + category + " " + str(amount)
        else:
            if not is_admin():
                db.close()
                flash("Only admins can record invested money.")
                return redirect("/expenses")
            db.execute("INSERT INTO investments (invest_date, amount, note) VALUES (date('now'), ?, ?)",
                       (amount, note))
            message = "Added invested money " + str(amount)
        db.commit()
        db.close()

        log_activity(message)
        flash("Saved.")
        return redirect("/expenses")

    db = get_db()
    all_expenses = db.execute("SELECT * FROM expenses ORDER BY id DESC").fetchall()
    all_investments = db.execute("SELECT * FROM investments ORDER BY id DESC").fetchall()
    db.close()
    return render_template("module2/expenses.html", expenses=all_expenses, investments=all_investments)


# ------------------------------------------------------------
# PROFIT SUMMARY (admin only)
# ------------------------------------------------------------

@module2.route("/profit")
def profit():
    if not is_admin():
        flash("Only admins can see profit.")
        return redirect("/")

    overall = calculate_profit("0000-01-01", "9999-12-31")

    db = get_db()
    invested = db.execute("SELECT SUM(amount) FROM investments").fetchone()[0]
    if invested is None:
        invested = 0

    # profit for each product (before discounts, because discount is given on the whole order)
    rows = db.execute("""SELECT products.name AS name,
                                SUM(order_items.quantity) AS units,
                                SUM(order_items.quantity * order_items.price) AS revenue,
                                SUM(order_items.quantity * order_items.cost) AS cost
                         FROM order_items
                         JOIN orders ON order_items.order_id = orders.id
                         JOIN products ON order_items.product_id = products.id
                         WHERE orders.status IN ('Placed', 'Delivered')
                         GROUP BY products.id""").fetchall()
    db.close()

    product_profits = []
    for r in rows:
        product_profits.append({"name": r["name"], "units": r["units"], "revenue": r["revenue"],
                                "cost": r["cost"], "profit": r["revenue"] - r["cost"]})

    return render_template("module2/profit.html", overall=overall, invested=invested,
                           product_profits=product_profits)
