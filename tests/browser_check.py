import tempfile, threading, sys
from PIL import Image
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright
from toolify import create_app
app = create_app({"SECRET_KEY": "x", "DATABASE": tempfile.mkdtemp() + "/d.db"})
srv = make_server("127.0.0.1", 5055, app, threaded=True); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5055"; errors = []
# Accessible names, and text contrast of at least 4.5:1 against the nearest solid background.
AUDIT = """() => {
  const bad = [], lum = c => c.match(/[\\d.]+/g).slice(0,3).map(v => (v /= 255) <= .03928 ? v/12.92 : ((v+.055)/1.055)**2.4).reduce((s,v,i) => s + v*[.2126,.7152,.0722][i], 0);
  document.querySelectorAll('input:not([type=hidden]),select,textarea,button,a').forEach(e => {
    if (!(e.labels?.length || e.getAttribute('aria-label') || e.textContent.trim())) bad.push('unnamed ' + e.outerHTML.slice(0,60));
  });
  document.querySelectorAll('body *').forEach(e => {
    if (!e.checkVisibility() || e.closest('option,.skip,[aria-hidden]') || ![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) return;
    let p = e; while (p && /, 0\\)$|transparent/.test(getComputedStyle(p).backgroundColor)) p = p.parentElement;
    const a = lum(getComputedStyle(e).color), b = lum(getComputedStyle(p || document.body).backgroundColor);
    if ((Math.max(a,b)+.05)/(Math.min(a,b)+.05) < 4.5) bad.push('contrast ' + e.tagName + ' ' + e.textContent.trim().slice(0,30));
  });
  return bad.slice(0,3);
}"""
def check(name, cond):
    if not cond: errors.append(name)
