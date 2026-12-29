# Changelog
## 1.3
### Fixed
- Multi-picture (MPO) phone JPEGs downloaded as .mpo files.
- Very thin images failed to resize with "keep proportions".
- QR text was cleared after generating.
- "Copy Markdown" button label changed to "Copy" after use.
- Admin actions on a missing user reported success.
- Blocked logins still ran password hashing; they now return 429 first.
- Failed usage logging caused an unhandled browser promise rejection.
### Added
- Timestamp, binary, HTML formatter and CSS formatter tools.
- Sentence and paragraph counts in the existing Word Counter.
- CSP base-uri, form-action, object-src; HSTS with secure cookies; optional ProxyFix; safe 500 page.
- Thread lock on rate limits; user_id event index (schema 3); versioned, long-cached static files.
- Edge-case, CSRF, link, log and migration tests; contrast and accessible-name checks.
## 1.2
### Fixed
- Admin page no longer depends on every logged tool still existing.
- Popular and recent lists skip removed or renamed tools.
- Removed the CSS `:has()` selector from JavaScript.
- Submit buttons are restored after Back navigation.
- Oversized admin user IDs return 404.
### Added
- Markdown editor, slug generator, diff checker, HTML entities, reading time, aspect ratio, Roman numerals.
- Schema version with migrations and pre-migration backup; event indexes; optional retention and `purge-events`.
- Meta descriptions, Open Graph tags, canonical URLs, sitemap.xml, robots.txt, noindex on private pages.
- "How it works" text and related-tool links; browser check script; requirements-dev.txt.
### Changed
- Sidebar grouped by category and sticky; Escape closes the mobile menu; skip link; stronger input borders.
- `qrcode` is imported only when used, so a missing package shows an error instead of stopping the app.
