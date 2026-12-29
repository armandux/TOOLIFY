import base64, importlib.util, io, logging, pathlib, re, sqlite3, tempfile, unittest
from PIL import Image
from toolify import create_app, db
from toolify.tools import TOOLS
QR = importlib.util.find_spec("qrcode") is not None


class AppTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.app = create_app({"SECRET_KEY": "test", "DATABASE": self.dir.name + "/t.db", "TESTING": True})
        self.app.test_cli_runner().invoke(args=["init-db"])
        self.c = self.app.test_client()

    def tearDown(self):
        self.dir.cleanup()

    def post(self, url, client=None, **data):
        client = client or self.c
        client.get("/")
        with client.session_transaction() as s:
            data["csrf"] = s["csrf"]
        return client.post(url, data=data)

    def test_pages(self):
        for url in ["/", "/about", "/privacy", "/contact", "/login", "/register"] + [
                f"/tools/{s}" for s in TOOLS]:
            self.assertEqual(self.c.get(url).status_code, 200, url)
        self.assertEqual(self.c.post("/login").status_code, 400)  # CSRF

    def test_home_shows_cards(self):
        self.assertIn(b"JSON Formatter</b>", self.c.get("/").data)

    def test_accounts_and_admin(self):
        pw = "long-password-1"
        self.assertEqual(self.post("/register", username="alice", password=pw).status_code, 302)
        self.assertEqual(self.c.get("/admin/").status_code, 404)
        self.assertEqual(self.post("/api/use/counter").status_code, 204)
        self.assertIn(b"Word Counter", self.c.get("/dashboard").data)
        self.assertEqual(self.post("/logout").status_code, 302)
        self.assertEqual(self.c.get("/dashboard").status_code, 302)
        self.assertEqual(self.post("/login", username="alice", password=pw).status_code, 302)
        with self.app.app_context():
            db.add_user("boss", pw, True)
        boss = self.app.test_client()
        self.post("/login", boss, username="boss", password=pw)
        self.assertIn(b"alice", boss.get("/admin/").data)
        self.post("/admin/users/1/toggle", boss)
        self.assertEqual(self.c.get("/dashboard").status_code, 302)  # disabled
        self.post("/admin/users/1/delete", boss)
        self.assertNotIn(b"<td>alice", boss.get("/admin/").data)

    def test_favorites_password_delete_and_limits(self):
        pw = "long-password-1"
        self.post("/register", username="carol", password=pw)
        self.post("/favorites/json")
        self.assertIn(b"JSON Formatter</b>", self.c.get("/dashboard").data)
        self.post("/favorites/json")
        self.assertNotIn(b"JSON Formatter</b>", self.c.get("/dashboard").data)
        other = self.app.test_client()
        self.post("/login", other, username="carol", password=pw)
        self.post("/account/password", current=pw, password=pw + "x", repeat=pw + "x")
        self.assertEqual(self.c.get("/dashboard").status_code, 200)
        self.assertEqual(other.get("/dashboard").status_code, 302)
        self.post("/account/delete", current="wrong")
        self.assertEqual(self.c.get("/dashboard").status_code, 200)
        self.post("/account/delete", current=pw + "x")
        self.assertEqual(self.c.get("/dashboard").status_code, 302)
        for _ in range(5):
            self.post("/login", username="carol", password="bad")
        self.assertIn(b"Too many attempts", self.post("/login", username="carol", password="bad").data)

    @unittest.skipUnless(QR, "qrcode is not installed")
    def test_real_qr_lengths_and_png(self):
        for text in ["a", "https://example.com/?q=1", "ačiū " * 20, "x" * 1000]:
            html = self.post("/tools/qr", text=text).data.decode()
            png = base64.b64decode(html.split("data:image/png;base64,")[1].split('"')[0])
            Image.open(io.BytesIO(png)).verify()
            if len(text) < 200 and importlib.util.find_spec("cv2"):
                import cv2, numpy
                pixels = cv2.imdecode(numpy.frombuffer(png, numpy.uint8), cv2.IMREAD_GRAYSCALE)
                self.assertEqual(cv2.QRCodeDetector().detectAndDecode(pixels)[0], text)
        for bad in ["", " ", "x" * 1001]:
            self.assertNotIn(b"data:image/png", self.post("/tools/qr", text=bad).data)

    def test_resize(self):
        src = io.BytesIO()
        Image.new("RGB", (100, 50)).save(src, "PNG")
        src.seek(0)
        r = self.post("/tools/resizer", image=(src, "a.png"), width="40", height="40", keep="on")
        self.assertEqual(Image.open(io.BytesIO(r.data)).size, (40, 20))
        r = self.post("/tools/resizer", image=(io.BytesIO(b"nope"), "a.png"), width="40", height="40")
        self.assertIn(b"valid PNG", r.data)

    def test_fixes_for_unknown_tools_and_huge_ids(self):
        with self.app.app_context():
            uid = db.add_user("boss", "long-password-1", True)
            for tool in ["gone", "gone", "json"]:
                db.run("INSERT INTO events(user_id,tool) VALUES(?,?)", (uid, tool))
            self.assertEqual(db.recent_slugs(uid), ["json"])
        self.post("/login", username="boss", password="long-password-1")
        self.assertIn(b"gone (removed)", self.c.get("/admin/").data)
        popular = self.c.get("/").data.split(b"Popular tools")[1].split(b"All tools")[0]
        self.assertEqual(popular.count(b'class="card"'), 4)
        self.assertEqual(self.post(f"/admin/users/{10**30}/delete").status_code, 404)

    def test_frontend_fix_guards(self):
        js = pathlib.Path("toolify/static/tools.js").read_text()
        self.assertNotIn(":has(", js)
        self.assertIn("pageshow", js)

    def test_migration_keeps_data_and_retention(self):
        path = self.dir.name + "/old.db"
        con = sqlite3.connect(path)
        con.executescript(db.SCHEMA + """INSERT INTO users(username,password_hash) VALUES('old','h');
            INSERT INTO favorites VALUES(1,'json');
            INSERT INTO events(user_id,tool,created) VALUES(1,'json','2000-01-01'),(1,'json',CURRENT_TIMESTAMP);""")
        con.close()
        config = {"SECRET_KEY": "t", "DATABASE": path}
        create_app(config)
        create_app({**config, "EVENT_RETENTION_DAYS": 30})
        con = sqlite3.connect(path)
        count = lambda table: con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], 3)
        self.assertEqual([count("users"), count("favorites"), count("events")], [1, 1, 1])
        self.assertIn("events_user_tool", [r[1] for r in con.execute("PRAGMA index_list(events)")])
        con.close()
        self.assertTrue(pathlib.Path(path + ".bak-v0").exists())

    def test_seo(self):
        self.assertEqual(self.c.get("/sitemap.xml").status_code, 404)
        self.app.config["SITE_URL"] = "https://example.com"
        self.assertIn(b"https://example.com/tools/roman", self.c.get("/sitemap.xml").data)
        self.assertIn(b"Sitemap:", self.c.get("/robots.txt").data)
        page = self.c.get("/tools/roman?x=1").data
        self.assertIn(b'rel="canonical" href="https://example.com/tools/roman"', page)
        self.assertIn(b"Related tools", page)
        self.assertEqual(self.c.get("/login").headers["X-Robots-Tag"], "noindex")

    def test_resize_edge_cases(self):
        def resize(img, fmt="PNG", w="10", h="10", **save):
            src = io.BytesIO()
            img.save(src, fmt, **save)
            src.seek(0)
            return self.post("/tools/resizer", image=(src, "a"), width=w, height=h, keep="on")
        r = resize(Image.new("RGB", (40, 20)), "MPO", save_all=True, append_images=[Image.new("RGB", (40, 20), "red")])
        self.assertEqual(r.mimetype, "image/jpeg")
        self.assertEqual(Image.open(io.BytesIO(resize(Image.new("RGB", (4000, 1))).data)).size, (10, 1))
        for w in ["", "abc", "0", "-1", "4001", "9" * 5000]:
            self.assertIn(b'class="flash"', resize(Image.new("RGB", (5, 5)), w=w).data, w[:9])
        self.assertIn(b"valid PNG", resize(Image.new("RGB", (5, 5)), "GIF").data)
        self.assertEqual(self.post("/tools/resizer", image=(io.BytesIO(b"x" * 6_000_000), "a"), width="1", height="1").status_code, 413)

    def test_hostile_input_and_logs(self):
        secret = "S3cret-password-value"
        with self.assertLogs(level="DEBUG") as logs:
            logging.getLogger("test").debug("start")
            self.post("/register", username="dora", password=secret)
            self.post("/logout")
            self.post("/login", username="' OR 1=1 --", password=secret)
            self.assertEqual(self.c.get("/dashboard").status_code, 302)
        self.assertNotIn(secret, "".join(logs.output))
        r = self.post("/register", username="<script>x</script>", password=secret)
        self.assertNotIn(b"<script>x", r.data)
        for url in ["/tools/nope", "/nope", "/tools/../x", "/admin/", "/admin/?page=abc"]:
            self.assertEqual(self.c.get(url).status_code, 404, url)
        self.assertEqual(self.c.get("/logout").status_code, 405)
        self.assertEqual(self.post("/api/use/nope").status_code, 404)
        self.assertEqual(self.c.post("/api/use/json", headers={"X-CSRF-Token": "é"}).status_code, 400)

    def test_every_post_route_needs_csrf_and_login(self):
        for rule in self.app.url_map.iter_rules():
            if "POST" in rule.methods:
                url = rule.rule.replace("<slug>", "json").replace("<int:user_id>", "1").replace("<any(toggle, delete):action>", "delete")
                self.assertEqual(self.c.post(url).status_code, 400, url)
        for url in ["/favorites/json", "/logout", "/account/password", "/account/delete"]:
            self.assertIn("/login", self.post(url).location, url)
        self.assertEqual(self.post("/admin/users/1/delete").status_code, 404)

    def test_admin_missing_user_limits_headers(self):
        with self.app.app_context():
            db.add_user("boss", "long-password-1", True)
        self.post("/login", username="boss", password="long-password-1")
        self.post("/admin/users/999/delete")
        self.assertIn(b"no longer exists", self.c.get("/admin/").data)
        csp = self.c.get("/").headers["Content-Security-Policy"]
        self.assertIn("form-action 'self'", csp)
        other = self.app.test_client()
        codes = [self.post("/login", other, username="boss", password="bad").status_code for _ in range(6)]
        self.assertEqual(codes[-1], 429)

    def test_no_broken_internal_links_and_unique_metadata(self):
        self.app.config["SITE_URL"] = "https://example.com"
        seen, todo, titles = set(), ["/"], []
        while todo:
            url = todo.pop()
            if url in seen:
                continue
            seen.add(url)
            r = self.c.get(url, follow_redirects=True)
            self.assertEqual(r.status_code, 200, url)
            if r.mimetype == "text/html":
                html = r.data.decode()
                todo += re.findall(r'(?:href|src)="(/[^"]*)"', html)
                if not url.startswith(("/login", "/register")):
                    titles.append(html.split("<title>")[1].split("</title>")[0])
                    self.assertIn('name="description"', html)
            r.close()
        self.assertEqual(len(titles), len(set(titles)))
        self.assertTrue(all(f"/tools/{s}" in seen for s in TOOLS))


if __name__ == "__main__":
    unittest.main()
