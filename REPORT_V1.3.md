# TOOLIFY V1.3 technical report

## Status
**Not ready for release until QR generation is verified.** `qrcode` could not be installed (no package
network). No stand-in was used; the real test was skipped.

## Changes
See CHANGELOG.md for fixed bugs and new features. The requested Word Counter already existed, so it was
extended instead of duplicated: the total is **27 tools, not 28**. No tools or routes were removed.
Dependencies are unchanged.

## Route review
Public: `/`, `/tools/<slug>`, `/about`, `/privacy`, `/contact`, `/register`, `/login`, `/robots.txt`,
`/sitemap.xml`, `/api/use/<slug>`. Logged in: `/favorites/<slug>`, `/dashboard`, `/logout`,
`/account/password`, `/account/delete`. Admin only: `/admin/`, `/admin/users/<id>/<action>`.

## Security
Covered by automated tests: CSRF rejection on every POST route; login required on account routes; non-admins
get 404; an injection string at login does not sign in; a script-like username is not reflected as markup;
the password used in the test is absent from captured log records; login throttling; session revocation on
password change; CSP form-action.
Reviewed in code only: parameterized SQL, cookie flags, HSTS, ProxyFix, 500 page, upload limits, lock.
Not done: penetration test, dependency vulnerability scan, concurrency test, production server logs.

## Performance
Static requests no longer query the user. Added an index for dashboard history (the query plan showed a
temporary sort). Static files are cached for a year with a version parameter. The popular-tools query
scans an index over all events; set retention or add a summary table if the table grows large.
Page timing and load were not measured.

## Accessibility and SEO
See TEST_RESULTS.md. A test follows internal links from the home page: all returned 200, indexed pages had
descriptions and unique titles. Canonical and sitemap need SITE_URL. There is no social preview image.

## Manual testing required
1. `pip install -r requirements-dev.txt`, run all tests, confirm **0 skipped**, then scan QR codes with a phone.
2. Real iOS and Android devices (including a camera photo in the resizer), Safari and Firefox.
3. Keyboard-only and screen reader pass; hover, focus and error-state contrast; visual review.
4. Upgrade a copy of your real database and try rollback.
5. HTTPS deployment: cookies, HSTS, proxy client IPs, sitemap URLs.

## Remaining issues
See "Known limitations" in README.md.
