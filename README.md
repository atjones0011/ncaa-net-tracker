# NET Pulse (ncaa-net-tracker)

Daily snapshots of the NCAA men's and women's basketball NET rankings, with a dashboard of each team's rank over time, a side-by-side team comparison, and reports on movers, conferences, men vs. women, and Quad records.

- `scripts/collect.py` fetches the current rankings from [ncaa-api](https://github.com/henrygd/ncaa-api) and saves `data/<sport>/<date>.csv`. The date comes from the page's "Through Games" stamp, and repeat days are skipped. Pass `women` to collect the women's rankings.
- `scripts/games.py` collects the game ledger (schedule, results, venues) into `data/games/<sport>/games.csv` from the NCAA scoreboard, via the same API.
- `scripts/derive_games.py` turns the ledger into per-team results: neutral-site inference (venue differs from the home team's most common home venue), Quad classification from current NET, conference record, and strength of schedule. Quad cut lines are per sport (the women's were fitted to the NET page's own Quad columns). Games with no venue in the NCAA data are resolved against NET's published Home/Road/Neutral counts. Non-D1 opponents are labelled `non-D1`, count as Quad 4, and carry rank = lowest NET + 1. SOS is the average opponent NET (lower = tougher).
- `scripts/validate_games.py` is the acceptance check: derived records, Home/Road/Neutral and Quads vs the NET page, plus the list of unmatched school names. Fix mismatches by adding rows to `data/team_aliases.csv` (`alias,net_name`).
- `scripts/colors.py` collects each school's primary color (from the game detail feed) into `data/team_colors.csv`; `data/color_overrides.csv` (school,color) wins over it. The site uses them for tiles and chart lines; teams on one chart with near-identical colors get different dash patterns and point shapes.
- `scripts/share_pages.py` writes a static, link-preview-friendly page per team (`docs/t/<sport>/<slug>.html`, with Open Graph/Twitter tags and a JavaScript redirect to the real page), preview images (`docs/og/`, generated once per team/color, needs Pillow), `docs/data/slugs.json` and `docs/sitemap.xml`. Share buttons copy these URLs, since a `#fragment` URL can't be unfurled by Slack/iMessage.
- `data/rivalries.csv` is a small hand-curated rivalry list (`team_a,team_b,note`, names as in NET) used with conference, ranking proximity and geography (each team's home arena city/state) to pick "related" teams for the team page and Compare suggestions. Extend it freely.
- `scripts/build.py` merges the snapshots into `docs/data/<sport>.json` and the ledger into `docs/data/<sport>-games.json`.
- `scripts/ncaa_api.py` is the shared API client: it tries `$NCAA_API` (a local/self-hosted instance) first and falls back to the public server, with a circuit breaker for a dead instance.
- `.github/workflows/collect.yml` runs both twice daily and commits the result. It starts its own `henrygd/ncaa-api` container (no rate limit) and falls back to the public API if that fails. A stale feed or failed collection makes the run red while the data is still committed.
- `docs/` holds static pages: `index.html` (dashboard), `rankings.html`, `reports.html`, `teams.html` (index), `team.html` (per-team résumé, `#men|Illinois`) and `compare.html` (2-4 teams side by side, `#men|Illinois|Houston`), all served by GitHub Pages. Shared styles and helpers live in `docs/assets/`. Team tiles are generated monograms, not logos.
- `scripts/backfill_wayback.py` is a one-off that backfills earlier dates from Wayback Machine captures.

## Setup
1. Create a **public** GitHub repo and push this directory.
2. Settings → Pages → deploy from branch `main`, folder `/docs`.
3. Actions → "Collect NET rankings" → Run workflow, to test it.

To avoid the public server's rate limit, run your own: `docker run -d --rm -p 3100:3000 henrygd/ncaa-api` and set `NCAA_API=http://localhost:3100`.

Run locally with `python3 scripts/collect.py && python3 scripts/build.py`, then `python3 -m http.server -d docs`.

Bubble Watch is built but switched off (`FEATURES.bubble` in `docs/assets/common.js`): with the expanded tournament field, what counts as "the bubble" needs rethinking before it goes back on the site.
