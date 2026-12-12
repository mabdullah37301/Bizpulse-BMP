
from flask import Blueprint, render_template, request, redirect, flash, session
from database import get_db
from helpers import log_activity, add_alert, get_setting
from module2_stock import get_stock, reduce_stock, add_stock   

module1 = Blueprint("module1", __name__)

@module1.route("/products")
def products():
    db = get_db()
    all_products = db.execute("SELECT * FROM products ORDER BY name").fetchall()
    db.close()
    return render_template("module1/products.html", products=all_products)


@module1.route("/products/add", methods=["GET", "POST"])
def add_product():
    if request.method == "POST":
        name = request.form["name"].strip()
        try:
            cost_price = float(request.form["cost_price"])
            sell_price = float(request.form["sell_price"])
            stock = int(request.form["stock"])
            reorder_point = int(request.form["reorder_point"])
        except ValueError:
            flash("Please enter numbers in the price and stock boxes.")
            return redirect("/products/add")

        if name == "" or cost_price < 0 or sell_price < 0 or stock < 0 or reorder_point < 0:
            flash("Please fill the form correctly.")
            return redirect("/products/add")

        db = get_db()
        db.execute("""INSERT INTO products (name, cost_price, sell_price, stock, reorder_point)
                      VALUES (?, ?, ?, ?, ?)""",
                   (name, cost_price, sell_price, stock, reorder_point))
        db.commit()
        db.close()
        log_activity("Added product " + name)
        flash("Product added.")
        return redirect("/products")

    return render_template("module1/product_form.html", product=None)


@module1.route("/products/edit/<int:product_id>", methods=["GET", "POST"])
def edit_product(product_id):
    db = get_db()
    product = db.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    db.close()
    if product is None:
        flash("Product not found.")
        return redirect("/products")

    if request.method == "POST":
        name = request.form["name"].strip()
        try:
            cost_price = float(request.form["cost_price"])
            sell_price = float(request.form["sell_price"])
            reorder_point = int(request.form["reorder_point"])
        except ValueError:
            flash("Please enter numbers in the price boxes.")
            return redirect("/products/edit/" + str(product_id))

        if name == "" or cost_price < 0 or sell_price < 0 or reorder_point < 0:
            flash("Please fill the form correctly.")
            return redirect("/products/edit/" + str(product_id))

        db = get_db()
        db.execute("""UPDATE products SET name = ?, cost_price = ?, sell_price = ?, reorder_point = ?
                      WHERE id = ?""", (name, cost_price, sell_price, reorder_point, product_id))
        db.commit()
        db.close()
        log_activity("Updated product " + name)
        flash("Product updated.")
        return redirect("/products")

    return render_template("module1/product_form.html", product=product)



@module1.route("/customers")
def customers():
    db = get_db()
    all_customers = db.execute("SELECT * FROM customers ORDER BY name").fetchall()

    customer_list = []
    for c in all_customers:
        orders = db.execute("SELECT status, discount FROM orders WHERE customer_id = ?",
                            (c["id"],)).fetchall()
        total_discount = 0
        for o in orders:
            if o["status"] == "Placed" or o["status"] == "Delivered":
                total_discount = total_discount + o["discount"]

        customer = {"id": c["id"], "name": c["name"], "phone": c["phone"], "city": c["city"],
                    "orders": len(orders), "total_discount": total_discount}
        customer_list.append(customer)
    db.close()
    return render_template("module1/customers.html", customers=customer_list)


@module1.route("/customers/add", methods=["GET", "POST"])
def add_customer():
    if request.method == "POST":
        name = request.form["name"].strip()
        phone = request.form["phone"].strip()
        city = request.form["city"].strip()
        address = request.form["address"].strip()

        if name == "" or city == "":
            flash("Name and city are required.")
            return redirect("/customers/add")

        db = get_db()
        db.execute("INSERT INTO customers (name, phone, city, address) VALUES (?, ?, ?, ?)",
                   (name, phone, city, address))
        db.commit()
        db.close()
        log_activity("Added customer " + name)
        flash("Customer added.")
        return redirect("/customers")

    return render_template("module1/customer_form.html", customer=None)


@module1.route("/customers/edit/<int:customer_id>", methods=["GET", "POST"])
def edit_customer(customer_id):
    db = get_db()
    customer = db.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()
    db.close()
    if customer is None:
        flash("Customer not found.")
        return redirect("/customers")

    if request.method == "POST":
        name = request.form["name"].strip()
        phone = request.form["phone"].strip()
        city = request.form["city"].strip()
        address = request.form["address"].strip()

        if name == "" or city == "":
            flash("Name and city are required.")
            return redirect("/customers/edit/" + str(customer_id))

        db = get_db()
        db.execute("UPDATE customers SET name = ?, phone = ?, city = ?, address = ? WHERE id = ?",
                   (name, phone, city, address, customer_id))
        db.commit()
        db.close()
        log_activity("Updated customer " + name)
        flash("Customer updated.")
        return redirect("/customers")

    return render_template("module1/customer_form.html", customer=customer)


@module1.route("/orders")
def orders():
    db = get_db()
    all_orders = db.execute("""SELECT orders.*, customers.name AS customer_name
                               FROM orders JOIN customers ON orders.customer_id = customers.id
                               ORDER BY orders.id DESC""").fetchall()
    db.close()
    return render_template("module1/orders.html", orders=all_orders)


