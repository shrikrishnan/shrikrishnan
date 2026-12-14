"""Builds the README SVG assets from public data: GitHub repos, LeetCode and the blog feed.
Level and XP follow the first day of the current month, so the files change at most monthly
(plus whenever the public numbers change). Public numbers are cached in data/stats.json."""
import datetime as dt
import json
import math
import os
import pathlib
import sys
import textwrap
import urllib.request
from xml.sax.saxutils import escape

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from update_posts import fetch_all  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "assets"
STATS_FILE = ROOT / "data" / "stats.json"

GITHUB_USER = "shrikrishnan"
LEETCODE_USER = "shrikrishnan_balakrishnan"
JOINED_GITHUB = dt.date(2016, 3, 19)
WORDSMITH_GOAL = 10

THEMES = {
    "light": dict(paper="#f6f3ee", ink="#1d1b18", muted="#6b655c", rule="#d9d3c8",
                  accent="#b4431c", panel="#efeae2", dot="#1d1b18", dota="0.1", mode="light"),
    "dark": dict(paper="#151412", ink="#e8e3da", muted="#a39d92", rule="#34312c",
                 accent="#e9a07a", panel="#1c1a17", dot="#e8e3da", dota="0.07", mode="dark"),
}

FONTS = """
      .serif { font-family: "Iowan Old Style", "Palatino Linotype", Palatino, "Book Antiqua", Georgia, serif; }
      .sans { font-family: system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; }
      .mono { font-family: ui-monospace, "Cascadia Code", "SF Mono", Consolas, "Liberation Mono", monospace; }
"""

ICONS = {
    "globe": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M3 12h18 M12 3c2.5 2.5 3.8 5.5 3.8 9s-1.3 6.5-3.8 9c-2.5-2.5-3.8-5.5-3.8-9S9.5 5.5 12 3z",
    "book": "M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z M4 19V5 M8 7h7",
    "target": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M12 12h.01",
    "robot": "M7 8h10a3 3 0 0 1 3 3v6a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3v-6a3 3 0 0 1 3-3z M12 8V4 M9 13v1 M15 13v1 M9 17h6",
    "bolt": "M13 2 4 14h7l-1 8 9-12h-7z",
    "gamepad": "M6 11h4 M8 9v4 M15 12h.01 M18 10h.01 M17.3 5H6.7a4 4 0 0 0-3.9 3.2L1.5 16a3 3 0 0 0 5.3 2.2L8 17h8l1.2 1.2a3 3 0 0 0 5.3-2.2l-1.3-7.8A4 4 0 0 0 17.3 5z",
    "pen": "M4 20l4-1 11-11-3-3L5 16z M14 6l3 3",
}

LANGUAGE_COLORS = {
    "Java": "#b07219", "JavaScript": "#f1e05a", "TypeScript": "#3178c6", "Python": "#3572A5", "HTML": "#e34c26",
    "CSS": "#563d7c", "Astro": "#ff5a03", "C++": "#f34b7d", "Go": "#00ADD8", "Shell": "#89e051",
}

STACK = [
    ("Languages", [("Java", "#ED8B00"), ("JavaScript", "#F7DF1E"), ("TypeScript", "#3178C6"), ("Python", "#3776AB"),
                   ("HTML & CSS", "#E34F26")]),
    ("Backend", [("Spring Boot", "#6DB33F"), ("Quarkus", "#4695EB"), ("PostgreSQL", "#336791"), ("REST APIs", "#B4431C")]),
    ("Web", [("Astro", "#FF5D01"), ("Node.js", "#5FA04E"), ("GitHub Pages", "#181717")]),
    ("Tools", [("Git", "#F05032"), ("GitHub Actions", "#2088FF"), ("Docker", "#2496ED"), ("VS Code", "#007ACC"),
               ("GitHub Copilot", "#8957E5")]),
]


def motion_off(rules):
    return "@media (prefers-reduced-motion: reduce) { " + rules + " }"


def luminance(hex_color):
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def brand(color, t):
    """Keep brand dots readable: near-black on the dark theme, near-white on the light one."""
    lum = luminance(color)
    if t["mode"] == "dark" and lum < 0.15:
        return "#c9c5bc"
    if t["mode"] == "light" and lum > 0.75:
        r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
        return "#%02x%02x%02x" % (int(r * 0.8), int(g * 0.8), int(b * 0.8))
    return color


