#!/usr/bin/env python3
"""Generate every SVG card into cards/ and refresh the marked block in README.md.

STATIC=1 renders the final animation frame (no CSS or SMIL animation).
"""
import base64
import datetime as dt
import html
import json
import os
import re
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent
CARDS = ROOT / "cards"
STATIC = os.environ.get("STATIC") == "1"
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
T = CONFIG["theme"]
W = 900
START, END = "<!-- CARDS:START -->", "<!-- CARDS:END -->"


def esc(value):
    return html.escape(str(value), quote=True)


def clean(value):
    """Collapse whitespace and drop characters that are invalid in XML."""
    value = re.sub(r"[^\x09\x0a\x0d\x20-퟿-�\U00010000-\U0010ffff]", "", str(value))
    return " ".join(value.split())


@lru_cache(maxsize=None)
def metrics(role):
    font = TTFont(ROOT / CONFIG["fonts"][role])
    return font.getBestCmap(), font["hmtx"], font["head"].unitsPerEm


def width(value, role, size):
    cmap, hmtx, upm = metrics(role)
    return sum(hmtx[cmap[ord(c)]][0] if ord(c) in cmap else upm * 0.9 for c in value) * size / upm


def wrap(value, role, size, max_width, max_lines):
    lines, line = [], ""
    for word in value.split():
        while width(word, role, size) > max_width:  # very long unbroken word
            word = word[:-2] + "…"
        trial = f"{line} {word}".strip()
        if width(trial, role, size) <= max_width:
            line = trial
        else:
            lines.append(line)
            line = word
    lines.append(line)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        while last and width(last + "…", role, size) > max_width:
            last = last[:-1]
        lines[-1] = last + "…"
    return lines


def fit(value, role, size, max_width):
    return min(size, size * max_width / max(width(value, role, size), 1))


@lru_cache(maxsize=None)
def subset(role, chars):
    """Subset a font with pyftsubset and return it as a base64 WOFF data URI."""
    with tempfile.TemporaryDirectory() as tmp:
        text_file, out = Path(tmp, "chars.txt"), Path(tmp, "font.woff")
        text_file.write_text(chars, encoding="utf-8")
        subprocess.run(
            [sys.executable, "-m", "fontTools.subset",  # same program as `pyftsubset`
             str(ROOT / CONFIG["fonts"][role]), f"--text-file={text_file}",
             "--flavor=woff", "--no-recalc-timestamp", f"--output-file={out}"],
            check=True, capture_output=True)
        return "data:font/woff;base64," + base64.b64encode(out.read_bytes()).decode()


def anim(kind, delay):
    return "" if STATIC else f'class="{kind}" style="animation-delay:{delay:.2f}s"'


class Card:
    def __init__(self, w, h, title):
        self.w, self.h, self.title = w, h, title
        self.body = []
        self.chars = {"display": set(), "body": set(), "strong": set()}

    def add(self, markup):
        self.body.append(markup)

    def text(self, x, y, value, size, role="body", fill=None, anchor="start", extra=""):
        value = clean(value)
        self.chars[role].update(value)
        self.add(f'<text x="{x}" y="{y}" class="{role}" font-size="{size:.1f}" '
                 f'fill="{fill or T["text"]}" text-anchor="{anchor}" {extra}>{esc(value)}</text>')

    def open(self, delay, kind="rise"):
        self.add(f"<g {anim(kind, delay)}>")

    def close(self):
        self.add("</g>")

    def svg(self):
        faces = "".join(
            f"@font-face{{font-family:'c-{role}';src:url({subset(role, ''.join(sorted(c)))}) format('woff')}}"
            f".{role}{{font-family:'c-{role}',system-ui,sans-serif}}"
            for role, c in self.chars.items() if c)
        motion = "" if STATIC else """
.rise{animation:rise .8s cubic-bezier(.2,.7,.2,1) both}
.fade{animation:fade .6s ease-out both}
.grow{transform-box:fill-box;transform-origin:50% 100%;animation:grow .9s cubic-bezier(.2,.7,.2,1) both}
.draw{stroke-dasharray:1;animation:draw 1.2s ease-out both}
.drift{animation:drift 14s ease-in-out infinite alternate}
@keyframes rise{from{opacity:0;transform:translateY(18px)}to{opacity:1;transform:translateY(0)}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes grow{from{transform:scaleY(0)}to{transform:scaleY(1)}}
@keyframes draw{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}
@keyframes drift{from{transform:translate(-30px,-8px)}to{transform:translate(30px,10px)}}
@media (prefers-reduced-motion: reduce){*{animation:none!important;transition:none!important}.motion{display:none}}
"""
        w, h = self.w, self.h
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{esc(clean(self.title))}">\n<title>{esc(clean(self.title))}</title>\n'
            f"<style>{faces}{motion}</style>\n"
            f'<defs><clipPath id="clip"><rect width="{w}" height="{h}" rx="18"/></clipPath>'
            f'<radialGradient id="glow"><stop offset="0" stop-color="{T["accent"]}" stop-opacity=".22"/>'
            f'<stop offset="1" stop-color="{T["accent"]}" stop-opacity="0"/></radialGradient>'
            f'<pattern id="grid" width="30" height="30" patternUnits="userSpaceOnUse">'
            f'<path d="M30 0H0V30" fill="none" stroke="{T["accent"]}" stroke-opacity=".06"/></pattern></defs>\n'
            f'<g clip-path="url(#clip)"><rect width="{w}" height="{h}" fill="{T["bg"]}"/>'
            f'<rect width="{w}" height="{h}" fill="url(#grid)"/>'
            f'<g class="drift"><ellipse cx="{w * .82:.0f}" cy="{h * .2:.0f}" rx="{w * .38:.0f}" '
            f'ry="{h * .75:.0f}" fill="url(#glow)"/></g>\n' + "\n".join(self.body) +
            f'\n</g><rect x=".75" y=".75" width="{w - 1.5}" height="{h - 1.5}" rx="17.5" fill="none" '
            f'stroke="{T["border"]}" stroke-width="1.5"/>\n</svg>\n')

    def save(self, name):
        (CARDS / name).write_text(self.svg(), encoding="utf-8")


