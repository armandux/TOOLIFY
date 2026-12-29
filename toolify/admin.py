from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from . import db

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.before_request
def admins_only():
    if not g.user or not g.user["is_admin"]:
        abort(404)  # do not reveal the admin area


@bp.get("/")
def index():
    page = max(request.args.get("page", 1, type=int), 1)
    page = min(page, 10**6)
    return render_template(
        "admin.html", page=page,
        total=db.query("SELECT COUNT(*) n FROM users")[0]["n"],
        stats=db.query("SELECT tool, COUNT(*) n FROM events GROUP BY tool ORDER BY n DESC"),
        activity=db.query("SELECT e.tool, e.created, u.username FROM events e "
                          "LEFT JOIN users u ON u.id=e.user_id ORDER BY e.id DESC LIMIT 20"),
        users=db.query("SELECT * FROM users ORDER BY id LIMIT 25 OFFSET ?", ((page - 1) * 25,)))


@bp.post("/users/<int:user_id>/<any(toggle, delete):action>")
def manage(user_id, action):
    if user_id >= 2**63:  # beyond SQLite integers
        abort(404)
    if user_id == g.user["id"]:
        flash("You cannot disable or delete your own account.")
    elif action == "delete":
        found = db.run("DELETE FROM users WHERE id=?", (user_id,)).rowcount
        flash("User deleted." if found else "That user no longer exists.")
    else:
        found = db.run("UPDATE users SET active=1-active, session_version=session_version+1 WHERE id=?", (user_id,)).rowcount
        flash("User updated." if found else "That user no longer exists.")
    return redirect(url_for("admin.index"))
