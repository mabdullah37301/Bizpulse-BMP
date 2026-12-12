import sqlite3
import hashlib
import datetime

DATABASE_FILE = "bizpulse.db"


def get_db():
    # open the database file
    db = sqlite3.connect(DATABASE_FILE)
    db.row_factory = sqlite3.Row   # so we can write row["name"] instead of row[0]
    return db


def hash_password(password):
    # we never save the real password, only its hash
    return hashlib.sha256(password.encode()).hexdigest()


def days_ago(n):
    # gives a date like 2026-12-01 which is n days before today
    day = datetime.date.today() - datetime.timedelta(days=n)
    return day.isoformat()


def create_tables():
    db = get_db()

    db.execute("""CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL)""")

    db.execute("""CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    cost_price REAL NOT NULL,
                    sell_price REAL NOT NULL,
                    stock INTEGER NOT NULL DEFAULT 0,
                    reorder_point INTEGER NOT NULL DEFAULT 5)""")

    db.execute("""CREATE TABLE IF NOT EXISTS customers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    phone TEXT,
                    city TEXT,
                    address TEXT,
                    override_label TEXT DEFAULT '')""")

    db.execute("""CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_number TEXT,
                    customer_id INTEGER,
                    order_date TEXT,
                    status TEXT,
                    discount REAL DEFAULT 0,
                    total REAL,
                    reason TEXT DEFAULT '',
                    created_by TEXT)""")

    db.execute("""CREATE TABLE IF NOT EXISTS order_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id INTEGER,
                    product_id INTEGER,
                    quantity INTEGER,
                    price REAL,
                    cost REAL)""")

    db.execute("""CREATE TABLE IF NOT EXISTS purchases (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER,
                    supplier TEXT,
                    quantity INTEGER,
                    unit_cost REAL,
                    purchase_date TEXT)""")

    db.execute("""CREATE TABLE IF NOT EXISTS expenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    expense_date TEXT,
                    category TEXT,
                    amount REAL,
                    note TEXT)""")

    db.execute("""CREATE TABLE IF NOT EXISTS investments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    invest_date TEXT,
                    amount REAL,
                    note TEXT)""")

    db.execute("""CREATE TABLE IF NOT EXISTS activity_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT,
                    action TEXT,
                    log_time TEXT)""")

    db.execute("""CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    message TEXT,
                    alert_time TEXT)""")

    db.execute("""CREATE TABLE IF NOT EXISTS settings (
                    name TEXT PRIMARY KEY,
                    value TEXT)""")

    db.commit()
    db.close()


