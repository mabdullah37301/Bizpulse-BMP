
from flask import Flask, render_template, session, redirect, request
from database import create_tables, add_sample_data, get_db
from module1_orders import module1
from module2_stock import module2
from module3_reports import module3

app = Flask(__name__)
app.secret_key = "bizpulse-secret-key"   # needed for login sessions and flash messages

# connect the 3 modules to the main app
app.register_blueprint(module1)
app.register_blueprint(module2)
app.register_blueprint(module3)


@app.before_request
def check_login():
    # this runs before every page. If the user is not logged in, send them to the login page.
    if request.endpoint == "module3.login" or request.endpoint == "static":
        return
    if "username" not in session:
        return redirect("/login")


@app.route("/")
def home():
    db = get_db()
    alerts = db.execute("SELECT * FROM alerts ORDER BY id DESC LIMIT 5").fetchall()
    db.close()
    return render_template("home.html", alerts=alerts)


if __name__ == "__main__":
    create_tables()
    add_sample_data()
    app.run(debug=True)
