import json
import os
import sqlite3
from datetime import datetime, date
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, g, flash
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__, static_folder="static", template_folder="templates")
app.secret_key = os.environ.get("SECRET_KEY", "taskmanager-secret-key")

DATABASE = os.path.join(app.root_path, "taskmanager.db")


def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db


def init_db():
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            created_at TEXT NOT NULL,
            points INTEGER NOT NULL DEFAULT 0,
            streak_count INTEGER NOT NULL DEFAULT 0,
            last_completed_date TEXT,
            total_completed INTEGER NOT NULL DEFAULT 0,
            badges TEXT DEFAULT '[]'
        );
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            due_date TEXT,
            completed INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        """
    )
    db.commit()
    _migrate_user_columns(db)


def _migrate_user_columns(db):
    columns = [
        ("users", "points", "INTEGER NOT NULL DEFAULT 0"),
        ("users", "streak_count", "INTEGER NOT NULL DEFAULT 0"),
        ("users", "last_completed_date", "TEXT"),
        ("users", "total_completed", "INTEGER NOT NULL DEFAULT 0"),
        ("users", "badges", "TEXT DEFAULT '[]'"),
    ]
    for table, column, definition in columns:
        try:
            db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
            db.commit()
        except sqlite3.OperationalError:
            pass


@app.before_request
def load_user():
    g.db = get_db()
    init_db()
    g.user = None
    if "user_id" in session:
        user = g.db.execute(
            "SELECT id, name, email, points, streak_count, total_completed, badges FROM users WHERE id = ?",
            (session["user_id"],),
        ).fetchone()
        g.user = user


@app.teardown_appcontext
def close_db(exception=None):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()


def login_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        if g.user is None:
            return redirect(url_for("login"))
        return view(**kwargs)

    return wrapped_view


def calculate_level(points):
    return 1 + (points // 50)


def compute_badges(total_completed, streak_count):
    badges = []
    if total_completed >= 5:
        badges.append("Rising Achiever")
    if total_completed >= 15:
        badges.append("Productivity Pro")
    if streak_count >= 3:
        badges.append("Consistency Champ")
    if streak_count >= 7:
        badges.append("Weekly Warrior")
    return badges


def register_completion(user_id):
    user = g.db.execute(
        "SELECT points, streak_count, last_completed_date, total_completed FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    if user is None:
        return

    now_date = date.today()
    last_date = None
    if user["last_completed_date"]:
        try:
            last_date = date.fromisoformat(user["last_completed_date"])
        except ValueError:
            last_date = None

    if last_date == now_date:
        streak = user["streak_count"]
    elif last_date == now_date.replace(day=now_date.day - 1) if last_date else False:
        streak = user["streak_count"] + 1
    elif last_date and (now_date - last_date).days == 1:
        streak = user["streak_count"] + 1
    else:
        streak = 1

    new_points = user["points"] + 10
    total_completed = user["total_completed"] + 1
    badges = json.dumps(compute_badges(total_completed, streak))

    g.db.execute(
        "UPDATE users SET points = ?, streak_count = ?, last_completed_date = ?, total_completed = ?, badges = ? WHERE id = ?",
        (new_points, streak, now_date.isoformat(), total_completed, badges, user_id),
    )
    g.db.commit()


@app.route("/")
def index():
    if g.user:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if g.user:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not email or not password:
            flash("Please complete all required fields.", "error")
        elif password != confirm_password:
            flash("Passwords do not match.", "error")
        else:
            existing = g.db.execute(
                "SELECT id FROM users WHERE email = ?", (email,)
            ).fetchone()
            if existing:
                flash("An account with that email already exists.", "error")
            else:
                hashed = generate_password_hash(password)
                g.db.execute(
                    "INSERT INTO users (name, email, password, created_at) VALUES (?, ?, ?, ?)",
                    (name, email, hashed, datetime.utcnow().isoformat()),
                )
                g.db.commit()
                flash("Account created successfully. Please log in.", "success")
                return redirect(url_for("login"))

    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = g.db.execute(
            "SELECT id, name, email, password FROM users WHERE email = ?", (email,)
        ).fetchone()

        if user is None or not check_password_hash(user["password"], password):
            flash("Invalid email or password.", "error")
        else:
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    rows = g.db.execute(
        "SELECT * FROM tasks WHERE user_id = ? ORDER BY completed, due_date IS NULL, due_date",
        (g.user["id"],),
    ).fetchall()
    tasks = [dict(row) for row in rows]

    now = datetime.now()
    due_today = 0
    overdue = 0
    open_tasks = 0

    for task in tasks:
        if task["completed"]:
            continue

        if task["due_date"]:
            try:
                due_dt = datetime.fromisoformat(task["due_date"])
            except ValueError:
                due_dt = datetime.fromisoformat(task["due_date"] + "T00:00:00")
            if due_dt.date() == now.date():
                due_today += 1
            if due_dt < now:
                overdue += 1
        open_tasks += 1

    level = calculate_level(g.user["points"])
    badges = json.loads(g.user["badges"] or "[]")
    completion_rate = 0
    if tasks:
        completion_rate = round(100 * sum(1 for task in tasks if task["completed"]) / len(tasks))

    suggestions = []
    if due_today:
        suggestions.append(f"You have {due_today} task{'s' if due_today != 1 else ''} due today.")
    if overdue:
        suggestions.append(f"{overdue} overdue task{'s' if overdue != 1 else ''} need your attention.")
    if open_tasks and due_today == 0:
        suggestions.append("Pick one open task and complete it today to keep your streak alive.")
    if g.user["streak_count"] >= 3:
        suggestions.append("You're on a streak! Keep going to level up faster.")
    if not suggestions:
        suggestions.append("No urgent tasks right now — great job! Review your task list and plan ahead.")

    return render_template(
        "dashboard.html",
        user=g.user,
        tasks=tasks,
        due_today=due_today,
        overdue=overdue,
        completion_rate=completion_rate,
        level=level,
        badges=badges,
        suggestions=suggestions,
    )


@app.route("/task", methods=["POST"])
@login_required
def add_task():
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    due_date = request.form.get("due_date", "")
    due_time = request.form.get("due_time", "")

    if due_date and due_time:
        due_date = f"{due_date}T{due_time}"

    if not title:
        flash("Task title cannot be empty.", "error")
    else:
        g.db.execute(
            "INSERT INTO tasks (user_id, title, description, due_date, created_at) VALUES (?, ?, ?, ?, ?)",
            (g.user["id"], title, description, due_date or None, datetime.utcnow().isoformat()),
        )
        g.db.commit()
        flash("Task added successfully.", "success")

    return redirect(url_for("dashboard"))


@app.route("/task/<int:task_id>/complete", methods=["POST"])
@login_required
def complete_task(task_id):
    task = g.db.execute(
        "SELECT completed FROM tasks WHERE id = ? AND user_id = ?",
        (task_id, g.user["id"]),
    ).fetchone()
    if task and not task["completed"]:
        g.db.execute(
            "UPDATE tasks SET completed = 1 WHERE id = ? AND user_id = ?",
            (task_id, g.user["id"]),
        )
        g.db.commit()
        register_completion(g.user["id"])
    return redirect(url_for("dashboard"))


@app.route("/task/<int:task_id>/delete", methods=["POST"])
@login_required
def delete_task(task_id):
    g.db.execute(
        "DELETE FROM tasks WHERE id = ? AND user_id = ?",
        (task_id, g.user["id"]),
    )
    g.db.commit()
    flash("Task deleted successfully.", "success")
    return redirect(url_for("dashboard"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True)
