"""Database connection, schema and data access. All SQL is parameterized."""
import sqlite3
import click
from flask import current_app, g
from flask.cli import with_appcontext
from werkzeug.security import generate_password_hash

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT NOT NULL UNIQUE COLLATE NOCASE,
  password_hash TEXT NOT NULL,
  is_admin INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1,
  session_version INTEGER NOT NULL DEFAULT 0,
  created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY,
  user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
  tool TEXT NOT NULL,
  created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS favorites(
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  tool TEXT NOT NULL,
  PRIMARY KEY(user_id, tool));
"""

# Append only. Migrations must never delete users or favorites.
MIGRATIONS = [SCHEMA, """
CREATE INDEX IF NOT EXISTS events_user_tool ON events(user_id, tool);
CREATE INDEX IF NOT EXISTS events_tool ON events(tool);
CREATE INDEX IF NOT EXISTS events_created ON events(created);
""", """
CREATE INDEX IF NOT EXISTS events_user ON events(user_id);
"""]


def migrate(path):
    con = sqlite3.connect(path, timeout=30)
    try:
        version = con.execute("PRAGMA user_version").fetchone()[0]
        if version > len(MIGRATIONS):
            raise RuntimeError("Database is newer than this code. Upgrade TOOLIFY.")
        if version < len(MIGRATIONS) and con.execute("SELECT 1 FROM sqlite_master WHERE name='users'").fetchone():
            backup = sqlite3.connect(f"{path}.bak-v{version}")
            con.backup(backup)
            backup.close()
        for number in range(version, len(MIGRATIONS)):
            con.executescript(f"BEGIN IMMEDIATE;{MIGRATIONS[number]}PRAGMA user_version={number + 1};COMMIT;")
    finally:
        con.close()


def purge_events():
    days = current_app.config["EVENT_RETENTION_DAYS"]
    if not days:
        return 0
    return run("DELETE FROM events WHERE created < datetime('now', ?)", (f"-{days} days",)).rowcount


def get():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db


def query(sql, args=()):
    return get().execute(sql, args).fetchall()


def run(sql, args=()):
    with get() as con:
        return con.execute(sql, args)


def add_user(username, password, is_admin=False):
    return run("INSERT INTO users(username,password_hash,is_admin) VALUES(?,?,?)",
               (username, generate_password_hash(password), int(is_admin))).lastrowid


def favorite_slugs(user_id):
    return [r["tool"] for r in query("SELECT tool FROM favorites WHERE user_id=? ORDER BY rowid", (user_id,))]


def recent_slugs(user_id):
    from .tools import TOOLS
    return [r["tool"] for r in query(
        "SELECT tool FROM events WHERE user_id=? GROUP BY tool ORDER BY MAX(id) DESC", (user_id,))
        if r["tool"] in TOOLS][:4]


@click.command("init-db")
@with_appcontext
def init_db_command():
    migrate(current_app.config["DATABASE"])
    click.echo("Database ready.")


@click.command("purge-events")
@with_appcontext
def purge_events_command():
    click.echo(f"Deleted {purge_events()} events.")


@click.command("create-admin")
@with_appcontext
@click.argument("username")
@click.password_option()
def create_admin_command(username, password):
    from .auth import validate
    error = validate(username, password)
    if error:
        raise click.ClickException(error)
    try:
        add_user(username, password, True)
    except sqlite3.IntegrityError:
        raise click.ClickException("That username already exists.")
    click.echo("Admin created.")


def init_app(app):
    with app.app_context():
        migrate(app.config["DATABASE"])
        purge_events()
        if "db" in g:
            g.pop("db").close()
    app.teardown_appcontext(lambda _: g.pop("db").close() if "db" in g else None)
    app.cli.add_command(purge_events_command)
    app.cli.add_command(init_db_command)
    app.cli.add_command(create_admin_command)