def heading(card, label, delay, note=""):
    card.open(delay)
    card.add(f'<rect x="32" y="29" width="4" height="22" rx="2" fill="{T["accent"]}"/>')
    card.text(48, 48, label, 22, "display")
    if note:
        card.text(card.w - 32, 47, note, 13, fill=T["muted"], anchor="end")
    card.close()


def chips(card, items, x, y, max_x, delay):
    for i, item in enumerate(items):
        w = width(item, "strong", 15) + 28
        if x + w > max_x:
            x, y = 32, y + 44
        card.open(delay + i * .07)
        card.add(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="34" rx="17" fill="{T["panel"]}" '
                 f'stroke="{T["accent_soft"]}"/>')
        card.text(round(x + w / 2, 1), y + 22, item, 15, "strong", anchor="middle")
        card.close()
        x += w + 10


def portrait_uri():
    path = ROOT / CONFIG.get("portrait", "")
    if not path.is_file():
        return None
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


def hero():
    c = Card(W, 320, f'{CONFIG["name"]}: {CONFIG["intro"]}')
    if not STATIC:  # SMIL particles, hidden for reduced motion
        c.add('<g class="motion">')
        for i in range(18):
            x, y, dur = (i * 137) % W, 40 + (i * 83) % 260, 4 + i % 5
            c.add(f'<circle cx="{x}" cy="{y}" r="{1.2 + i % 3 * .6:.1f}" fill="{T["accent"]}" opacity=".25">'
                  f'<animate attributeName="cy" values="{y};{y - 22};{y}" dur="{dur + 4}s" repeatCount="indefinite"/>'
                  f'<animate attributeName="opacity" values=".1;.6;.1" dur="{dur}s" repeatCount="indefinite"/></circle>')
        c.add("</g>")
    uri = portrait_uri()
    text_width = 570 if uri else 800
    c.open(.1)
    c.text(48, 70, "DIVYA.DEV", 15, "strong", T["accent"], extra='letter-spacing="4"')
    c.close()
    c.open(.25)
    c.text(46, 152, CONFIG["name"], 76, "display")
    c.close()
    c.add(f'<path d="M50 174H250" pathLength="1" {anim("draw", .5)} stroke="{T["accent"]}" stroke-width="4" stroke-linecap="round" fill="none"/>')
    c.open(.45)
    c.text(48, 219, CONFIG["intro"], fit(CONFIG["intro"], "strong", 24, text_width), "strong")
    c.close()
    c.open(.6)
    c.text(48, 262, f'{CONFIG["location"]}  •  {CONFIG["education"]}', 16, fill=T["muted"])
    c.close()
    if uri:
        c.open(.4, "fade")
        c.add(f'<clipPath id="face"><circle cx="741" cy="160" r="100"/></clipPath>'
              f'<image href="{uri}" x="641" y="60" width="200" height="200" '
              f'preserveAspectRatio="xMidYMid slice" clip-path="url(#face)"/>'
              f'<circle cx="741" cy="160" r="103" fill="none" stroke="{T["accent"]}" stroke-width="3"/>')
        c.close()
    c.save("hero.svg")


