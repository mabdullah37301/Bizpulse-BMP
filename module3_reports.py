
import csv
import io
import datetime
import sqlite3
from flask import Blueprint, render_template, request, redirect, session, flash, Response
from database import get_db, hash_password
from helpers import log_activity, is_admin, get_setting, set_setting
from module2_stock import calculate_profit   # profit calculation from Module 2

module3 = Blueprint("module3", __name__)


@module3.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]

        db = get_db()
        user = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        db.close()

        if user is not None and user["password_hash"] == hash_password(password):
            session["username"] = user["username"]
            session["role"] = user["role"]
            log_activity("Logged in")
            return redirect("/")

        flash("Wrong username or password.")

    return render_template("module3/login.html")


@module3.route("/logout")
def logout():
    log_activity("Logged out")
    session.clear()
    return redirect("/login")


def get_revenue(city_row):
    
    return city_row["revenue"]


def get_city_sales(start_date, end_date):
    db = get_db()
    rows = db.execute("""SELECT orders.status, orders.total, customers.city
                         FROM orders JOIN customers ON orders.customer_id = customers.id
                         WHERE orders.order_date >= ? AND orders.order_date <= ?""",
                      (start_date, end_date)).fetchall()
    db.close()

    cities = {}   
    for r in rows:
        city = r["city"]
        if city not in cities:
            cities[city] = {"city": city, "orders": 0, "revenue": 0, "returned": 0}

        cities[city]["orders"] = cities[city]["orders"] + 1
        if r["status"] == "Placed" or r["status"] == "Delivered":
            cities[city]["revenue"] = cities[city]["revenue"] + r["total"]
        if r["status"] == "Returned":
            cities[city]["returned"] = cities[city]["returned"] + 1

    result = list(cities.values())
    for c in result:
        c["return_rate"] = round(c["returned"] * 100 / c["orders"], 1)

    result.sort(key=get_revenue, reverse=True)   
    return result


@module3.route("/city-sales")
def city_sales():
    cities = get_city_sales("0000-01-01", "9999-12-31")
    return render_template("module3/city_sales.html", cities=cities)


def get_customer_scores():
    db = get_db()
    customers = db.execute("SELECT * FROM customers ORDER BY name").fetchall()

    scores = []
    for c in customers:
        orders = db.execute("SELECT status FROM orders WHERE customer_id = ?", (c["id"],)).fetchall()
        total = len(orders)
        bad = 0
        for o in orders:
            if o["status"] == "Returned" or o["status"] == "Cancelled":
                bad = bad + 1

        if total > 0:
            percent = round(bad * 100 / total, 1)
        else:
            percent = 0

        if total < 3:
            auto_label = "Not enough history"
        elif percent < 20:
            auto_label = "Low risk"
        elif percent <= 40:
            auto_label = "Medium risk"
        else:
            auto_label = "High risk"

        if c["override_label"] != "" and c["override_label"] is not None:
            final_label = c["override_label"]
            overridden = True
        else:
            final_label = auto_label
            overridden = False

        scores.append({"id": c["id"], "name": c["name"], "city": c["city"], "total": total,
                       "bad": bad, "percent": percent, "auto_label": auto_label,
                       "label": final_label, "overridden": overridden})
    db.close()
    return scores


@module3.route("/customer-scores")
def customer_scores():
    scores = get_customer_scores()
    return render_template("module3/customer_scores.html", scores=scores)


@module3.route("/customer-scores/override", methods=["POST"])
def override_score():
    if not is_admin():
        flash("Only admins can change a customer score.")
        return redirect("/customer-scores")

    customer_id = request.form["customer_id"]
    label = request.form["label"] 

    db = get_db()
    db.execute("UPDATE customers SET override_label = ? WHERE id = ?", (label, customer_id))
    db.commit()
    db.close()

    if label == "":
        log_activity("Removed score override for customer id " + customer_id)
    else:
        log_activity("Set score of customer id " + customer_id + " to " + label)
    flash("Score updated.")
    return redirect("/customer-scores")

