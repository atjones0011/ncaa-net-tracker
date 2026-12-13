# NET Pulse (ncaa-net-tracker)

Daily snapshots of the NCAA men's and women's basketball NET rankings, with a dashboard of each team's rank over time, plus reports on movers, conferences, bubble teams, men vs. women, and Quad records.

- `scripts/collect.py` fetches the current rankings from [ncaa-api](https://github.com/henrygd/ncaa-api) and saves `data/<sport>/<date>.csv`. The date comes from the page's "Through Games" stamp, and repeat days are skipped. Pass `women` to collect the women's rankings.
- `scripts/build.py` merges the snapshots into `docs/data/<sport>.json`.
- `.github/workflows/collect.yml` runs both daily and commits the result.
- `docs/` holds static pages: `index.html` (dashboard), `rankings.html`, `reports.html`, `teams.html` (index) and `team.html` (per-team résumé, `#men|Illinois`), all served by GitHub Pages. Shared styles and helpers live in `docs/assets/`. Team tiles are generated monograms, not logos.
- `scripts/backfill_wayback.py` is a one-off that backfills earlier dates from Wayback Machine captures.

## Setup
1. Create a **public** GitHub repo and push this directory.
2. Settings → Pages → deploy from branch `main`, folder `/docs`.
3. Actions → "Collect NET rankings" → Run workflow, to test it.

Run locally with `python3 scripts/collect.py && python3 scripts/build.py`, then `python3 -m http.server -d docs`.