def tile(filename, title, subtitle, icon, delay):
    c = Card(300, 200, f"{title}: {subtitle}")
    c.open(delay)
    c.add(f'<g fill="none" stroke="{T["accent"]}" stroke-width="3" stroke-linecap="round" '
          f'stroke-linejoin="round">{icon}</g>')
    c.text(28, 130, title, fit(title, "display", 27, 244), "display")
    c.text(28, 160, subtitle, fit(subtitle, "body", 17, 210), fill=T["muted"])
    c.text(272, 163, "→", 24, "strong", T["accent"], "end")
    c.close()
    c.save(filename)


def tiles():
    tile("tile-portfolio.svg", "Portfolio", "Visit my website",
         '<rect x="28" y="32" width="56" height="44" rx="7"/><path d="M28 46H84M38 39h1M46 39h1"/>', .5)
    tile("tile-projects.svg", "GitHub Projects", "Browse repositories",
         '<path d="M28 38a6 6 0 0 1 6-6h14l8 9h22a6 6 0 0 1 6 6v23a6 6 0 0 1-6 6H34a6 6 0 0 1-6-6z"/>', .65)
    tile("tile-stack.svg", "Tech Stack", "Skills and interests",
         '<path d="M56 28l30 14-30 14-30-14zM28 56l28 14 28-14M28 68l28 13 28-13"/>', .8)


def stack():
    c = Card(W, 220, "Tech stack: " + ", ".join(CONFIG["skills"]))
    heading(c, "Tech Stack", .9)
    chips(c, CONFIG["skills"], 32, 74, W - 32, 1.0)
    c.open(1.4)
    c.text(32, 152, "INTERESTS", 12, "strong", T["accent"], extra='letter-spacing="3"')
    c.text(32, 182, "  •  ".join(CONFIG["interests"]), 16, fill=T["muted"])
    c.close()
    c.save("stack.svg")


def compute_stats(days):
    """days: list of {date, count}. Returns streak, active days, busiest day and monthly totals."""
    days = sorted(days, key=lambda d: d["date"])
    streak, tail = 0, list(reversed(days))
    if tail and tail[0]["count"] == 0:  # today is not over yet: it does not break the streak
        tail = tail[1:]
    for d in tail:
        if not d["count"]:
            break
        streak += 1
    busiest = max(days, key=lambda d: (d["count"], d["date"]), default=None)
    months = {}
    for d in days:
        months[d["date"][:7]] = months.get(d["date"][:7], 0) + d["count"]
    return {
        "streak": streak,
        "active": sum(1 for d in days if d["count"]),
        "busiest": busiest if busiest and busiest["count"] else None,
        "months": list(months.items())[-12:],
    }


def pretty(date):
    d = dt.date.fromisoformat(date[:10])
    return f"{d.day} {d:%b %Y}"


def plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def waiting(card, y):
    card.open(1.3)
    card.text(card.w / 2, y, "Waiting for the first data sync", 20, "strong", anchor="middle")
    card.text(card.w / 2, y + 30, "Run the “Update profile cards” workflow in the Actions tab.", 15,
              fill=T["muted"], anchor="middle")
    card.close()