with sync_playwright() as p:
    br = p.chromium.launch()
    pg = br.new_page(viewport={"width": 320, "height": 700}, reduced_motion="reduce")
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: m.type == "error" and errors.append(m.text))
    def go(u): pg.goto(B + u)
    def fits(n): check("overflow " + n, pg.evaluate("document.documentElement.scrollWidth <= innerWidth"))
    go("/register"); pg.fill("[name=username]", "tester"); pg.fill("[name=password]", "long-password-1"); pg.click("button.primary")
    from toolify.tools import TOOLS
    for u in ["/", "/dashboard", "/about", "/privacy"] + ["/tools/" + s for s in TOOLS]:
        go(u); fits(u)
    go("/"); pg.fill("#search", "json"); check("search", pg.locator("#all .card:visible").count() == 1)
    pg.fill("#search", ""); pg.click("[data-cat=Developer]:not(.card)"); check("filter", pg.locator("#all .card:visible").count() == 9)
    pg.click("#menu"); check("menu", pg.locator("#side").is_visible())
    pg.click("#theme"); check("theme", pg.get_attribute("html", "data-theme") == "light")
    go("/tools/case"); pg.fill("#text", "hello world"); pg.click("[data-t=camel]"); check("case", pg.input_value("#text") == "helloWorld")
    for slug, a, src, want in [("dedupe","dedupe","a\na","a"),("url","urlEncode","a b","a%20b"),("base64","b64Encode","hi","aGk="),("json","jsonMinify","[ 1 ]","[1]")]:
        go("/tools/" + slug); pg.fill("#text", src); pg.click(f"[data-t={a}]"); check(slug, pg.input_value("#text") == want)
    go("/tools/repeater"); pg.fill("#text", "x"); pg.click("#repeat"); check("repeat", pg.input_value("#result") == "x\nx\nx")
    go("/tools/color"); check("color", "rgb(51, 102, 153)" in pg.inner_text("#out"))
    go("/tools/dates"); pg.fill("#from", "2026-01-01"); pg.fill("#to", "2026-01-11"); check("dates", "10 days" in pg.inner_text("#out"))
    go("/tools/units"); check("units", "0.001 km" in pg.inner_text("#out"))
    go("/tools/counter"); pg.fill("#text", "one two"); check("counter", "Words: 2" in pg.inner_text("#out"))
    go("/tools/binary"); pg.fill("#text", "A"); pg.click("[data-t=binEncode]"); check("binary", pg.input_value("#text") == "01000001")
    for slug, act, src in [("htmlformat","formatHtml","<p><b>a</b></p>"),("cssformat","formatCss","a{b:c}")]:
        go("/tools/" + slug); pg.fill("#text", src); pg.click(f"[data-t={act}]"); check(slug, "\n  " in pg.input_value("#text"))
    go("/tools/timestamp"); pg.fill("#stamp", "0"); check("timestamp", "1970-01-01" in pg.inner_text("#date"))
    pg.fill("#stamp", "x"); check("timestamp error", "whole" in pg.inner_text("#date"))
    go("/"); pg.keyboard.press("Tab"); check("skip link first", pg.evaluate("document.activeElement.className") == "skip")
    go("/tools/formatter"); pg.fill("#text", "ab"); pg.click("[data-f=reverse]"); check("formatter", pg.input_value("#text") == "ba")
    go("/tools/calculator"); pg.fill("#expr", "6*7"); pg.press("#expr", "Enter"); check("calc", pg.input_value("#expr") == "42")
    go("/tools/password"); pg.click("#generate"); check("password", len(pg.input_value("#password")) == 20)
    go("/tools/stopwatch"); pg.click("#start"); pg.wait_for_timeout(200); check("stopwatch", pg.inner_text("#time") != "00:00.00")
    Image.new("RGB", (100, 50)).save("/tmp/a.png")
    go("/tools/resizer"); pg.set_input_files("[name=image]", "/tmp/a.png")
    with pg.expect_download() as d: pg.click("button.primary")
    check("resize", Image.open(d.value.path()).size == (800, 400))
    go("/tools/json"); pg.click("text=Add to favorites"); check("favorite", "Favorited" in pg.inner_text("main"))
    go("/tools/markdown"); check("markdown", pg.inner_text("#preview h1") == "Hello")
    go("/tools/diff"); pg.fill("#left", "a"); pg.fill("#right", "b"); pg.click("#compare"); check("diff", "1 added" in pg.inner_text("#msg"))
    for slug, act, src, want in [("slug","slugify","A B","a-b"),("entities","htmlEncode","<","&lt;")]:
        go("/tools/" + slug); pg.fill("#text", src); pg.click(f"[data-t={act}]"); check(slug, pg.input_value("#text") == want)
    go("/tools/reading"); pg.fill("#text", "one two"); check("reading", "2 words" in pg.inner_text("#out"))
    go("/tools/ratio"); check("ratio", "16:9" in pg.inner_text("#out"))
    go("/tools/roman"); check("roman", pg.inner_text("#out") == "MMXXVI")
    go("/tools/qr"); pg.evaluate("const b = document.querySelector('button.primary'); b.dataset.label = b.textContent; b.disabled = true; dispatchEvent(new PageTransitionEvent('pageshow'))")
    check("qr button restore", pg.is_enabled("button.primary"))
    pg.click("#menu"); pg.keyboard.press("Escape"); check("escape", not pg.locator("#side").is_visible())
    for width in (320, 375, 768, 1280):
        pg.set_viewport_size({"width": width, "height": 800})
        for theme in ("dark", "light"):
            pg.evaluate(f"localStorage.setItem('theme', '{theme}')")
            for u in ["/", "/dashboard", "/about", "/privacy", "/contact", "/login", "/register"] + ["/tools/" + s for s in TOOLS]:
                go(u); fits(f"{width} {theme} {u}")
                if width == 320:
                    for problem in pg.evaluate(AUDIT): errors.append(f"{theme} {u} {problem}")
            for n, u in [("home", "/"), ("diff", "/tools/diff")]:
                go(u); pg.screenshot(path=f"/tmp/{n}-{width}-{theme}.png")
    pg.set_viewport_size({"width": 320, "height": 700})
    go("/"); pg.screenshot(path="/tmp/m.png")
    pg.set_viewport_size({"width": 1280, "height": 800}); go("/"); fits("desktop"); pg.screenshot(path="/tmp/d.png")
    br.close()
srv.shutdown(); print("ERRORS:", errors)
