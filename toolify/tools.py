import base64, io, time, warnings
from markupsafe import escape
from PIL import Image, ImageOps
from flask import (Blueprint, abort, current_app, flash, g, redirect, render_template,
                   request, send_file, session, url_for)
from . import db
from .auth import login_required
from .security import throttle

bp = Blueprint("tools", __name__)
# slug: (name, category, icon, description)
TOOLS = {
    "qr": ("QR Code Generator", "Generators", "▦", "Turn a link or text into a QR code."),
    "counter": ("Word Counter", "Text", "¶", "Count words, characters, sentences and paragraphs."),
    "formatter": ("Text Formatter", "Text", "Aa", "Change case, trim spaces, reverse."),
    "calculator": ("Calculator", "Utilities", "±", "Arithmetic with brackets."),
    "password": ("Password Generator", "Generators", "✱", "Random passwords made in your browser."),
    "stopwatch": ("Stopwatch", "Utilities", "◷", "Time things, with laps."),
    "resizer": ("Image Resizer", "Images", "⤢", "Resize PNG, JPEG or WebP."),
    "case": ("Case Converter", "Text", "Tt", "Title, sentence, camel, snake and kebab case."),
    "repeater": ("Text Repeater", "Text", "↻", "Repeat text up to 1,000 times."),
    "dedupe": ("Remove Duplicate Lines", "Text", "≡", "Keep the first copy of each line."),
    "url": ("URL Encoder / Decoder", "Developer", "%", "Encode or decode URL components."),
    "base64": ("Base64 Encoder / Decoder", "Developer", "64", "Convert UTF-8 text to and from Base64."),
    "json": ("JSON Formatter", "Developer", "{}", "Format, minify and validate JSON."),
    "color": ("Color Converter", "Utilities", "◍", "Convert HEX, RGB and HSL."),
    "dates": ("Date Difference", "Utilities", "▤", "Days, weeks and months between dates."),
    "units": ("Unit Converter", "Utilities", "⇄", "Length, weight, temperature, volume, data."),
    "markdown": ("Markdown Editor", "Text", "M↓", "Write Markdown with a live preview."),
    "slug": ("Slug Generator", "Developer", "/-", "Turn titles into clean URL slugs."),
    "diff": ("Text Diff Checker", "Text", "±≡", "Compare two texts line by line."),
    "entities": ("HTML Entity Encoder / Decoder", "Developer", "&;", "Escape or decode HTML entities."),
    "reading": ("Reading Time Calculator", "Text", "⏱", "Estimate how long a text takes to read."),
    "ratio": ("Aspect Ratio Calculator", "Utilities", "▭", "Find a ratio and scale dimensions."),
    "roman": ("Roman Numeral Converter", "Utilities", "XII", "Convert numbers from 1 to 3999."),
    "timestamp": ("Timestamp Converter", "Developer", "🕒", "Convert Unix time to dates and back."),
    "binary": ("Binary Converter", "Developer", "01", "Convert text to binary and back."),
    "htmlformat": ("HTML Formatter", "Developer", "</>", "Indent HTML markup."),
    "cssformat": ("CSS Formatter", "Developer", "#{}", "Indent CSS rules."),
}
HELP = {
    "timestamp": "Dates are in UTC. Numbers of 12 digits or more are read as milliseconds.",
    "binary": "Uses UTF-8, so one character can take several 8-bit bytes.",
    "htmlformat": "Re-indents markup without validating it. Line breaks can change spacing between inline elements.",
    "cssformat": "Re-indents rules without validating them.",
    "qr": "Enter up to 1,000 bytes, generate the code, then scan it to check it before printing.",
    "resizer": "Upload a PNG, JPEG or WebP up to 5 MB and choose a size up to 4000 pixels per side.",
    "markdown": "Supports headings, lists, quotes, code, bold, italic and web links. Raw HTML is shown as text.",
    "diff": "Lines are compared exactly, so spacing and capitalization count. Up to 2,000 lines per side.",
    "entities": "Decodes numeric entities and common named ones such as &amp;amp; and &amp;copy;.",
    "reading": "Divides the word count by your reading speed. It is an estimate.",
    "password": "Passwords are generated on your device and are not sent to the server.",
    "units": "Volume units are US measures. KB means 1,000 bytes and KiB means 1,024.",
}
Image.MAX_IMAGE_PIXELS = 20_000_000


def record(slug):
    db.run("INSERT INTO events(user_id,tool) VALUES(?,?)", (g.user["id"] if g.user else None, slug))
    today = time.strftime("%Y-%m-%d")
    if current_app.extensions.get("purged") != today:
        current_app.extensions["purged"] = today
        db.purge_events()
    session["recent"] = [slug] + [s for s in session.get("recent", []) if s != slug][:3]


@bp.get("/")
def index():
    recent = db.recent_slugs(g.user["id"]) if g.user else [s for s in session.get("recent", []) if s in TOOLS]
    # Popular = real usage counts; before any use, catalogue order.
    used = [r["tool"] for r in db.query("SELECT tool FROM events GROUP BY tool ORDER BY COUNT(*) DESC") if r["tool"] in TOOLS]
    popular = (used + [s for s in TOOLS if s not in used])[:4]
    categories = sorted({t[1] for t in TOOLS.values()})
    return render_template("index.html", recent=recent, popular=popular, categories=categories)