def stats(data):
    c = Card(W, 430, "GitHub contribution statistics")
    note = f"Last 12 months  •  Updated {pretty(data['generated_at'])}" if data["days"] else ""
    heading(c, "GitHub Statistics", 1.1, note)
    if not data["days"]:
        waiting(c, 220)
        c.save("stats.svg")
        return
    s = compute_stats(data["days"])
    busiest = s["busiest"]
    boxes = [
        ("Current streak", plural(s["streak"], "day"), "consecutive days"),
        ("Total active days", str(s["active"]), "in the period shown"),
        ("Busiest day", pretty(busiest["date"]) if busiest else "—",
         plural(busiest["count"], "contribution") if busiest else "no contributions yet"),
    ]
    for i, (label, value, sub) in enumerate(boxes):
        x = 32 + i * 282
        c.open(1.2 + i * .12)
        c.add(f'<rect x="{x}" y="70" width="272" height="104" rx="12" fill="{T["panel"]}" stroke="{T["border"]}"/>')
        c.text(x + 18, 97, label, 13, fill=T["muted"])
        c.text(x + 18, 136, value, fit(value, "display", 30, 236), "display", T["accent"])
        c.text(x + 18, 160, sub, 12, fill=T["muted"])
        c.close()
    c.text(32, 210, "Contributions by month", 15, "strong")
    peak = max([v for _, v in s["months"]] + [1])
    slot = (W - 64) / max(len(s["months"]), 1)
    c.add(f'<path d="M32 386H{W - 32}" stroke="{T["border"]}"/>')
    for i, (month, value) in enumerate(s["months"]):
        h = max(value / peak * 132, 3 if value else 0)
        x = 32 + i * slot
        c.add(f'<rect {anim("grow", 1.4 + i * .06)} '
              f'x="{x + slot * .2:.1f}" y="{386 - h:.1f}" width="{slot * .6:.1f}" height="{h:.1f}" rx="2" '
              f'fill="{T["accent"]}"/>')
        c.open(1.6 + i * .06, "fade")
        c.text(round(x + slot / 2, 1), round(378 - h, 1), value, 12, "strong", anchor="middle")
        c.text(round(x + slot / 2, 1), 408, f"{dt.date.fromisoformat(month + '-01'):%b}", 12,
               fill=T["muted"], anchor="middle")
        c.close()
    c.save("stats.svg")


def repo_cards(repos):
    made = []
    for i, repo in enumerate(repos):
        slug = "repo-" + re.sub(r"[^A-Za-z0-9._-]", "-", repo["name"]) + ".svg"
        c = Card(W, 210, f'Repository {repo["name"]}')
        delay = 1.7 + i * .25
        c.open(delay)
        c.text(32, 36, "FEATURED REPOSITORY", 11, "strong", T["accent"], extra='letter-spacing="3"')
        c.text(32, 72, repo["name"], fit(repo["name"], "display", 27, 836), "display")
        desc = clean(repo["description"]) or "No description provided."
        for n, line in enumerate(wrap(desc, "body", 16, 836, 2)):
            c.text(32, 103 + n * 23, line, 16, fill=T["muted"])
        c.close()
        c.open(delay + .15)
        x, shades = 32, [1, .72, .5, .32]
        for j, lang in enumerate(repo["languages"]):
            label = f'{lang["name"]} {lang["share"] * 100:.1f}%'
            c.add(f'<circle cx="{x + 5}" cy="157" r="5" fill="{T["accent"]}" opacity="{shades[j % 4]}"/>')
            c.text(round(x + 17, 1), 162, label, 14, "strong")
            x += width(label, "strong", 14) + 40
        if not repo["languages"]:
            c.text(32, 162, "No language detected", 14, fill=T["muted"])
        url = repo["url"].replace("https://", "")
        c.text(32, 190, url + "  →", fit(url + "  →", "body", 13, 836), fill=T["accent"])
        c.close()
        c.save(slug)
        made.append((slug, repo))
    keep = {slug for slug, _ in made}
    for old in CARDS.glob("repo-*.svg"):  # only generated cards are ever removed
        if old.name not in keep:
            old.unlink()
    return made


