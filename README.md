# TOOLIFY 1.3
27 free everyday tools built with Python, Flask, SQLite and vanilla JavaScript. No paid features, no ads.

## Install (Python 3.10+ expected; tested on 3.12)
    python -m venv .venv
    source .venv/bin/activate          # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    cp .env.example .env               # Windows: copy .env.example .env
    python -c "import secrets; print(secrets.token_hex(32))"   # paste into SECRET_KEY
    flask --app app init-db
    flask --app app create-admin yourname
    flask --app app run

## Development and testing
    pip install -r requirements-dev.txt && playwright install chromium
    python -m unittest discover -s tests -t . -v
    node --test tests/logic.test.js                 # Node 18+
    PYTHONPATH=. python tests/browser_check.py      # PowerShell: $env:PYTHONPATH="."; python tests/browser_check.py
`flask --app app run --debug` reloads on change; never use debug mode in production.
Code: `toolify/` (`tools.py` registry, `static/logic.js` tool logic, `static/tools.js` page behavior).

## Environment variables
| Name | Default | Meaning |
|---|---|---|
| SECRET_KEY | required | Session signing key |
| COOKIE_SECURE | 0 | 1 behind HTTPS: Secure cookie and HSTS |
| SITE_URL | empty | Public address; enables canonical URLs and sitemap |
| CONTACT_EMAIL | empty | Shown on the contact page |
| EVENT_RETENTION_DAYS | 0 | Delete older usage events; 0 keeps all |
| TRUSTED_PROXY_HOPS | 0 | Reverse proxies in front of the app |

## Backup, upgrade and rollback
Back up with the app stopped by copying `instance/toolify.db`. To upgrade, back up, replace the code (keep
`.env` and `instance/`), `pip install -r requirements.txt`, and start. Migrations run automatically
(schema 3) after writing `toolify.db.bak-v<old version>`. They only add tables and indexes.
**Rollback to 1.2 needs the backup restored:** older code refuses a newer database. Backups contain password hashes.
`flask --app app purge-events` applies retention now; deleted events cannot be recovered without a backup.

## Deployment requirements
- A production WSGI server (for example `waitress-serve app:app`, installed separately) behind HTTPS.
- COOKIE_SECURE=1, SITE_URL, and TRUSTED_PROXY_HOPS matching your proxy. Too high a value lets clients spoof IPs.
- One process (rate limits are in memory), a persistent writable `instance/`, scheduled backups.

## Known limitations
- No password reset or email verification. Registration reveals whether a username is taken.
- Rate limits reset on restart. Login limits are per IP, not per account.
- Browser-tool usage counts can be inflated by clients.
- HTML and CSS formatters re-indent without validating; line breaks can change inline spacing. 100,000 character limit.
- Sentence counting is approximate (abbreviations split sentences).
- Markdown supports a subset. HTML decoding covers numeric and common named entities.
- Images: 5 MB, 20 megapixels, 4000 px output; animation and metadata are not kept.
- QR text is limited to 1,000 bytes.
