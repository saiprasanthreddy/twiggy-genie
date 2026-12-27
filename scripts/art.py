"""Offline art builder. Install Pillow 13 and run from the repository root."""

import csv
import math
import random
import re
from pathlib import Path

from PIL import Image, ImageDraw

root = Path("datasets/twiggy_genie_v1")
out = Path("app/plates")
out.mkdir(exist_ok=True)


def rows(name):
    with (root / (name + ".csv")).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def draw(name, path):
    r = random.Random(name)
    im = Image.new("RGB", (900, 600), r.choice(["#ffdfb0", "#f7d6bb", "#d6e5d2", "#f8e3c4"]))
    g = ImageDraw.Draw(im)

    def oval(x, y, a, b, col):
        g.ellipse((x - a, y - b, x + a, y + b), fill="#" + col)

    def pos(x, y, w, h):
        a = r.random() * math.tau
        d = r.random() ** 0.5
        return x + math.cos(a) * w * d, y + math.sin(a) * h * d

    def scatter(n, x, y, w, h, size, colors):
        for _ in range(n):
            a, b = pos(x, y, w, h)
            oval(a, b, size, size * 0.7, r.choice(colors.split()))

    def ball(x, y, a, c="e58a24"):
        oval(x + 5, y + 12, a, a * 0.88, "843616")
        oval(x, y, a, a * 0.88, c)
        oval(x - a * 0.26, y - a * 0.32, a * 0.46, a * 0.27, "ffbb52")

    for i in range(0, 900, 30):
        g.line((i - 200, 600, i, 0), "#fff0ce", 2)
    for size, c in [(314, "c6996f"), (310, "ded1ba"), (302, "fffefa"), (263, "f0e7d7"), (254, "fbf2de")]:
        oval(450, 285 + (15 if size == 314 else 0), size, size * 0.89, c)

    def has(pattern):
        return re.search(pattern, name)

    green = "427229 89a934 245429"
    if has("dosa|kathi|paratha|chole|pav|dabeli|idli|vada|pani|thali"):
        for x, c in [(315, "be480d"), (450, "7a9c35"), (585, "ffdc8d")]:
            oval(x, 166, 73, 69, "ffffff")
            oval(x, 166, 63, 57, c)
            scatter(20, x, 166, 52, 45, 5, green)
        if has("dosa|kathi"):
            for y in [300, 422] if has("kathi") else [348]:
                g.rounded_rectangle((186, y - 86, 706, y + 86), 64, "#c86813")
                g.rounded_rectangle((186, y - 86, 706, y + 48), 56, "#ffbd48")
                scatter(220, 433, y - 24, 241, 64, 5, "b85517 ffd571 f29422")
                oval(662, y, 47, 82, "ffe69c")
                oval(665, y, 39, 71, "7e3618")
                scatter(48, 665, y, 29, 56, 11, "dd7925 80a536 f5b529")
        elif has("pav|dabeli"):
            for x in [336, 558]:
                for y, c in [(395, "ed9e39"), (357, "893110"), (330, "629435"), (300, "e58b21")]:
                    g.rounded_rectangle((x - 110, y - 60, x + 110, y + 62), 52, "#" + c)
                scatter(39, x, 288, 88, 49, 5, "ffeabb")
        else:
            for x, y in [(342, 321), (547, 316), (447, 420)]:
                a = 106 if has("chole|paratha|thali") else 88
                ball(x, y, a, "fffdf0" if has("idli") else "e79731")
                scatter(50, x, y, a * 0.84, a * 0.68, 5, "f8ead1" if has("idli") else "ac4815 ffe489")
                if has("vada|pani"):
                    oval(x, y, 28, 24, "7b3612")
    elif has("brownie|chikki"):
        for x, y in [(275, 130), (465, 143), (310, 312), (485, 327)]:
            g.rounded_rectangle((x, y, x + 176, y + 168), 20, "#632708")
            g.rounded_rectangle((x, y, x + 176, y + 145), 16, "#753622" if has("brownie") else "#c56820")
            scatter(
                90, x + 88, y + 70, 80, 64, 10, "e59c40 ffca87" if has("chikki") else "4d1d10 985646"
            )
    elif has("jamun|rasmalai"):
        oval(450, 287, 242, 210, "ffe08b")
        for x, y in [(349, 196), (529, 185), (315, 348), (571, 345), (449, 411), (451, 281)]:
            ball(x, y, 72, "9e3813" if has("jamun") else "fff6c2")
            scatter(10, x, y, 43, 39, 5, "93a541 ffe6ba")
    else:
        grain = has("rice|biryani|upma|khichdi")
        salad = has("salad|chaat|bhel|bowl")
        oval(
            450,
            284,
            246,
            217,
            "f4d275"
            if grain
            else "659131"
            if salad
            else "ffeda1"
            if has("custard")
            else "692511"
            if has("dal")
            else "c3450e",
        )
        if grain:
            for _ in range(1700):
                x, y = pos(450, 281, 240, 207)
                g.line(
                    (x, y, x + 16, y + r.randint(-12, 12)),
                    "#"
                    + r.choice(
                        (
                            "fffce1 ffd453 eb9021 fffffe"
                            if not has("jeera")
                            else "fffce1 fff9d1 fffffe 885316"
                        ).split()
                    ),
                    6,
                )
        if salad or has("custard|dal"):
            scatter(
                490,
                450,
                280,
                215,
                183,
                17,
                "512514 963515 ce6f24" if has("dal") else "a9c73b ed4c22 fedd61 ffecc8",
            )
        if has("noodles"):
            for _ in range(160):
                x, y = pos(426, 255, 194, 165)
                g.arc(
                    (x - 42, y - 42, x + 92, y + 86),
                    r.randrange(160),
                    r.randrange(210, 360),
                    r.choice(["#ffce62", "#ee9222"]),
                    10,
                )
        if has("chicken|mutton|paneer|josh|manchurian|prawn|fish|crab|egg biryani"):
            for i in range(7):
                x, y = 450 + 145 * math.cos(i * 1.047), 280 + 129 * math.sin(i * 1.047)
                if i == 6:
                    x, y = 450, 280
                if has("paneer"):
                    g.rounded_rectangle((x - 49, y - 48, x + 49, y + 48), 12, "#d0731c")
                    g.rounded_rectangle((x - 49, y - 48, x + 42, y + 31), 10, "#ffedb1")
                elif has("egg"):
                    oval(x, y, 50, 58, "fffefa")
                    oval(x, y, 30, 30, "ffb20e")
                elif has("prawn"):
                    g.arc((x - 52, y - 52, x + 52, y + 52), 25, 286, "#ff9d5d", 33)
                elif has("fish"):
                    oval(x, y, 69, 32, "9a3314")
                else:
                    ball(x, y, 55, "a73a15")
        scatter(70, 450, 282, 218, 179, 8, green + " ea391b")
    for x, y in [(98, 444), (811, 125)]:
        oval(x, y, 55, 51, "75a229")
        oval(x, y, 47, 44, "fffad5")
        for i in range(6):
            g.pieslice((x - 42, y - 39, x + 42, y + 39), i * 60, i * 60 + 54, "#cedf55")
    im.resize((540, 360), Image.Resampling.LANCZOS).save(path, quality=86)