@bp.post("/favorites/<slug>")
@login_required
def favorite(slug):
    if slug not in TOOLS:
        abort(404)
    throttle("favorite", 60, key=g.user["id"])
    key = (g.user["id"], slug)
    if not db.run("DELETE FROM favorites WHERE user_id=? AND tool=?", key).rowcount:
        db.run("INSERT OR IGNORE INTO favorites(user_id,tool) VALUES(?,?)", key)
    return redirect(url_for("tools.tool", slug=slug))


@bp.post("/api/use/<slug>")
def use(slug):
    if slug not in TOOLS:
        abort(404)
    throttle("use", 120)
    record(slug)
    return "", 204


@bp.route("/tools/<slug>", methods=["GET", "POST"])
def tool(slug):
    if slug not in TOOLS:
        abort(404)
    qr = None
    if request.method == "POST":
        throttle("process", 30)
        try:
            if slug == "qr":
                qr = make_qr(request.form.get("text", ""))
                record(slug)
            elif slug == "resizer":
                return resize()
            else:
                abort(405)
        except ValueError as e:
            flash(str(e))
    favorite = bool(g.user) and slug in db.favorite_slugs(g.user["id"])
    return render_template("tool.html", slug=slug, qr=qr, title=TOOLS[slug][0], favorite=favorite,
                           description=TOOLS[slug][3], help=HELP.get(slug),
                           related=sorted((s for s in TOOLS if s != slug),
                                          key=lambda s: TOOLS[s][1] != TOOLS[slug][1])[:3])


def make_qr(text):
    if not text.strip() or len(text.encode()) > 1000:
        raise ValueError("Enter between 1 and 1000 bytes of text.")
    try:
        import qrcode
    except ImportError:
        raise ValueError("QR generation is unavailable: the server is missing the qrcode package.")
    out = io.BytesIO()
    qrcode.make(text).save(out, "PNG")
    return base64.b64encode(out.getvalue()).decode()


def resize():
    try:
        width, height = int(request.form["width"]), int(request.form["height"])
    except (KeyError, ValueError):
        raise ValueError("Width and height must be whole numbers.")
    if not (1 <= width <= 4000 and 1 <= height <= 4000):
        raise ValueError("Width and height must be from 1 to 4000 pixels.")
    file = request.files.get("image")
    if not file or not file.filename:
        raise ValueError("Choose an image file.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            img = Image.open(file.stream, formats=["PNG", "JPEG", "WEBP"])
            kind = "JPEG" if img.format == "MPO" else img.format  # multi-picture phone JPEGs
            img = ImageOps.exif_transpose(img)
            if img.mode == "P":
                img = img.convert("RGBA")
            if "keep" in request.form:
                scale = min(width / img.width, height / img.height)
                img = img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))))
            else:
                img = img.resize((width, height))
            if kind == "JPEG" and img.mode != "RGB":
                img = img.convert("RGB")
            out = io.BytesIO()
            img.save(out, kind)
    except (OSError, SyntaxError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ValueError("Use a valid PNG, JPEG or WebP under 20 megapixels.")
    record("resizer")
    out.seek(0)
    return send_file(out, mimetype=Image.MIME[kind], as_attachment=True,
                     download_name=f"resized.{kind.lower()}")


@bp.get("/robots.txt")
def robots():
    site = current_app.config["SITE_URL"]
    text = "User-agent: *\nDisallow: /api/\n" + (f"Sitemap: {site}/sitemap.xml\n" if site else "")
    return text, {"Content-Type": "text/plain; charset=utf-8"}


@bp.get("/sitemap.xml")
def sitemap():
    site = current_app.config["SITE_URL"]
    if not site:
        abort(404)
    paths = ["/", "/about", "/privacy", "/contact"] + [f"/tools/{s}" for s in TOOLS]
    urls = "".join(f"<url><loc>{escape(site + p)}</loc></url>" for p in paths)
    xml = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>'
    return xml, {"Content-Type": "application/xml"}


@bp.get("/<any(about, privacy, contact):name>")
def page(name):
    email = current_app.config["CONTACT_EMAIL"]
    title, body = {
        "about": ("About TOOLIFY", "TOOLIFY is a set of free everyday tools. No account is needed to use them."),
        "privacy": ("Privacy Policy",
                    "Accounts store your username, a password hash and the creation date. Each tool use is logged "
                    "with the tool name, time and your account ID if you are logged in; administrators can see this. "
                    "The operator may set a period after which usage records are deleted. Saved favorites are stored with your account. A session cookie keeps you logged in and remembers recent tools. Your theme is kept in your browser. "
                    "Text for QR codes and uploaded images are sent to the server, processed for the request and not "
                    "saved by the app. Other tools process your input in your browser. You can delete your account, favorites and "
                    "usage history from the dashboard."),
        "contact": ("Contact", f"Email {email} with questions or account deletion requests." if email
                    else "The site operator has not set a contact address yet."),
    }[name]
    return render_template("page.html", title=title, body=body)