@module1.route("/orders/new", methods=["GET", "POST"])
def new_order():
    db = get_db()
    all_customers = db.execute("SELECT * FROM customers ORDER BY name").fetchall()
    all_products = db.execute("SELECT * FROM products ORDER BY name").fetchall()
    db.close()

    if request.method == "POST":
        customer_id = request.form["customer_id"]

        try:
            discount = float(request.form["discount"] or 0)
        except ValueError:
            discount = -1

        chosen = []      # list of (product, quantity)
        subtotal = 0
        for p in all_products:
            qty_text = request.form.get("qty_" + str(p["id"]), "0")
            try:
                qty = int(qty_text)
            except ValueError:
                qty = 0

            if qty > 0:
                
                if qty > get_stock(p["id"]):
                    flash("Not enough stock for " + p["name"] + ". Available: " + str(get_stock(p["id"])))
                    return redirect("/orders/new")
                chosen.append((p, qty))
                subtotal = subtotal + p["sell_price"] * qty

        if len(chosen) == 0:
            flash("Please choose at least one product.")
            return redirect("/orders/new")
        if discount < 0 or discount > subtotal:
            flash("Discount must be between 0 and the order total.")
            return redirect("/orders/new")

        total = subtotal - discount

        db = get_db()
        cursor = db.execute("""INSERT INTO orders (order_number, customer_id, order_date, status,
                               discount, total, reason, created_by)
                               VALUES (?, ?, date('now'), 'Placed', ?, ?, '', ?)""",
                            ("", customer_id, discount, total, session["username"]))
        order_id = cursor.lastrowid
        order_number = "BP-" + str(order_id).zfill(4)
        db.execute("UPDATE orders SET order_number = ? WHERE id = ?", (order_number, order_id))

        for item in chosen:
            product = item[0]
            qty = item[1]
            db.execute("""INSERT INTO order_items (order_id, product_id, quantity, price, cost)
                          VALUES (?, ?, ?, ?, ?)""",
                       (order_id, product["id"], qty, product["sell_price"], product["cost_price"]))
        db.commit()
        db.close()

        for item in chosen:
            reduce_stock(item[0]["id"], item[1])

        limit = float(get_setting("discount_limit", "20"))
        discount_percent = discount * 100 / subtotal
        if discount_percent > limit:
            add_alert("Large discount: order " + order_number + " has " + str(round(discount_percent, 1))
                      + "% discount (limit is " + str(limit) + "%)")

        log_activity("Created order " + order_number)
        flash("Order saved.")
        return redirect("/orders/" + str(order_id) + "/slip")

    return render_template("module1/new_order.html", customers=all_customers, products=all_products)


@module1.route("/orders/<int:order_id>")
def order_detail(order_id):
    db = get_db()
    order = db.execute("""SELECT orders.*, customers.name AS customer_name, customers.city AS city
                          FROM orders JOIN customers ON orders.customer_id = customers.id
                          WHERE orders.id = ?""", (order_id,)).fetchone()
    if order is None:
        db.close()
        flash("Order not found.")
        return redirect("/orders")
    items = db.execute("""SELECT order_items.*, products.name AS product_name
                          FROM order_items JOIN products ON order_items.product_id = products.id
                          WHERE order_items.order_id = ?""", (order_id,)).fetchall()
    db.close()
    return render_template("module1/order_detail.html", order=order, items=items)


@module1.route("/orders/<int:order_id>/slip")
def order_slip(order_id):
    db = get_db()
    order = db.execute("""SELECT orders.*, customers.name AS customer_name,
                          customers.phone AS phone, customers.address AS address, customers.city AS city
                          FROM orders JOIN customers ON orders.customer_id = customers.id
                          WHERE orders.id = ?""", (order_id,)).fetchone()
    if order is None:
        db.close()
        flash("Order not found.")
        return redirect("/orders")
    items = db.execute("""SELECT order_items.*, products.name AS product_name
                          FROM order_items JOIN products ON order_items.product_id = products.id
                          WHERE order_items.order_id = ?""", (order_id,)).fetchall()
    db.close()
    return render_template("module1/order_slip.html", order=order, items=items)


@module1.route("/orders/<int:order_id>/status", methods=["POST"])
def change_status(order_id):
    new_status = request.form["new_status"]
    reason = request.form.get("reason", "").strip()
    resellable = request.form.get("resellable")   
    db = get_db()
    order = db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    items = db.execute("SELECT * FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
    if order is None:
        db.close()
        flash("Order not found.")
        return redirect("/orders")

    old_status = order["status"]
    put_back_stock = False   

    if old_status == "Placed" and new_status == "Delivered":
        db.execute("UPDATE orders SET status = 'Delivered' WHERE id = ?", (order_id,))

    elif old_status == "Placed" and new_status == "Cancelled":
        if reason == "":
            db.close()
            flash("Please write a reason for cancelling.")
            return redirect("/orders/" + str(order_id))
        db.execute("UPDATE orders SET status = 'Cancelled', reason = ? WHERE id = ?", (reason, order_id))
        put_back_stock = True      

    elif old_status == "Delivered" and new_status == "Returned":
        if reason == "":
            db.close()
            flash("Please write a reason for the return.")
            return redirect("/orders/" + str(order_id))
        db.execute("UPDATE orders SET status = 'Returned', reason = ? WHERE id = ?", (reason, order_id))
        if resellable:
            put_back_stock = True   

    else:
        db.close()
        flash("This status change is not allowed.")
        return redirect("/orders/" + str(order_id))

    db.commit()
    db.close()

    if put_back_stock:
        for item in items:
            add_stock(item["product_id"], item["quantity"])

    log_activity("Order " + order["order_number"] + " changed from " + old_status + " to " + new_status)
    flash("Order is now " + new_status + ".")
    return redirect("/orders/" + str(order_id))
