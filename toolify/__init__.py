import os, secrets
from dotenv import load_dotenv
from flask import Flask, abort, g, render_template, request, session
from werkzeug.middleware.proxy_fix import ProxyFix
from . import db, auth, admin, tools


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(32)
    return session["csrf"]


def create_app(config=None):
    load_dotenv()
    app = Flask(__name__, instance_relative_config=True)
    app.config.update(
        SECRET_KEY=os.getenv("SECRET_KEY"),
        DATABASE=os.path.join(app.instance_path, "toolify.db"),
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE") == "1",
        CONTACT_EMAIL=os.getenv("CONTACT_EMAIL"),
        SITE_URL=os.getenv("SITE_URL", "").rstrip("/"),
        EVENT_RETENTION_DAYS=os.getenv("EVENT_RETENTION_DAYS") or 0,
    )
    app.config.update(config or {})
    days = str(app.config["EVENT_RETENTION_DAYS"])
    if not days.isdigit() or int(days) > 36500:
        raise RuntimeError("EVENT_RETENTION_DAYS must be a whole number from 0 to 36500.")
    app.config["EVENT_RETENTION_DAYS"] = int(days)
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("Set SECRET_KEY in .env (see .env.example)")
    hops = os.getenv("TRUSTED_PROXY_HOPS", "0")
    if hops.isdigit() and int(hops):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=int(hops), x_proto=int(hops))
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 31536000
    static = [os.path.join(app.static_folder, f) for f in os.listdir(app.static_folder)]
    version = int(max(os.path.getmtime(f) for f in static))

    @app.url_defaults
    def bust_cache(endpoint, values):
        if endpoint == "static":
            values["v"] = version

    os.makedirs(app.instance_path, exist_ok=True)
    db.init_app(app)

    @app.before_request
    def protect():
        if request.endpoint == "static":
            return
        auth.load_user()
        if request.method == "POST":
            sent = request.form.get("csrf") or request.headers.get("X-CSRF-Token", "")
            if not secrets.compare_digest(sent.encode(), csrf_token().encode()):
                abort(400, "Your form expired. Reload the page and try again.")

    @app.after_request
    def headers(resp):
        resp.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'"
        if app.config["SESSION_COOKIE_SECURE"]:
            resp.headers["Strict-Transport-Security"] = "max-age=31536000"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "same-origin"
        if resp.status_code >= 400 or request.path.startswith(("/login", "/register", "/dashboard", "/admin")):
            resp.headers["X-Robots-Tag"] = "noindex"
        if g.get("user"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    app.context_processor(lambda: {"csrf_token": csrf_token, "TOOLS": tools.TOOLS})
    for bp in (tools.bp, auth.bp, admin.bp):
        app.register_blueprint(bp)

    def error(e):
        return render_template("page.html", title=f"{e.code} {e.name}", body=e.description), e.code

    @app.errorhandler(500)
    def server_error(e):  # static page: must not depend on the database or session
        return "<!doctype html><title>Error · TOOLIFY</title><h1>Something went wrong</h1><p>Try again. <a href='/'>Home</a></p>", 500

    for code in (400, 403, 404, 405, 413, 429):
        app.register_error_handler(code, error)
    return app
