"""Builds the README SVG assets. The dynamic parts (level, skill years, post count)
follow the first day of the current month, so the files change at most once a month."""
import datetime as dt
import math
import pathlib
import sys
import textwrap
from xml.sax.saxutils import escape

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from update_posts import fetch_all  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parents[2] / "assets"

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

# Career dates as published on shrikrishnan.me; None = still ongoing.
JOBS = {
    "wipro": ("2019-09-09", "2023-06-29"),
    "hapag": ("2023-08-16", "2025-05-22"),
    "aspire": ("2025-06-06", "2025-07-25"),
    "bmw": ("2025-07-28", None),
}

# Skill -> jobs whose stack on the portfolio lists it.
SKILLS = [
    ("Java", ["wipro", "hapag", "aspire", "bmw"]),
    ("Spring Boot", ["wipro", "hapag", "aspire", "bmw"]),
    ("PostgreSQL", ["hapag", "aspire", "bmw"]),
    ("Kafka", ["hapag"]),
    ("AWS", ["aspire", "bmw"]),
    ("Angular", ["aspire", "bmw"]),
    ("Quarkus", ["bmw"]),
    ("Terraform", ["bmw"]),
]
SKILL_SLOTS = 8

ACHIEVEMENTS = [
    ("Cold Start Slayer", "80%+ faster startup after moving a Spring Jersey platform to Quarkus", "bolt"),
    ("Release Wizard", "90% less release effort with shared GitHub Actions workflows", "package"),
    ("Zero-Downtime Mover", "578M records from DB2 to PostgreSQL through Kafka", "database"),
    ("Agent Forger", "8+ AI developer agents built on GitHub Copilot", "robot"),
    ("Gatekeeper", "100+ code quality and security findings resolved", "shield"),
    ("Crowd Control", "10,000+ concurrent users served at 99.9% uptime", "users"),
]
WORDSMITH_GOAL = 10

ICONS = {
    "bolt": "M13 2 4 14h7l-1 8 9-12h-7z",
    "package": "M12 2 3 7v10l9 5 9-5V7z M3 7l9 5 9-5 M12 12v10",
    "database": "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3z M4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6 M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6",
    "robot": "M7 8h10a3 3 0 0 1 3 3v6a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3v-6a3 3 0 0 1 3-3z M12 8V4 M9 13v1 M15 13v1 M9 17h6",
    "shield": "M12 3 4 6v6c0 5 3.5 8 8 10 4.5-2 8-5 8-10V6z M8.5 12l2.5 2.5L16 9.5",
    "users": "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7z M2 20c0-3.3 3.1-6 7-6s7 2.7 7 6 M17 4.2a3.5 3.5 0 0 1 0 6.6 M18 14.3c2.3.6 4 2.5 4 4.7",
    "lock": "M6 11h12v9H6z M8.5 11V8a3.5 3.5 0 0 1 7 0v3",
    "pen": "M4 20l4-1 11-11-3-3L5 16z M14 6l3 3",
}


def motion_off(rules):
    return "@media (prefers-reduced-motion: reduce) { " + rules + " }"


def luminance(hex_color):
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def brand(color, t):
    # Near-black brand colours vanish on the dark theme.
    if t["mode"] == "dark":
        if color == "#1904DA":
            return "#6b63ff"
        if luminance(color) < 0.15:
            return "#c9c5bc"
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


# ------------------------------------------------------------ experience
def diff_ymd(start, end):
    years, months, days = end.year - start.year, end.month - start.month, end.day - start.day
    if days < 0:
        months -= 1
        days += (end.replace(day=1) - dt.timedelta(days=1)).day
    if months < 0:
        years -= 1
        months += 12
    return years, months, days