def add_sample_data():
    db = get_db()

    # if there are already users, the sample data was added before
    count = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if count > 0:
        db.close()
        return

    # ---- users ----
    db.execute("INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
               ("admin", hash_password("admin123"), "admin"))
    db.execute("INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
               ("staff", hash_password("staff123"), "staff"))

    # ---- products: name, cost price, sell price, stock, reorder point ----
    products = [
        ("Face Wash", 250, 450, 40, 15),
        ("Night Cream", 600, 1100, 8, 10),
        ("Vitamin C Serum", 700, 1300, 25, 10),
        ("Sunscreen SPF50", 500, 900, 30, 12),
        ("Lip Balm", 80, 180, 60, 20),
        ("Hair Oil", 300, 550, 18, 10),
    ]
    for p in products:
        db.execute("""INSERT INTO products (name, cost_price, sell_price, stock, reorder_point)
                      VALUES (?, ?, ?, ?, ?)""", p)

    # ---- customers: name, phone, city, address ----
    customers = [
        ("Ayesha Khan", "0300-1111111", "Islamabad", "F-10, Islamabad"),
        ("Bilal Ahmed", "0301-2222222", "Rawalpindi", "Satellite Town"),
        ("Sana Malik", "0302-3333333", "Lahore", "Model Town"),
        ("Hamza Ali", "0303-4444444", "Karachi", "Gulshan"),
        ("Zainab Raza", "0304-5555555", "Lahore", "Johar Town"),
        ("Usman Tariq", "0305-6666666", "Peshawar", "University Town"),
        ("Fatima Noor", "0306-7777777", "Islamabad", "G-11"),
        ("Ali Hassan", "0307-8888888", "Jhelum", "Civil Lines"),
    ]
    for c in customers:
        db.execute("INSERT INTO customers (name, phone, city, address) VALUES (?, ?, ?, ?)", c)

    # ---- orders: customer id, days ago, status, discount, reason, items (product id, quantity) ----
    orders = [
        (1, 38, "Delivered", 0, "", [(1, 2), (3, 1)]),
        (2, 35, "Delivered", 100, "", [(4, 2)]),
        (3, 33, "Delivered", 0, "", [(2, 1), (5, 3)]),
        (4, 31, "Delivered", 0, "", [(6, 2)]),
        (6, 30, "Cancelled", 0, "Customer not reachable", [(3, 1)]),
        (1, 28, "Delivered", 150, "", [(2, 1), (4, 1)]),
        (5, 25, "Delivered", 0, "", [(1, 3)]),
        (6, 24, "Returned", 0, "Damaged item", [(2, 1)]),
        (4, 22, "Returned", 0, "Wrong product sent", [(5, 5)]),
        (7, 20, "Delivered", 0, "", [(3, 2)]),
        (3, 18, "Delivered", 200, "", [(1, 2), (6, 1)]),
        (1, 15, "Delivered", 0, "", [(5, 4), (4, 1)]),
        (8, 14, "Delivered", 0, "", [(6, 3)]),
        (6, 12, "Cancelled", 0, "Customer changed mind", [(1, 2)]),
        (2, 10, "Delivered", 0, "", [(3, 1)]),
        (5, 8, "Delivered", 0, "", [(5, 2), (6, 1)]),
        (4, 7, "Delivered", 0, "", [(1, 1), (4, 1)]),
        (7, 5, "Delivered", 100, "", [(2, 1)]),
        (3, 3, "Placed", 0, "", [(4, 2), (5, 2)]),
        (6, 2, "Delivered", 0, "", [(5, 2)]),
        (1, 1, "Placed", 0, "", [(3, 1)]),
        (8, 1, "Placed", 0, "", [(1, 2), (5, 1)]),
    ]
    for o in orders:
        customer_id = o[0]
        days = o[1]
        status = o[2]
        discount = o[3]
        reason = o[4]
        items = o[5]

        # first work out the total of the order
        subtotal = 0
        for item in items:
            product = db.execute("SELECT * FROM products WHERE id = ?", (item[0],)).fetchone()
            subtotal = subtotal + product["sell_price"] * item[1]
        total = subtotal - discount

        cursor = db.execute("""INSERT INTO orders (order_number, customer_id, order_date, status,
                               discount, total, reason, created_by)
                               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                            ("", customer_id, days_ago(days), status, discount, total, reason, "admin"))
        order_id = cursor.lastrowid
        order_number = "BP-" + str(order_id).zfill(4)
        db.execute("UPDATE orders SET order_number = ? WHERE id = ?", (order_number, order_id))

        # now save the items of the order
        for item in items:
            product = db.execute("SELECT * FROM products WHERE id = ?", (item[0],)).fetchone()
            db.execute("""INSERT INTO order_items (order_id, product_id, quantity, price, cost)
                          VALUES (?, ?, ?, ?, ?)""",
                       (order_id, item[0], item[1], product["sell_price"], product["cost_price"]))

    # ---- purchases: product id, supplier, quantity, unit cost, days ago ----
    purchases = [
        (1, "Lahore Traders", 50, 250, 40),
        (2, "Beauty Supplies Co", 20, 600, 40),
        (3, "Beauty Supplies Co", 30, 700, 39),
        (4, "Lahore Traders", 40, 500, 39),
        (5, "Pindi Wholesale", 80, 80, 38),
    ]
    for p in purchases:
        db.execute("""INSERT INTO purchases (product_id, supplier, quantity, unit_cost, purchase_date)
                      VALUES (?, ?, ?, ?, ?)""", (p[0], p[1], p[2], p[3], days_ago(p[4])))

    # ---- expenses: days ago, category, amount, note ----
    expenses = [
        (30, "Rent", 2500, "Shop rent"),
        (25, "Packaging", 2000, "Boxes and tape"),
        (20, "Delivery", 3000, "Courier charges"),
        (5, "Delivery", 1500, "Courier charges"),
        (3, "Packaging", 800, "Bubble wrap"),
    ]
    for e in expenses:
        db.execute("INSERT INTO expenses (expense_date, category, amount, note) VALUES (?, ?, ?, ?)",
                   (days_ago(e[0]), e[1], e[2], e[3]))

    # ---- invested money ----
    db.execute("INSERT INTO investments (invest_date, amount, note) VALUES (?, ?, ?)",
               (days_ago(40), 100000, "Starting money"))

    # ---- settings and one sample alert ----
    db.execute("INSERT INTO settings (name, value) VALUES (?, ?)", ("discount_limit", "20"))
    db.execute("INSERT INTO alerts (message, alert_time) VALUES (?, ?)",
               ("Low stock: Night Cream has only 8 left (reorder point is 10)",
                datetime.datetime.now().strftime("%Y-%m-%d %H:%M")))

    db.commit()
    db.close()