def make_report(month):
    
    start = month + "-01"
    end = month + "-31"

    db = get_db()
    orders = db.execute("SELECT * FROM orders WHERE order_date >= ? AND order_date <= ?",
                        (start, end)).fetchall()

    sold_orders = 0
    total_discount = 0
    returned = 0
    cancelled = 0
    reasons = {}
    for o in orders:
        if o["status"] == "Placed" or o["status"] == "Delivered":
            sold_orders = sold_orders + 1
            total_discount = total_discount + o["discount"]
        if o["status"] == "Returned":
            returned = returned + 1
        if o["status"] == "Cancelled":
            cancelled = cancelled + 1
        if o["status"] == "Returned" or o["status"] == "Cancelled":
            reason = o["reason"]
            if reason in reasons:
                reasons[reason] = reasons[reason] + 1
            else:
                reasons[reason] = 1

    low_products = db.execute("SELECT * FROM products WHERE stock <= reorder_point ORDER BY name").fetchall()
    db.close()

    money = calculate_profit(start, end) 

    rows = []
    rows.append(["Sales", "Orders sold", sold_orders])
    rows.append(["Sales", "Sales after discounts (Rs)", round(money["sales"], 2)])
    rows.append(["Sales", "Total discount given (Rs)", round(total_discount, 2)])
    rows.append(["Profit", "Cost of products sold (Rs)", round(money["cost"], 2)])
    rows.append(["Profit", "Expenses (Rs)", round(money["expenses"], 2)])
    rows.append(["Profit", "Profit (Rs)", round(money["profit"], 2)])
    rows.append(["Returns and cancellations", "Returned orders", returned])
    rows.append(["Returns and cancellations", "Cancelled orders", cancelled])
    for reason in reasons:
        rows.append(["Reasons", reason, reasons[reason]])

    cities = get_city_sales(start, end)
    count = 0
    for c in cities:
        if count < 3:   
            rows.append(["Top cities", c["city"], "Rs " + str(round(c["revenue"], 2))
                         + " from " + str(c["orders"]) + " orders"])
            count = count + 1

    for p in low_products:
        rows.append(["Stock risks", p["name"], str(p["stock"]) + " left (reorder point " + str(p["reorder_point"]) + ")"])

    return rows


def get_month():
    month = request.args.get("month", "")
    try:
        datetime.datetime.strptime(month, "%Y-%m")
    except ValueError:
        month = datetime.date.today().strftime("%Y-%m")
    return month


@module3.route("/monthly-report")
def monthly_report():
    if not is_admin():
        flash("Only admins can see the monthly report.")
        return redirect("/")
    month = get_month()
    rows = make_report(month)
    return render_template("module3/monthly_report.html", month=month, rows=rows)


@module3.route("/monthly-report/csv")
def monthly_report_csv():
    if not is_admin():
        flash("Only admins can download the monthly report.")
        return redirect("/")
    month = get_month()
    rows = make_report(month)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Section", "Item", "Value"])
    for row in rows:
        writer.writerow(row)

    log_activity("Downloaded monthly report " + month)
    return Response(output.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=bizpulse_report_" + month + ".csv"})

@module3.route("/alerts")
def alerts():
    db = get_db()
    all_alerts = db.execute("SELECT * FROM alerts ORDER BY id DESC LIMIT 50").fetchall()
    db.close()
    limit = get_setting("discount_limit", "20")
    return render_template("module3/alerts.html", alerts=all_alerts, limit=limit)


@module3.route("/alerts/limit", methods=["POST"])
def change_limit():
    if not is_admin():
        flash("Only admins can change the discount limit.")
        return redirect("/alerts")
    try:
        limit = float(request.form["limit"])
    except ValueError:
        flash("Please enter a number.")
        return redirect("/alerts")
    if limit < 0 or limit > 100:
        flash("The limit must be between 0 and 100.")
        return redirect("/alerts")

    set_setting("discount_limit", limit)
    log_activity("Changed discount limit to " + str(limit) + "%")
    flash("Discount limit saved.")
    return redirect("/alerts")

@module3.route("/activity")
def activity():
    if not is_admin():
        flash("Only admins can see the activity log.")
        return redirect("/")
    db = get_db()
    logs = db.execute("SELECT * FROM activity_log ORDER BY id DESC LIMIT 100").fetchall()
    db.close()
    return render_template("module3/activity.html", logs=logs)

@module3.route("/users", methods=["GET", "POST"])
def users():
    if not is_admin():
        flash("Only admins can manage users.")
        return redirect("/")

    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        role = request.form["role"]

        if username == "" or len(password) < 4 or (role != "admin" and role != "staff"):
            flash("Enter a username, a password of at least 4 characters and a role.")
            return redirect("/users")

        db = get_db()
        try:
            db.execute("INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                       (username, hash_password(password), role))
            db.commit()
        except sqlite3.IntegrityError:
            db.close()
            flash("That username already exists.")
            return redirect("/users")
        db.close()

        log_activity("Created user " + username + " (" + role + ")")
        flash("User created.")
        return redirect("/users")

    db = get_db()
    all_users = db.execute("SELECT id, username, role FROM users ORDER BY id").fetchall()
    db.close()
    return render_template("module3/users.html", users=all_users)