def experience(job_keys, snapshot):
    """Same algorithm as the portfolio: sum each job, carry 30 days into a month."""
    y = m = d = 0
    for key in job_keys:
        start, end = JOBS[key]
        a, b, c = diff_ymd(dt.date.fromisoformat(start), dt.date.fromisoformat(end) if end else snapshot)
        y, m, d = y + a, m + b, d + c
    while d >= 30:
        m, d = m + 1, d - 30
    while m >= 12:
        y, m = y + 1, m - 12
    return y, m, d


# ---------------------------------------------------------------- banner
def banner(t, ctx):
    W, H = 960, 320
    px, py, pw, ph = 504, 44, 408, 232
    tx = px + 24

    lines = [  # (y, text, delay, seconds, kind)
        (114, "$ whoami", 0.5, 0.5, "cmd"),
        (136, "shrikrishnan, senior java backend dev", 1.1, 1.0, "out"),
        (170, "$ stack --current", 2.3, 0.7, "cmd"),
        (192, "java 21 · quarkus · spring boot", 3.0, 0.9, "out"),
        (212, "postgresql · aws · terraform", 3.9, 0.8, "out"),
        (246, "> press start", 4.9, 0.9, "cmd"),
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
    s = svg_open(W, H, "Shrikrishnan Balakrishnan",
                 "Senior Java backend developer in Chennai. Quarkus, Spring Boot, AWS, Terraform and AI agents.")
    s += f'  <defs>\n{dots_def(t)}    <clipPath id="panel"><rect x="{px + 1}" y="{py + 40}" width="{pw - 2}" height="{ph - 41}"/></clipPath>\n    <style>{css}    </style>\n  </defs>\n'
    s += frame(W, H, t)

    s += f'  <g class="fade" style="animation-delay:.05s"><rect x="48" y="56" width="36" height="3" fill="{t["accent"]}"/></g>\n'
    s += (f'  <text class="mono fade" style="animation-delay:.1s" x="48" y="90" font-size="13" letter-spacing="2" '
          f'fill="{t["accent"]}">SENIOR JAVA BACKEND DEVELOPER · CHENNAI</text>\n')
    s += (f'  <text class="serif fade" style="animation-delay:.25s" x="46" y="152" font-size="60" fill="{t["ink"]}">Shrikrishnan</text>\n'
          f'  <text class="serif fade" style="animation-delay:.4s" x="46" y="212" font-size="60" fill="{t["ink"]}">Balakrishnan</text>\n')
    s += (f'  <text class="sans fade" style="animation-delay:.6s" x="48" y="254" font-size="16" fill="{t["muted"]}">'
          f'<tspan x="48">I own backend services end to end, from Quarkus</tspan>'
          f'<tspan x="48" dy="23">and Terraform to the agents that ship them.</tspan></text>\n')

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
    y, m, d = ctx["xp"]
    level = y
    frac = min(1.0, (m * 30 + d) / 365)
    pct = round(frac * 100)
    bar_x, bar_w = 232, 340
    off = motion_off(".grow, .fade { animation: none; }")
    css = f"""{FONTS}
      .grow {{ transform-box: fill-box; transform-origin: left center; animation: grow 1.4s ease-out .4s both; }}
      @keyframes grow {{ from {{ transform: scaleX(0); }} }}
      .fade {{ animation: fade .8s ease-out both; }}
      @keyframes fade {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
      {off}
"""
    s = svg_open(W, H, "Player card", f"Level {level}: {y} years {m} months of experience, {pct}% of the way to level {level + 1}.")
    s += f'  <defs>\n{dots_def(t)}    <style>{css}    </style>\n  </defs>\n'
    s += frame(W, H, t)

    s += f'  <polygon points="{hexagon(104, 110, 66)}" fill="{t["panel"]}" stroke="{t["accent"]}" stroke-width="3" stroke-linejoin="round"/>\n'
    s += f'  <polygon points="{hexagon(104, 110, 56)}" fill="none" stroke="{t["rule"]}" stroke-linejoin="round"/>\n'
    s += f'  <text class="mono" x="104" y="88" text-anchor="middle" font-size="12" letter-spacing="3" fill="{t["muted"]}">LVL</text>\n'
    s += f'  <text class="serif" x="104" y="140" text-anchor="middle" font-size="58" fill="{t["accent"]}">{level}</text>\n'

    s += f'  <text class="mono" x="200" y="62" font-size="12" letter-spacing="2" fill="{t["accent"]}">PLAYER 1 · CHARACTER SHEET</text>\n'
    s += f'  <text class="serif" x="200" y="104" font-size="34" fill="{t["ink"]}">Shrikrishnan Balakrishnan</text>\n'
    s += f'  <text class="sans" x="200" y="130" font-size="15" fill="{t["muted"]}">Senior Software Development Engineer</text>\n'
    s += f'  <text class="mono" x="200" y="164" font-size="12" fill="{t["accent"]}">XP</text>\n'
    s += f'  <rect x="{bar_x}" y="153" width="{bar_w}" height="14" rx="7" fill="{t["panel"]}" stroke="{t["rule"]}"/>\n'
    if frac > 0:
        s += f'  <rect class="grow" x="{bar_x}" y="153" width="{max(14, bar_w * frac):.0f}" height="14" rx="7" fill="{t["accent"]}"/>\n'
    s += (f'  <text class="mono" x="200" y="192" font-size="12" fill="{t["muted"]}">{y}y {m}m of experience · '
          f'{pct}% to LVL {level + 1}</text>\n')

    px, py, pw, ph = 664, 24, 248, 172
    s += f'  <rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="12" fill="{t["panel"]}" stroke="{t["rule"]}"/>\n'
    rows = [("CLASS", "Java Backend Engineer"), ("GUILD", "BMW TechWorks India"),
            ("MAIN WEAPON", "Java 21 + Quarkus"), ("COMPANION", "GitHub Copilot agents")]
    for i, (label, value) in enumerate(rows):
        ry = py + 30 + i * 38
        s += f'  <text class="mono" x="{px + 20}" y="{ry}" font-size="10.5" letter-spacing="1.5" fill="{t["muted"]}">{label}</text>\n'
        s += f'  <text class="sans" x="{px + 20}" y="{ry + 17}" font-size="14.5" fill="{t["ink"]}">{escape(value)}</text>\n'
    return s + '</svg>\n'


# ---------------------------------------------------------------- skills
def skills(t, ctx):
    W, rowh, top = 960, 44, 22
    rows = (len(SKILLS) + 1) // 2
    H = top + rows * rowh + 40
    off = motion_off(".slot { animation: none; }")
    css = f"""{FONTS}
      .slot {{ animation: pop .45s ease-out both; }}
      @keyframes pop {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
      {off}
"""
    s = svg_open(W, H, "Skill tree", "Years of hands-on use: " + ", ".join(
        f"{n} {ctx['skill_years'][n]:.1f}" for n, _ in SKILLS) + ".")
    s += f'  <defs>\n{dots_def(t)}    <style>{css}    </style>\n  </defs>\n'
    s += frame(W, H, t)
    slot_w, gap = 24, 4
    for i, (name, _) in enumerate(SKILLS):
        col, row = i // rows, i % rows
        x0, y0 = 32 + col * 452, top + row * rowh
        years = ctx["skill_years"][name]
        s += f'  <text class="sans" x="{x0}" y="{y0 + 24}" font-size="15" fill="{t["ink"]}">{escape(name)}</text>\n'
        for k in range(SKILL_SLOTS):
            sx = x0 + 132 + k * (slot_w + gap)
            amount = max(0.0, min(1.0, years - k))
            s += f'  <g class="slot" style="animation-delay:{(row + k) * 0.06:.2f}s">'
            s += f'<rect x="{sx}" y="{y0 + 11}" width="{slot_w}" height="14" rx="3" fill="{t["panel"]}" stroke="{t["rule"]}"/>'
            if amount > 0:
                s += f'<rect x="{sx}" y="{y0 + 11}" width="{max(3, slot_w * amount):.1f}" height="14" rx="3" fill="{t["accent"]}"/>'
            s += '</g>\n'
        s += (f'  <text class="mono" x="{x0 + 132 + SKILL_SLOTS * (slot_w + gap) + 8}" y="{y0 + 23}" font-size="12.5" '
              f'fill="{t["muted"]}">{years:.1f} yrs</text>\n')
    s += (f'  <text class="mono" x="32" y="{H - 16}" font-size="11" fill="{t["muted"]}">'
          f'1 slot = 1 year of hands-on use, counted from the jobs in my résumé</text>\n')
    return s + '</svg>\n'


# ---------------------------------------------------------- achievements
def achievements(t, ctx):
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
    s = svg_open(W, H, "Achievements", "Unlocked: " + "; ".join(f"{a} ({d})" for a, d, _ in ACHIEVEMENTS)
                 + f". Next: Wordsmith, {shown} of {WORDSMITH_GOAL} blog posts published.")
    s += f'  <defs><style>{css}  </style></defs>\n'
    for i, (title, desc, ic) in enumerate(ACHIEVEMENTS):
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


# ----------------------------------------------------------------- stack
STACK = [
    ("Backend", [("Java", "#ED8B00"), ("Quarkus", "#4695EB"), ("Spring Boot", "#6DB33F"), ("Hibernate", "#59666C"),
                 ("Kafka", "#231F20"), ("Python", "#3776AB"), ("Bash", "#4EAA25")]),
    ("Data", [("PostgreSQL", "#336791"), ("Flyway", "#CC0200"), ("Redis", "#DC382D"), ("MySQL", "#00758F"),
              ("IBM DB2", "#054ADA")]),
    ("Cloud & delivery", [("AWS", "#FF9900"), ("Terraform", "#7B42BC"), ("Docker", "#2496ED"), ("Kubernetes", "#326CE5"),
                          ("GitHub Actions", "#2088FF"), ("Argo CD", "#EF7B4D")]),
    ("Quality & observability", [("SonarQube", "#4E9BCD"), ("Grafana", "#F46800"), ("Prometheus", "#E6522C"),
                                 ("Trivy", "#1904DA")]),
    ("Front end", [("TypeScript", "#3178C6"), ("Angular", "#DD0031")]),
    ("AI-assisted engineering", [("GitHub Copilot", "#8957E5"), ("Custom agents", "#B4431C"), ("Skills", "#B4431C"),
                                 ("MCP servers", "#5B5B5B")]),
    ("Tools", [("Git", "#F05032"), ("GitHub", "#181717"), ("Maven", "#C71A36"), ("Jira", "#0052CC"),
               ("Bitbucket", "#0052CC")]),
]


def stack(t, ctx):
    W, rowh, x0, xmax = 960, 50, 232, 932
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
    s = svg_open(W, H, "Inventory", "Tools and technologies: " + names + ".")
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


BUILDERS = (("banner", banner), ("player", player), ("achievements", achievements), ("skills", skills),
            ("stack", stack))


def main():
    today = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.datetime.now(dt.timezone.utc).date()
    snapshot = today.replace(day=1)
    ctx = {
        "xp": experience(list(JOBS), snapshot),
        "skill_years": {},
        "posts": len(fetch_all()),
    }
    for name, jobs in SKILLS:
        y, m, d = experience(jobs, snapshot)
        ctx["skill_years"][name] = round(y + m / 12 + d / 365, 1)
    OUT.mkdir(parents=True, exist_ok=True)
    for theme, t in THEMES.items():
        for label, fn in BUILDERS:
            (OUT / f"{label}-{theme}.svg").write_text(fn(t, ctx), encoding="utf-8", newline="\n")
    print("snapshot", snapshot, "xp", ctx["xp"], "posts", ctx["posts"], "skills", ctx["skill_years"])


if __name__ == "__main__":
    main()
