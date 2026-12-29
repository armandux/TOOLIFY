import re, sqlite3, time
from functools import wraps
from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from . import db
from .security import throttle, too_many

bp = Blueprint("auth", __name__)
DUMMY_HASH = generate_password_hash("timing-equalizer")
MAX_AGE = 7 * 86400


def validate(username, password):
    if not re.fullmatch(r"[A-Za-z0-9_]{3,30}", username):
        return "Username needs 3-30 letters, numbers or underscores."
    if not 10 <= len(password) <= 128:
        return "Password needs 10-128 characters."


def load_user():
    rows = db.query("SELECT * FROM users WHERE id=? AND active=1", (session.get("uid"),))
    g.user = rows[0] if rows and rows[0]["session_version"] == session.get("v") \
        and time.time() - session.get("at", 0) < MAX_AGE else None


def sign_in(user_id, version=0):
    session.clear()
    session.update(uid=user_id, v=version, at=time.time())


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not g.user:
            flash("Log in to continue.")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        throttle("register", 10, 3600)
        error = validate(name, password)
        if not error:
            try:
                sign_in(db.add_user(name, password))
                return redirect(url_for("auth.dashboard"))
            except sqlite3.IntegrityError:
                error = "That username is taken. Choose another."
        flash(error)
    return render_template("auth.html", title="Create account", new=True)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        name = request.form.get("username", "").strip()
        password = request.form.get("password", "")[:128]
        if too_many("login", 5, add=False):  # before hashing, to save CPU
            flash("Too many attempts. Wait five minutes and try again.")
            return render_template("auth.html", title="Log in", new=False), 429
        rows = db.query("SELECT * FROM users WHERE username=?", (name,))
        valid = check_password_hash(rows[0]["password_hash"] if rows else DUMMY_HASH, password)
        if rows and rows[0]["active"] and valid:
            sign_in(rows[0]["id"], rows[0]["session_version"])
            return redirect(url_for("auth.dashboard"))
        else:
            too_many("login", 5)
            flash("Wrong username or password.")
    return render_template("auth.html", title="Log in", new=False)


def confirm_password():
    throttle("password", 5, key=g.user["id"])
    return check_password_hash(g.user["password_hash"], request.form.get("current", "")[:128])


@bp.post("/account/password")
@login_required
def change_password():
    new = request.form.get("password", "")
    error = validate(g.user["username"], new)
    if not confirm_password():
        flash("Current password is wrong.")
    elif error:
        flash(error)
    elif new != request.form.get("repeat"):
        flash("The new passwords do not match.")
    else:
        version = g.user["session_version"] + 1  # signs out other sessions
        db.run("UPDATE users SET password_hash=?, session_version=? WHERE id=?",
               (generate_password_hash(new), version, g.user["id"]))
        sign_in(g.user["id"], version)
        flash("Password changed.")
    return redirect(url_for("auth.dashboard"))


@bp.post("/account/delete")
@login_required
def delete_account():
    if not confirm_password():
        flash("Current password is wrong. Your account was not deleted.")
    elif g.user["is_admin"] and db.query("SELECT COUNT(*) n FROM users WHERE is_admin=1 AND active=1")[0]["n"] < 2:
        flash("You are the only admin. Create another before deleting this account.")
    else:
        db.run("DELETE FROM users WHERE id=?", (g.user["id"],))
        session.clear()
        flash("Your account and its history were deleted.")
        return redirect(url_for("tools.index"))
    return redirect(url_for("auth.dashboard"))


@bp.post("/logout")
@login_required
def logout():
    # Bumping the version also invalidates copies of the old cookie.
    db.run("UPDATE users SET session_version=session_version+1 WHERE id=?", (g.user["id"],))
    session.clear()
    return redirect(url_for("tools.index"))


@bp.get("/dashboard")
@login_required
def dashboard():
    counts = db.query("SELECT tool, COUNT(*) n FROM events WHERE user_id=? GROUP BY tool ORDER BY n DESC", (g.user["id"],))
    history = db.query("SELECT tool, created FROM events WHERE user_id=? ORDER BY id DESC LIMIT 20", (g.user["id"],))
    return render_template("dashboard.html", recent=db.recent_slugs(g.user["id"]), counts=counts,
                           history=history, favorites=db.favorite_slugs(g.user["id"]))