def svg_open(w, h, title, desc):
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-labelledby="t d">\n'
            f'  <title id="t">{escape(title)}</title>\n  <desc id="d">{escape(desc)}</desc>\n')


def frame(w, h, t):
    return (f'  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14" fill="{t["paper"]}" stroke="{t["rule"]}"/>\n'
            f'  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14" fill="url(#dots)"/>\n')


def dots_def(t):
    return (f'    <pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse">\n'
            f'      <circle cx="1" cy="1" r="1" fill="{t["dot"]}" fill-opacity="{t["dota"]}"/>\n    </pattern>\n')


def icon(name, x, y, size, color, width=1.8):
    scale = size / 24
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({scale:.3f})" fill="none" stroke="{color}" '
            f'stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"><path d="{ICONS[name]}"/></g>')


# ----------------------------------------------------------- public data
def http_json(url, headers=None, data=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "profile-readme-updater", **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


def fetch_leetcode():
    query = ("query u($u:String!){ matchedUser(username:$u){ submitStats{ acSubmissionNum{ difficulty count } } } }")
    body = json.dumps({"query": query, "variables": {"u": LEETCODE_USER}}).encode()
    result = http_json("https://leetcode.com/graphql", {"Content-Type": "application/json", "Referer": "https://leetcode.com"}, body)
    counts = {item["difficulty"]: item["count"] for item in result["data"]["matchedUser"]["submitStats"]["acSubmissionNum"]}
    return {"easy": counts["Easy"], "medium": counts["Medium"], "hard": counts["Hard"], "total": counts["All"]}


def fetch_languages():
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    repos = http_json(f"https://api.github.com/users/{GITHUB_USER}/repos?per_page=100&type=owner", headers)
    totals = {}
    for repo in repos:
        if repo["fork"] or repo["archived"] or repo["name"] == GITHUB_USER:
            continue
        for language, size in http_json(repo["languages_url"], headers).items():
            totals[language] = totals.get(language, 0) + size
    if not totals:
        raise ValueError("no languages found")
    return dict(sorted(totals.items()))


def load_stats():
    stats = {"leetcode": {"easy": 0, "medium": 0, "hard": 0, "total": 0}, "languages": {}}
    if STATS_FILE.exists():
        stats.update(json.loads(STATS_FILE.read_text(encoding="utf-8")))
    for key, fetch in (("leetcode", fetch_leetcode), ("languages", fetch_languages)):
        try:
            stats[key] = fetch()
        except Exception as error:  # keep the cached numbers if a service is down or rate limited
            print(f"{key}: refresh skipped ({error})")
    STATS_FILE.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(stats, indent=2, sort_keys=True) + "\n"
    if not STATS_FILE.exists() or STATS_FILE.read_text(encoding="utf-8") != text:
        STATS_FILE.write_text(text, encoding="utf-8", newline="\n")
    return stats


def diff_ymd(start, end):
    years, months, days = end.year - start.year, end.month - start.month, end.day - start.day
    if days < 0:
        months -= 1
        days += (end.replace(day=1) - dt.timedelta(days=1)).day
    if months < 0:
        years -= 1
        months += 12
    return years, months, days


# ---------------------------------------------------------------- banner
def banner(t, ctx):
    W, H = 960, 320
    px, py, pw, ph = 504, 44, 408, 232
    tx = px + 24

    lines = [  # (y, text, delay, seconds, kind)
        (114, "$ whoami", 0.5, 0.5, "cmd"),
        (136, "shrikrishnan, java developer, chennai", 1.1, 1.0, "out"),
        (170, "$ ls side-projects", 2.3, 0.8, "cmd"),
        (192, "portfolio · blog · wedding countdown", 3.1, 1.0, "out"),
        (212, "leetcode · this self-updating readme", 4.1, 1.0, "out"),
        (246, "> press start", 5.2, 0.9, "cmd"),
    ]
    off = motion_off(".fade, .cursor { animation: none; } .cover { display: none; }")
    css = f"""{FONTS}
      .fade {{ animation: fade .9s ease-out both; }}
      @keyframes fade {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: none; }} }}
      .cover {{ fill: {t["panel"]}; transform-box: fill-box; transform-origin: left center; animation: type var(--d) steps(var(--n), end) var(--s) both; }}
      @keyframes type {{ to {{ transform: translateX(101%); }} }}
      .cursor {{ animation: blink 1.1s steps(1) infinite; }}
      @keyframes blink {{ 50% {{ opacity: 0; }} }}
      {off}
"""
    s = svg_open(W, H, "Shrikrishnan Balakrishnan", "Java developer in Chennai who builds side projects, a blog and small tools.")
    s += f'  <defs>\n{dots_def(t)}    <clipPath id="panel"><rect x="{px + 1}" y="{py + 40}" width="{pw - 2}" height="{ph - 41}"/></clipPath>\n    <style>{css}    </style>\n  </defs>\n'
    s += frame(W, H, t)

    s += f'  <g class="fade" style="animation-delay:.05s"><rect x="48" y="56" width="36" height="3" fill="{t["accent"]}"/></g>\n'
    s += (f'  <text class="mono fade" style="animation-delay:.1s" x="48" y="90" font-size="13" letter-spacing="2" '
          f'fill="{t["accent"]}">JAVA DEVELOPER · CHENNAI</text>\n')
    s += (f'  <text class="serif fade" style="animation-delay:.25s" x="46" y="152" font-size="60" fill="{t["ink"]}">Shrikrishnan</text>\n'
          f'  <text class="serif fade" style="animation-delay:.4s" x="46" y="212" font-size="60" fill="{t["ink"]}">Balakrishnan</text>\n')
    s += (f'  <text class="sans fade" style="animation-delay:.6s" x="48" y="254" font-size="16" fill="{t["muted"]}">'
          f'<tspan x="48">I build small, useful things on the side:</tspan>'
          f'<tspan x="48" dy="23">sites, a blog, tools and a bit of automation.</tspan></text>\n')

    s += f'  <rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="12" fill="{t["panel"]}" stroke="{t["rule"]}"/>\n'
    for i in range(3):
        s += f'  <circle cx="{px + 22 + i * 18}" cy="{py + 20}" r="5" fill="{t["rule"]}"/>\n'
    s += f'  <circle cx="{px + 22}" cy="{py + 20}" r="5" fill="{t["accent"]}"/>\n'
    s += f'  <line x1="{px}" y1="{py + 40}" x2="{px + pw}" y2="{py + 40}" stroke="{t["rule"]}"/>\n'

    s += '  <g clip-path="url(#panel)">\n'
    for y, text, delay, dur, kind in lines:
        if kind == "cmd":
            body = f'<tspan fill="{t["accent"]}">{escape(text[0])}</tspan>{escape(text[1:])}'
            color = t["muted"]
        else:
            body = escape(text)
            color = t["ink"]
        s += f'    <text class="mono" x="{tx}" y="{y}" font-size="13" fill="{color}" xml:space="preserve">{body}</text>\n'
        n = len(text)
        s += (f'    <rect class="cover" x="{tx - 2}" y="{y - 15}" width="{n * 8.2 + 10:.0f}" height="21" '
              f'style="--s:{delay}s;--d:{dur}s;--n:{n}"/>\n')
    last_y, last_text, last_delay, last_dur, _ = lines[-1]
    cx = tx + len(last_text) * 7.9 + 4
    s += (f'    <rect class="cursor" x="{cx:.0f}" y="{last_y - 12}" width="8" height="15" fill="{t["accent"]}" '
          f'style="animation-delay:{last_delay + last_dur:.1f}s"/>\n')
    s += '  </g>\n</svg>\n'
    return s


# ---------------------------------------------------------------- player
def hexagon(cx, cy, r):
    return " ".join(f"{cx + r * math.cos(math.radians(60 * i - 90)):.1f},{cy + r * math.sin(math.radians(60 * i - 90)):.1f}"
                    for i in range(6))


def player(t, ctx):
    W, H = 960, 220
    y, m, d = ctx["github_age"]
    level = y
    frac = min(1.0, (m * 30 + d) / 365)
    pct = round(frac * 100)
    bar_x, bar_w = 232, 340
    off = motion_off(".grow, .fade { animation: none; }")
    css = f"""{FONTS}
      .grow {{ transform-box: fill-box; transform-origin: left center; animation: grow 1.4s ease-out .4s both; }}
      @keyframes grow {{ from {{ transform: scaleX(0); }} }}
      {off}
"""
    s = svg_open(W, H, "Player card", f"Level {level}: on GitHub for {y} years {m} months, {pct}% of the way to level {level + 1}.")
    s += f'  <defs>\n{dots_def(t)}    <style>{css}    </style>\n  </defs>\n'
    s += frame(W, H, t)

    s += f'  <polygon points="{hexagon(104, 110, 66)}" fill="{t["panel"]}" stroke="{t["accent"]}" stroke-width="3" stroke-linejoin="round"/>\n'
    s += f'  <polygon points="{hexagon(104, 110, 56)}" fill="none" stroke="{t["rule"]}" stroke-linejoin="round"/>\n'
    s += f'  <text class="mono" x="104" y="88" text-anchor="middle" font-size="12" letter-spacing="3" fill="{t["muted"]}">LVL</text>\n'
    s += f'  <text class="serif" x="104" y="140" text-anchor="middle" font-size="{58 if level < 10 else 48}" fill="{t["accent"]}">{level}</text>\n'

    s += f'  <text class="mono" x="200" y="62" font-size="12" letter-spacing="2" fill="{t["accent"]}">PLAYER 1 · CHARACTER SHEET</text>\n'
    s += f'  <text class="serif" x="200" y="104" font-size="34" fill="{t["ink"]}">Shrikrishnan Balakrishnan</text>\n'
    s += f'  <text class="sans" x="200" y="130" font-size="15" fill="{t["muted"]}">Java developer. Builds things on the side.</text>\n'
    s += f'  <text class="mono" x="200" y="164" font-size="12" fill="{t["accent"]}">XP</text>\n'
    s += f'  <rect x="{bar_x}" y="153" width="{bar_w}" height="14" rx="7" fill="{t["panel"]}" stroke="{t["rule"]}"/>\n'
    if frac > 0:
        s += f'  <rect class="grow" x="{bar_x}" y="153" width="{max(14, bar_w * frac):.0f}" height="14" rx="7" fill="{t["accent"]}"/>\n'
    s += (f'  <text class="mono" x="200" y="192" font-size="12" fill="{t["muted"]}">GitHub since '
          f'{JOINED_GITHUB.strftime("%b %Y")} · {y}y {m}m · {pct}% to LVL {level + 1}</text>\n')

    px, py, pw, ph = 664, 16, 248, 188
    s += f'  <rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="12" fill="{t["panel"]}" stroke="{t["rule"]}"/>\n'
    rows = [("CLASS", "Java Developer"), ("ZONE", "Chennai, India"), ("MAIN WEAPON", "Java"),
            ("SIDE WEAPON", "JavaScript + Astro"), ("COMPANION", "GitHub Copilot")]
    for i, (label, value) in enumerate(rows):
        ry = py + 26 + i * 34
        s += f'  <text class="mono" x="{px + 20}" y="{ry}" font-size="10" letter-spacing="1.5" fill="{t["muted"]}">{label}</text>\n'
        s += f'  <text class="sans" x="{px + 20}" y="{ry + 15}" font-size="14" fill="{t["ink"]}">{escape(value)}</text>\n'
    return s + '</svg>\n'


# ---------------------------------------------------------- achievements
def achievements(t, ctx):
    lc = ctx["stats"]["leetcode"]
    items = [
        ("Site Shipper", "Built and launched my own portfolio, shrikrishnan.me", "globe"),
        ("Blogger", "Started an engineering blog with Astro", "book"),
        ("Problem Solver", f"{lc['total']} LeetCode problems solved, {lc['hard']} of them Hard", "target"),
        ("Automator", "This profile updates itself with GitHub Actions", "robot"),
        ("Vanilla Builder", "Built a wedding countdown timer in plain JavaScript", "bolt"),
        ("Game Maker", "Turned my resume into a playable page", "gamepad"),
    ]
    W, gap, ch = 960, 20, 112
    cw = (W - gap * 2) / 3
    posts = ctx["posts"]
    shown = min(posts, WORDSMITH_GOAL)
    locked_y = 2 * ch + gap * 2
    H = locked_y + 72
    off = motion_off(".card { animation: none; } .fill { animation: none; }")
    css = f"""{FONTS}
      .card {{ animation: rise .7s ease-out both; }}
      @keyframes rise {{ from {{ opacity: 0; transform: translateY(10px); }} to {{ opacity: 1; transform: none; }} }}
      .fill {{ transform-box: fill-box; transform-origin: left center; animation: grow 1.2s ease-out .8s both; }}
      @keyframes grow {{ from {{ transform: scaleX(0); }} }}
      {off}
"""
    s = svg_open(W, H, "Achievements", "Unlocked: " + "; ".join(f"{a} ({d})" for a, d, _ in items)
                 + f". Next: Wordsmith, {shown} of {WORDSMITH_GOAL} blog posts published.")
    s += f'  <defs><style>{css}  </style></defs>\n'
    for i, (title, desc, ic) in enumerate(items):
        col, row = i % 3, i // 3
        x, y = col * (cw + gap), row * (ch + gap)
        cx, cy = 52, ch / 2
        s += f'  <g transform="translate({x:.0f} {y:.0f})"><g class="card" style="animation-delay:{i * 0.1:.1f}s">\n'
        s += f'    <rect x="0.5" y="0.5" width="{cw - 1:.0f}" height="{ch - 1}" rx="12" fill="{t["panel"]}" stroke="{t["rule"]}"/>\n'
        s += f'    <circle cx="{cx}" cy="{cy}" r="29" fill="{t["paper"]}" stroke="{t["accent"]}" stroke-width="2"/>\n'
        s += f'    <circle cx="{cx}" cy="{cy}" r="24" fill="none" stroke="{t["rule"]}"/>\n'
        s += '    ' + icon(ic, cx - 15, cy - 15, 30, t["accent"]) + '\n'
        s += f'    <text class="mono" x="{cw - 18:.0f}" y="24" text-anchor="end" font-size="10" letter-spacing="1.5" fill="{t["accent"]}">UNLOCKED</text>\n'
        s += f'    <text class="serif" x="98" y="48" font-size="18" fill="{t["ink"]}">{escape(title)}</text>\n'
        for j, line in enumerate(textwrap.wrap(desc, 29)[:3]):
            s += f'    <text class="sans" x="98" y="{70 + j * 16}" font-size="12.5" fill="{t["muted"]}">{escape(line)}</text>\n'
        s += '  </g></g>\n'

    s += f'  <g transform="translate(0 {locked_y})"><g class="card" style="animation-delay:.7s">\n'
    s += f'    <rect x="0.5" y="0.5" width="{W - 1}" height="71" rx="12" fill="none" stroke="{t["rule"]}" stroke-dasharray="5 5"/>\n'
    s += f'    <circle cx="52" cy="36" r="24" fill="none" stroke="{t["muted"]}" stroke-width="1.5"/>\n'
    s += '    ' + icon("pen", 40, 24, 24, t["muted"]) + '\n'
    s += f'    <text class="mono" x="98" y="26" font-size="10" letter-spacing="1.5" fill="{t["muted"]}">NEXT ACHIEVEMENT · LOCKED</text>\n'
    s += f'    <text class="serif" x="98" y="52" font-size="19" fill="{t["ink"]}">Wordsmith</text>\n'
    s += f'    <text class="sans" x="200" y="52" font-size="13" fill="{t["muted"]}">Publish {WORDSMITH_GOAL} posts on the blog</text>\n'
    bx, bw = 560, 300
    s += f'    <rect x="{bx}" y="30" width="{bw}" height="12" rx="6" fill="{t["panel"]}" stroke="{t["rule"]}"/>\n'
    if shown:
        s += f'    <rect class="fill" x="{bx}" y="30" width="{max(12, bw * shown / WORDSMITH_GOAL):.0f}" height="12" rx="6" fill="{t["accent"]}"/>\n'
    s += f'    <text class="mono" x="{bx + bw + 16}" y="41" font-size="13" fill="{t["ink"]}">{shown}/{WORDSMITH_GOAL}</text>\n'
    s += '  </g></g>\n'
    return s + '</svg>\n'


# ----------------------------------------------------------------- stats
def stats_card(t, ctx):
    lc, langs = ctx["stats"]["leetcode"], ctx["stats"]["languages"]
    W, H, pw, gap = 960, 262, 468, 24
    off = motion_off(".grow { animation: none; }")
    css = f"""{FONTS}
      .grow {{ transform-box: fill-box; transform-origin: left center; animation: grow 1.2s ease-out .3s both; }}
      @keyframes grow {{ from {{ transform: scaleX(0); }} }}
      {off}
"""
    s = svg_open(W, H, "Stats", f"LeetCode: {lc['total']} solved ({lc['easy']} easy, {lc['medium']} medium, {lc['hard']} hard). "
                 "Languages across my public repositories: " + ", ".join(f"{n} {p}%" for n, p, _ in ctx["language_mix"]) + ".")
    s += f'  <defs><style>{css}  </style><clipPath id="langbar"><rect x="24" y="58" width="420" height="14" rx="7"/></clipPath></defs>\n'

    # LeetCode
    s += f'  <rect x="0.5" y="0.5" width="{pw - 1}" height="{H - 1}" rx="12" fill="{t["panel"]}" stroke="{t["rule"]}"/>\n'
    s += f'  <text class="mono" x="24" y="34" font-size="11.5" letter-spacing="1.5" fill="{t["accent"]}">LEETCODE</text>\n'
    s += f'  <text class="serif" x="24" y="98" font-size="46" fill="{t["ink"]}">{lc["total"]}</text>\n'
    s += f'  <text class="sans" x="{24 + 23 * len(str(lc["total"])) + 12}" y="96" font-size="14" fill="{t["muted"]}">problems solved</text>\n'
    top = max(lc["easy"], lc["medium"], lc["hard"], 1)
    for i, (label, key, color) in enumerate((("Easy", "easy", "#2cbb5d"), ("Medium", "medium", "#ffa116"), ("Hard", "hard", "#ef4743"))):
        ry = 128 + i * 34
        s += f'  <text class="sans" x="24" y="{ry + 12}" font-size="13" fill="{t["ink"]}">{label}</text>\n'
        s += f'  <rect x="96" y="{ry}" width="300" height="14" rx="7" fill="{t["paper"]}" stroke="{t["rule"]}"/>\n'
        s += f'  <rect class="grow" x="96" y="{ry}" width="{max(14, 300 * lc[key] / top):.0f}" height="14" rx="7" fill="{color}"/>\n'
        s += f'  <text class="mono" x="{pw - 24}" y="{ry + 12}" text-anchor="end" font-size="13" fill="{t["ink"]}">{lc[key]}</text>\n'

    # Languages
    ox = pw + gap
    s += f'  <g transform="translate({ox} 0)">\n'
    s += f'    <rect x="0.5" y="0.5" width="{pw - 1}" height="{H - 1}" rx="12" fill="{t["panel"]}" stroke="{t["rule"]}"/>\n'
    s += f'    <text class="mono" x="24" y="34" font-size="11.5" letter-spacing="1.5" fill="{t["accent"]}">LANGUAGES · MY PUBLIC REPOS</text>\n'
    s += f'    <rect x="24" y="58" width="420" height="14" rx="7" fill="{t["paper"]}" stroke="{t["rule"]}"/>\n'
    s += '    <g clip-path="url(#langbar)">\n'
    x = 24.0
    for name, pct, color in ctx["language_mix"]:
        width = 420 * pct / 100
        s += f'      <rect class="grow" x="{x:.1f}" y="58" width="{width:.1f}" height="14" fill="{brand(color, t)}"/>\n'
        x += width
    s += '    </g>\n'
    for i, (name, pct, color) in enumerate(ctx["language_mix"]):
        col, row = i // 4, i % 4
        lx, ly = 24 + col * 214, 112 + row * 34
        s += f'    <circle cx="{lx + 6}" cy="{ly - 4}" r="5.5" fill="{brand(color, t)}"/>\n'
        s += f'    <text class="sans" x="{lx + 20}" y="{ly}" font-size="14" fill="{t["ink"]}">{escape(name)}</text>\n'
        s += f'    <text class="mono" x="{lx + 190}" y="{ly}" text-anchor="end" font-size="13" fill="{t["muted"]}">{pct}%</text>\n'
    s += '  </g>\n'
    return s + '</svg>\n'


# ----------------------------------------------------------------- stack
def stack(t, ctx):
    W, rowh, x0, xmax = 960, 50, 200, 932
    layout, y = [], 14
    for label, items in STACK:
        x, line, rows = x0, 0, []
        for item, color in items:
            pw = len(item) * 7.3 + 40
            if x + pw > xmax:
                x, line = x0, line + 1
            rows.append((item, color, x, line, pw))
            x += pw + 8
        height = (line + 1) * rowh
        layout.append((label, rows, y, height))
        y += height
    H = y + 14
    off = motion_off(".pill { animation: none; }")
    css = f"""{FONTS}
      .pill {{ animation: pop .5s ease-out both; }}
      @keyframes pop {{ from {{ opacity: 0; transform: translateY(6px); }} to {{ opacity: 1; transform: none; }} }}
      {off}
"""
    names = ", ".join(i for _, items in STACK for i, _ in items)
    s = svg_open(W, H, "Inventory", "Tools and technologies I use: " + names + ".")
    s += f'  <defs>\n{dots_def(t)}    <style>{css}    </style>\n  </defs>\n'
    s += frame(W, H, t)
    k = 0
    for n, (label, rows, y0, height) in enumerate(layout):
        if n:
            s += f'  <line x1="28" y1="{y0}" x2="{W - 28}" y2="{y0}" stroke="{t["rule"]}"/>\n'
        s += (f'  <text class="mono" x="28" y="{y0 + 30}" font-size="11.5" letter-spacing="1.2" fill="{t["muted"]}">'
              f'{escape(label.upper())}</text>\n')
        for item, color, x, line, pw in rows:
            py = y0 + line * rowh + 11
            s += (f'  <g transform="translate({x:.0f} {py})"><g class="pill" style="animation-delay:{k * 0.03:.2f}s">'
                  f'<rect x="0.5" y="0.5" width="{pw:.0f}" height="28" rx="14" fill="{t["panel"]}" stroke="{t["rule"]}"/>'
                  f'<circle cx="16" cy="14.5" r="4.5" fill="{brand(color, t)}"/>'
                  f'<text class="sans" x="28" y="19" font-size="13" fill="{t["ink"]}">{escape(item)}</text></g></g>\n')
            k += 1
    return s + '</svg>\n'


BUILDERS = (("banner", banner), ("player", player), ("achievements", achievements), ("stats", stats_card),
            ("stack", stack))


def language_mix(languages, limit=8):
    total = sum(languages.values()) or 1
    ranked = sorted(languages.items(), key=lambda item: -item[1])
    mix = [(name, round(size * 100 / total), LANGUAGE_COLORS.get(name, "#8a8578")) for name, size in ranked[:limit - 1]]
    rest = sum(size for _, size in ranked[limit - 1:])
    if rest:
        mix.append(("Other", round(rest * 100 / total), "#8a8578"))
    return [(name, max(pct, 1), color) for name, pct, color in mix]


def main():
    today = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.datetime.now(dt.timezone.utc).date()
    snapshot = today.replace(day=1)
    stats = load_stats()
    ctx = {
        "github_age": diff_ymd(JOINED_GITHUB, snapshot),
        "stats": stats,
        "language_mix": language_mix(stats["languages"]),
        "posts": len(fetch_all()),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    for theme, t in THEMES.items():
        for label, fn in BUILDERS:
            (OUT / f"{label}-{theme}.svg").write_text(fn(t, ctx), encoding="utf-8", newline="\n")
    print("snapshot", snapshot, "github", ctx["github_age"], "leetcode", stats["leetcode"], "posts", ctx["posts"])
    print("languages", ctx["language_mix"])


if __name__ == "__main__":
    main()
