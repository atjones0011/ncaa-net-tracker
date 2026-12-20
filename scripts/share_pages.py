"""Static, link-preview-friendly pages for every team, plus preview images and a sitemap.

The real team page lives at team.html#<sport>|<team>, but a URL fragment never reaches the server, so link unfurlers
(iMessage, Slack, X, Facebook) can't read per-team details from it. For each team this writes
docs/t/<sport>/<slug>.html: a tiny page with Open Graph / Twitter meta tags (title, a stats-filled description, and a
preview image) that sends people on to the real page with JavaScript. Unfurlers don't run JavaScript, so they keep
the meta tags. Share buttons copy this URL.

Also writes docs/data/slugs.json (team -> slug), docs/og/<sport>/<slug>.png (1200x630, stable: school color, monogram
and name only, so they are generated once and not on every daily run) and docs/sitemap.xml.
Needs Pillow for images (pip install pillow); without it pages are still written and use the default image.
"""
import html, json, os, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SITE = os.environ.get("SITE_URL", "https://atjones0011.github.io/ncaa-net-tracker").rstrip("/")
LABEL = {"men": "Men's", "women": "Women's"}
W, H = 1200, 630


def slugify(name):
    s = name.lower().replace("&", "").replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def initials(name):
    words = [w for w in re.split(r"[\s-]+", re.sub(r"[().&']", "", name)) if w and w.lower() not in ("of", "the", "at")]
    return (words[0][0] if len(words) < 2 else words[0][0] + words[1][0]).upper() if words else "?"


def lum(hex_):
    r, g, b = (int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def darken(hex_, limit=0.2):
    r, g, b = (int(hex_[i:i + 2], 16) for i in (1, 3, 5))
    while lum("#%02x%02x%02x" % (round(r), round(g), round(b))) > limit:
        r, g, b = r * 0.92, g * 0.92, b * 0.92
    return "#%02x%02x%02x" % (round(r), round(g), round(b))


# ---------------------------------------------------------------- images
def _font(size, bold=True):
    from PIL import ImageFont
    cands = ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Helvetica.ttc",
             "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]
    for p in cands:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size, index=1 if p.endswith(".ttc") and bold else 0)
            except OSError:
                continue
    return ImageFont.load_default()


def _fit(draw, text, max_w, start, min_size=44):
    size = start
    while size > min_size and draw.textlength(text, font=_font(size)) > max_w:
        size -= 4
    return _font(size)


def _wrap(draw, text, max_w, font):
    lines, cur = [], ""
    for w in text.split():
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=font) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur); cur = w
    return lines + [cur]


def team_image(path, name, sport, color):
    from PIL import Image, ImageDraw
    bg = darken(color)
    im = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(im)
    d.rectangle([0, H - 110, W, H], fill=darken(color, 0.12))            # footer band
    d.rounded_rectangle([70, 120, 370, 420], radius=44, fill="#ffffff")  # monogram tile
    f = _font(150); ini = initials(name)
    tw = d.textlength(ini, font=f)
    d.text((220 - tw / 2, 270), ini, font=f, fill=bg, anchor="lm")
    text_w = W - 440 - 60
    f_name = _fit(d, name, text_w, 96)
    lines = _wrap(d, name, text_w, f_name)[:2]
    y = 250 - (len(lines) - 1) * 52
    for ln in lines:
        d.text((420, y), ln, font=f_name, fill="#ffffff", anchor="lm"); y += 104
    d.text((420, y + 6), f"{LABEL[sport]} basketball · NET résumé", font=_font(40, False), fill="#dbe4f5", anchor="lm")
    d.text((70, H - 55), "NET Pulse", font=_font(46), fill="#ffffff", anchor="lm")
    d.text((330, H - 55), "College Basketball Résumé Tracker", font=_font(28, False), fill="#c3cfe6", anchor="lm")
    path.parent.mkdir(parents=True, exist_ok=True)
    im.convert("P", palette=Image.Palette.ADAPTIVE, colors=24).save(path, optimize=True)


def default_image(path):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (W, H), "#0f1b3d")
    d = ImageDraw.Draw(im)
    d.rectangle([0, H - 14, W, H], fill="#2563eb")
    d.text((90, 250), "NET Pulse", font=_font(150), fill="#ffffff", anchor="lm")
    d.text((94, 380), "College Basketball Résumé Tracker", font=_font(48, False), fill="#c3cfe6", anchor="lm")
    d.text((94, 450), "Daily NET history, Quad records and strength of schedule", font=_font(30, False), fill="#8fa2c9", anchor="lm")
    path.parent.mkdir(parents=True, exist_ok=True)
    im.convert("P", palette=Image.Palette.ADAPTIVE, colors=16).save(path, optimize=True)


