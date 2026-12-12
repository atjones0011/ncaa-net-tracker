"""One-off: backfill snapshots from Wayback Machine captures of the NCAA NET page.

Usage: python scripts/backfill_wayback.py [men|women] [FROM_YYYYMMDD]
Keyed by the page's own "Through Games <date>" stamp, so captures of the same
data collapse to one file and existing snapshots are never overwritten.
"""
import csv, gzip, json, re, sys, time, urllib.request
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from collect import ROOT, SPORTS, snapshot_date

PAGE = "ncaa.com/rankings/"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "ncaa-net-tracker", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=90) as r:
        b = r.read()
        return (gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b).decode("utf-8", "replace")


class Rows(HTMLParser):
    def __init__(self):
        super().__init__(); self.rows, self.cur, self.cell = [], None, None
    def handle_starttag(self, tag, a):
        if tag == "tr": self.cur = []
        elif tag == "td" and self.cur is not None: self.cell = ""
    def handle_data(self, d):
        if self.cell is not None: self.cell += d
    def handle_endtag(self, tag):
        if tag == "td" and self.cell is not None: self.cur.append(self.cell.strip()); self.cell = None
        elif tag == "tr":
            if self.cur and len(self.cur) >= 4: self.rows.append(self.cur)
            self.cur = None


def main(sport="men", start="20261101"):
    path = SPORTS[sport]
    cdx = json.loads(get(f"https://web.archive.org/cdx/search/cdx?url={PAGE}{path}&from={start}"
                         "&output=json&fl=timestamp&filter=statuscode:200&collapse=timestamp:8"))[1:]
    for (ts,) in cdx:
        html = get(f"https://web.archive.org/web/{ts}id_/https://www.ncaa.com/rankings/{path}")
        m = re.search(r"Through Games[^<]+", html)
        if not m:
            print(ts, "no date stamp, skipping"); continue
        date = snapshot_date(m[0])
        out = ROOT / "data" / sport / f"{date}.csv"
        p = Rows(); p.feed(html)
        if out.exists() or len(p.rows) < 300:
            print(ts, date, "exists" if out.exists() else f"only {len(p.rows)} rows, skipping"); continue
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", newline="") as f:
            w = csv.writer(f); w.writerow(["rank", "team", "record", "conf"])
            for r in p.rows: w.writerow([r[0], r[1], r[2], r[3]])
        print(ts, date, f"saved {len(p.rows)} teams")
        time.sleep(2)


if __name__ == "__main__":
    main(*sys.argv[1:3])