def graph(data):
    c = Card(W, 240, "GitHub contribution graph")
    total = data.get("total_contributions")
    heading(c, "Contribution Graph", 2.4, plural(total, "contribution") + " in the last year" if data["days"] else "")
    if not data["days"]:
        waiting(c, 135)
        c.save("graph.svg")
        return
    days = sorted(data["days"], key=lambda d: d["date"])
    first = dt.date.fromisoformat(days[0]["date"])
    origin = first - dt.timedelta(days=(first.weekday() + 1) % 7)  # Sunday of the first week
    weeks = (dt.date.fromisoformat(days[-1]["date"]) - origin).days // 7 + 1
    step = min(15.2, 806 / weeks)
    size, left = step - 3, 62
    for row, label in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        c.text(32, round(92 + row * step + size - 2, 1), label, 10, fill=T["muted"])
    opacity = [0, .3, .52, .75, 1]
    seen, last_x = set(), -100
    for d in days:
        date = dt.date.fromisoformat(d["date"])
        week, row = divmod((date - origin).days, 7)
        x, y = left + week * step, 92 + row * step
        if date.strftime("%Y-%m") not in seen and date.day <= 7 and x - last_x > 30:
            c.text(round(x, 1), 80, f"{date:%b}", 11, fill=T["muted"])
            seen.add(date.strftime("%Y-%m"))
            last_x = x
        fill, alpha = (T["accent"], opacity[d["level"]]) if d["level"] else (T["border"], .65)
        c.add(f'<g {anim("fade", 2.5 + week * .025 + row * .03)}><rect x="{x:.1f}" y="{y:.1f}" width="{size:.1f}" height="{size:.1f}" rx="2.5" '
              f'fill="{fill}" fill-opacity="{alpha}"/></g>')
    c.text(724, 220, "Less", 11, fill=T["muted"], anchor="end")
    for i in range(5):
        fill, alpha = (T["accent"], opacity[i]) if i else (T["border"], .65)
        c.add(f'<rect x="{732 + i * 17}" y="210" width="12" height="12" rx="2.5" fill="{fill}" fill-opacity="{alpha}"/>')
    c.text(822, 220, "More", 11, fill=T["muted"])
    if not STATIC:  # SMIL scan line
        c.add(f'<g class="motion"><rect x="{left}" y="90" width="2" height="{7 * step:.0f}" fill="{T["accent"]}" opacity="0">'
              f'<animate attributeName="x" values="{left};{left + weeks * step:.0f}" begin="4.5s" dur="6s" repeatCount="indefinite"/>'
              f'<animate attributeName="opacity" values="0;.55;0" begin="4.5s" dur="6s" repeatCount="indefinite"/></rect></g>')
    c.save("graph.svg")


def readme_block(repos):
    user = CONFIG["username"]
    portfolio = esc(CONFIG["portfolio_url"])
    profile = f"https://github.com/{user}"

    def img(name, alt, w="100%"):
        return f'<img src="./cards/{name}" width="{w}" alt="{esc(clean(alt))}">'

    lines = [
        START,
        "<!-- Generated by generate_cards.py. Edit outside these markers only. -->",
        f'<p align="center">{img("hero.svg", CONFIG["name"] + " - " + CONFIG["intro"])}</p>',
        '<p align="center">'
        f'<a href="{portfolio}">{img("tile-portfolio.svg", "Portfolio website", "32.5%")}</a> '
        f'<a href="{profile}?tab=repositories">{img("tile-projects.svg", "GitHub projects", "32.5%")}</a> '
        f'<a href="#tech-stack">{img("tile-stack.svg", "Tech stack", "32.5%")}</a></p>',
        '<a name="tech-stack"></a>',
        f'<p align="center">{img("stack.svg", "Skills: " + ", ".join(CONFIG["skills"]))}</p>',
        f'<p align="center"><a href="{profile}">{img("stats.svg", "GitHub contribution statistics")}</a></p>',
    ]
    for slug, repo in repos:
        lines.append(f'<p align="center"><a href="{esc(repo["url"])}">{img(slug, "Repository " + repo["name"])}</a></p>')
    lines += [
        f'<p align="center"><a href="{profile}">{img("graph.svg", "GitHub contribution graph")}</a></p>',
        f'<p align="center"><a href="{portfolio}">Portfolio</a> · <a href="{profile}">GitHub</a></p>',
        END,
    ]
    return "\n".join(lines)


def update_readme(path, block):
    """Replace only the marked block. Existing README content is always preserved."""
    old = path.read_text(encoding="utf-8") if path.exists() else ""
    if old.count(START) == 1 and old.count(END) == 1 and old.index(START) < old.index(END):
        new = old[:old.index(START)] + block + old[old.index(END) + len(END):]
    elif START in old or END in old:
        sys.exit("README markers are damaged; fix or remove them. README was not changed.")
    else:
        if old:
            backup = path.with_name("README.backup.md")
            if not backup.exists():
                backup.write_text(old, encoding="utf-8")
        new = block + "\n" + (f"\n{old}" if old else "")
    path.write_text(new, encoding="utf-8")


def main():
    CARDS.mkdir(exist_ok=True)
    data_path = Path(os.environ.get("DATA_FILE", ROOT / "data" / "contributions.json"))
    data = json.loads(data_path.read_text(encoding="utf-8"))
    hero()
    tiles()
    stack()
    stats(data)
    repos = repo_cards(data.get("repositories", []))
    graph(data)
    update_readme(ROOT / os.environ.get("README_FILE", "README.md"), readme_block(repos))
    print(f"Generated cards ({'static' if STATIC else 'animated'}), {len(repos)} repository card(s).")


if __name__ == "__main__":
    main()