# ---------------------------------------------------------------- pages
PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="NET Pulse">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{img}">
<meta property="og:image:width" content="{w}">
<meta property="og:image:height" content="{h}">
<meta property="og:image:alt" content="{alt}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{desc}">
<meta name="twitter:image" content="{img}">
<script>location.replace("{target}");</script>
</head>
<body style="font:16px/1.5 -apple-system,Segoe UI,sans-serif;padding:2rem;color:#1b2540">
<p>Opening <a href="{target}">{name}&rsquo;s r&eacute;sum&eacute;</a> on NET Pulse&hellip;</p>
</body>
</html>
"""


def describe(name, conf, rank, record, g):
    bits = [f"{name} ({conf}): NET {rank}, {record}"]
    if g:
        q1 = g["quads"][0]
        bits.append(f"Quad 1 {q1[0]}-{q1[1]}")
        if g.get("sos") is not None:
            bits.append(f"SOS {g['sos']:.0f} ({ordinal(g['sos_rank'])} toughest)")
        bw = g.get("best_win")
        if bw and bw[1] != "non-D1":
            bits.append(f"best win #{bw[2]} {bw[1]}")
    return " · ".join(bits)


def build(sports):
    try:
        import PIL  # noqa: F401
        have_pil = True
    except ImportError:
        have_pil = False
        print("share pages: Pillow not installed, skipping preview images (pip install pillow)")
    colors = json.loads((DOCS / "data" / "colors.json").read_text()) if (DOCS / "data" / "colors.json").exists() else {}
    manifest_p = DOCS / "og" / "manifest.json"
    manifest = json.loads(manifest_p.read_text()) if manifest_p.exists() else {}
    default_p = DOCS / "assets" / "og-default.png"
    if have_pil and not default_p.exists():
        default_image(default_p)
    slugs, urls, made_img = {}, [], 0
    snap = ""
    for sport in sports:
        f = DOCS / "data" / f"{sport}.json"
        if not f.exists():
            continue
        data = json.loads(f.read_text())
        games = json.loads((DOCS / "data" / f"{sport}-games.json").read_text())["teams"] if (DOCS / "data" / f"{sport}-games.json").exists() else {}
        snap = max(snap, data["dates"][-1])
        used, slugs[sport] = set(), {}
        for name, t in sorted(data["teams"].items()):
            rank = t["ranks"][-1]
            if rank is None:
                continue
            slug = base = slugify(name)
            n = 2
            while slug in used:
                slug = f"{base}-{n}"; n += 1
            used.add(slug); slugs[sport][name] = slug
            key = f"{sport}/{slug}"
            color = colors.get(name, "#1c7ed6")
            img_rel = f"og/{key}.png"
            if have_pil and (not (DOCS / img_rel).exists() or manifest.get(key) != color):
                team_image(DOCS / img_rel, name, sport, color); manifest[key] = color; made_img += 1
            has_img = (DOCS / img_rel).exists()
            url = f"{SITE}/t/{key}.html"
            title = f"{name} {LABEL[sport]} NET résumé: #{rank}"
            page = PAGE.format(
                title=html.escape(title, quote=True), desc=html.escape(describe(name, t["conf"], rank, t["records"][-1], games.get(name)), quote=True),
                url=url, img=f"{SITE}/{img_rel}" if has_img else f"{SITE}/assets/og-default.png", w=W, h=H,
                alt=html.escape(f"{name} {LABEL[sport]} basketball on NET Pulse", quote=True),
                target=f"../../team.html#{sport}|" + __import__("urllib.parse", fromlist=["quote"]).quote(name, safe=""), name=html.escape(name))
            out = DOCS / "t" / sport / f"{slug}.html"
            out.parent.mkdir(parents=True, exist_ok=True)
            if not out.exists() or out.read_text() != page:
                out.write_text(page)
            urls.append(url)
    (DOCS / "data" / "slugs.json").write_text(json.dumps(slugs, separators=(",", ":"), sort_keys=True))
    manifest_p.parent.mkdir(parents=True, exist_ok=True)
    manifest_p.write_text(json.dumps(manifest, separators=(",", ":"), sort_keys=True))
    pages = [f"{SITE}/", *(f"{SITE}/{p}.html" for p in ("rankings", "reports", "teams", "compare"))]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sm += [f"<url><loc>{u}</loc>" + (f"<lastmod>{snap}</lastmod>" if snap else "") + "</url>" for u in pages + urls]
    (DOCS / "sitemap.xml").write_text("\n".join(sm + ["</urlset>"]) + "\n")
    print(f"share pages: {len(urls)} teams, {made_img} new preview images")


if __name__ == "__main__":
    build(sys.argv[1:] or ["men", "women"])