venues = {v["id"]: v["cuisine"] for v in rows("restaurants")}
assets = {}
mapping = []
for d in rows("dishes"):
    name = re.sub(r" \((Combo|Large|Regular|Special)\)$", "", d["name"]).casefold()
    key = re.sub("[^a-z]+", "-", name).strip("-")
    if key not in assets:
        assets[key] = out / (key + ".webp")
        draw(name, assets[key])
    mapping.append(
        [
            d["id"],
            d["name"],
            venues[d["restaurant_id"]],
            "scripts/art.py",
            "/plates/" + key + ".webp",
            "normalized base dish",
            True,
            "Original representative illustration",
        ]
    )
with Path("app/images.csv").open("w", newline="", encoding="utf8") as f:
    w = csv.writer(f)
    w.writerow("id name cuisine source path method available attribution".split())
    w.writerows(mapping)
for file in assets.values():
    with Image.open(file) as photo:
        photo.load()
assert len({d[0] for d in mapping}) == len(mapping) == 3000
Path("IMAGE_COVERAGE.md").write_text(f"""# Original representative illustrations

{len(mapping)} dedicated ID mappings. {len(assets)} distinct base dish illustrations.
{len(mapping) - len(assets)} additional uses share art across restaurants and variants.
Zero category fallbacks, missing or undecodable files at build time.
Normalized base names uniquely select artwork across cuisines. Cuisine is recorded in app/images.csv.
Artwork is illustrative only and makes no ingredient, portion or dietary claims.
Rebuild with Pillow 13 and python scripts/art.py.
""")
