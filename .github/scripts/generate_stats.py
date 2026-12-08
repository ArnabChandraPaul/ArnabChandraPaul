#!/usr/bin/env python3
"""Generates assets/github-stats.svg (animated, isometric 3D GitHub stats card).

Usage:
  GITHUB_TOKEN=... USERNAME=... python generate_stats.py [out.svg]   # live data
  python generate_stats.py --demo out.svg                            # fake data (design preview)
  python generate_stats.py --placeholder out.svg                     # empty design
Only the Python standard library is used. No third-party image services.
"""
import datetime
import json
import math
import os
import random
import sys
import urllib.request
from xml.sax.saxutils import escape

W, H = 900, 665
FONT = "font-family=\"'Segoe UI','Inter','Helvetica Neue',Arial,sans-serif\""
WEEKS = 30

QUERY = """
query($login:String!){
  user(login:$login){
    followers{totalCount}
    repositories(ownerAffiliations:OWNER,isFork:false,first:100,orderBy:{field:STARGAZERS,direction:DESC}){
      totalCount
      nodes{ stargazerCount languages(first:6,orderBy:{field:SIZE,direction:DESC}){ edges{ size node{ name color } } } }
    }
    contributionsCollection{
      totalCommitContributions totalPullRequestContributions totalIssueContributions
      contributionCalendar{ totalContributions weeks{ contributionDays{ date contributionCount } } }
    }
  }
}
"""


# ----------------------------------------------------------------- data
def fetch(login, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": "bearer " + token, "Content-Type": "application/json", "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        d = json.load(r)
    if d.get("errors") or not d.get("data", {}).get("user"):
        raise SystemExit("GitHub API error: %s" % d.get("errors"))
    u = d["data"]["user"]
    cc = u["contributionsCollection"]
    cal = cc["contributionCalendar"]
    weeks = [[x["contributionCount"] for x in w["contributionDays"]] for w in cal["weeks"]]
    dates = [x["date"] for w in cal["weeks"] for x in w["contributionDays"]]
    flat = [x for w in weeks for x in w]
    langs, colors = {}, {}
    stars = 0
    for repo in u["repositories"]["nodes"]:
        stars += repo["stargazerCount"]
        for e in repo["languages"]["edges"]:
            n = e["node"]["name"]
            langs[n] = langs.get(n, 0) + e["size"]
            colors[n] = e["node"]["color"] or "#a855f7"
    tot = sum(langs.values()) or 1
    top = sorted(langs.items(), key=lambda kv: -kv[1])[:5]
    cur, longest = streaks(flat)
    return dict(
        login=login, weeks=weeks, total=cal["totalContributions"], commits=cc["totalCommitContributions"],
        prs=cc["totalPullRequestContributions"], issues=cc["totalIssueContributions"],
        repos=u["repositories"]["totalCount"], stars=stars, followers=u["followers"]["totalCount"],
        langs=[(n, colors[n], v / tot * 100) for n, v in top], cur=cur, longest=longest,
        updated=datetime.date.today().isoformat(),
    )


def streaks(flat):
    longest = run = 0
    for c in flat:
        run = run + 1 if c > 0 else 0
        longest = max(longest, run)
    seq = flat[:]
    if seq and seq[-1] == 0:  # today not contributed yet -> do not break the streak
        seq = seq[:-1]
    cur = 0
    for c in reversed(seq):
        if c > 0:
            cur += 1
        else:
            break
    return cur, longest


def demo_data():
    random.seed(5)
    weeks = []
    for w in range(53):
        weeks.append([max(0, int(random.gauss(3, 4))) if random.random() > .35 else 0 for _ in range(7)])
    flat = [x for w in weeks for x in w]
    cur, longest = streaks(flat)
    return dict(login="ArnabChandraPaul", weeks=weeks, total=sum(flat), commits=412, prs=37, issues=9, repos=24,
                stars=58, followers=120,
                langs=[("Python", "#3572A5", 61.4), ("Jupyter Notebook", "#DA5B0B", 22.0), ("HTML", "#e34c26", 8.6),
                       ("PLpgSQL", "#336790", 5.0), ("CSS", "#563d7c", 3.0)],
                cur=max(cur, 6), longest=max(longest, 14), updated=datetime.date.today().isoformat())


# ----------------------------------------------------------------- helpers
def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def shade(h, f):
    r, g, b = hex2rgb(h)
    return "#%02x%02x%02x" % (int(r * f), int(g * f), int(b * f))


def lighten(h, min_lum=120):
    r, g, b = hex2rgb(h)
    lum = .299 * r + .587 * g + .114 * b
    if lum >= min_lum:
        return h
    k = (min_lum - lum) / (255 - lum + 1e-9)
    return "#%02x%02x%02x" % (int(r + (255 - r) * k), int(g + (255 - g) * k), int(b + (255 - b) * k))


def fmt(n):
    return "—" if n is None else f"{n:,}"


LEVELS = ["#2a1d4d", "#5b3ea8", "#7c3aed", "#a855f7", "#e879f9"]


# ----------------------------------------------------------------- city
def city(d):
    cw, ch, ox, oy = 14, 8, 108, 175
    a, b = cw * .88, ch * .88
    live = d is not None
    weeks = (d["weeks"][-WEEKS:] if live else [[0] * 7 for _ in range(WEEKS)])
    mx = max([max(w) for w in weeks] + [1])
    cells = []
    for i, wk in enumerate(weeks):
        for j, cnt in enumerate(wk):
            cells.append((i + j, i, j, cnt))
    cells.sort()
    out = []
    for _, i, j, cnt in cells:
        x = ox + (i - j) * cw
        y = oy + (i + j) * ch
        if cnt == 0:
            lvl, h = 0, 2
        else:
            r = cnt / mx
            lvl = 1 if r <= .25 else 2 if r <= .5 else 3 if r <= .75 else 4
            h = 6 + r * 92
        base = LEVELS[lvl]
        top, left, right = base, shade(base, .72), shade(base, .5)
        delay = .25 + (i + j) * .035
        if cnt == 0:
            out.append(f'<g transform="translate({x},{y})"><path d="M0 {-b-h:.1f} L{a} {-h} L0 {b-h:.1f} L{-a} {-h}Z" fill="{top}"/>'
                       f'<path d="M{-a} {-h} L0 {b-h:.1f} L0 {b:.1f} L{-a} 0Z" fill="{left}"/>'
                       f'<path d="M0 {b-h:.1f} L{a} {-h} L{a} 0 L0 {b:.1f}Z" fill="{right}"/></g>')
            continue
        glow = ' filter="url(#glow)"' if lvl == 4 else ""
        out.append(
            f'<g transform="translate({x},{y})"{glow}>'
            f'<g transform="scale(1 0)"><animateTransform attributeName="transform" type="scale" from="1 0" to="1 1" begin="{delay:.2f}s" dur="1.1s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".2 .8 .2 1"/>'
            f'<path d="M{-a} {-h:.1f} L0 {b-h:.1f} L0 {b} L{-a} 0Z" fill="{left}"/>'
            f'<path d="M0 {b-h:.1f} L{a} {-h:.1f} L{a} 0 L0 {b}Z" fill="{right}"/></g>'
            f'<g transform="translate(0 0)"><animateTransform attributeName="transform" type="translate" from="0 0" to="0 {-h:.1f}" begin="{delay:.2f}s" dur="1.1s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".2 .8 .2 1"/>'
            f'<path d="M0 {-b} L{a} 0 L0 {b} L{-a} 0Z" fill="{top}"/></g></g>')
    return "\n".join(out)


# ----------------------------------------------------------------- cards
def icon(kind, c):
    if kind == "bars":
        return f'<rect x="-10" y="2" width="5" height="9" rx="1.5" fill="{c}"/><rect x="-2.5" y="-5" width="5" height="16" rx="1.5" fill="{c}"/><rect x="5" y="-11" width="5" height="22" rx="1.5" fill="{c}"/>'
    if kind == "commit":
        return f'<path d="M-13 0H-5M5 0H13" stroke="{c}" stroke-width="3" stroke-linecap="round"/><circle r="6" fill="none" stroke="{c}" stroke-width="3"/>'
    if kind == "pr":
        return (f'<circle cx="-7" cy="-8" r="3.3" fill="none" stroke="{c}" stroke-width="2.4"/><circle cx="-7" cy="9" r="3.3" fill="none" stroke="{c}" stroke-width="2.4"/>'
                f'<circle cx="8" cy="9" r="3.3" fill="none" stroke="{c}" stroke-width="2.4"/><path d="M-7 -4.5V5.5M8 5.5V-4Q8 -8 4 -8H0" fill="none" stroke="{c}" stroke-width="2.4" stroke-linecap="round"/>')
    if kind == "star":
        pts = []
        for k in range(10):
            ang = -math.pi / 2 + k * math.pi / 5
            r = 12 if k % 2 == 0 else 5.2
            pts.append(f"{r*math.cos(ang):.1f},{r*math.sin(ang):.1f}")
        return f'<polygon points="{" ".join(pts)}" fill="{c}"/>'
    if kind == "repo":
        return f'<rect x="-9" y="-11" width="18" height="22" rx="3" fill="none" stroke="{c}" stroke-width="2.6"/><path d="M-4 -4H4M-4 1H4" stroke="{c}" stroke-width="2.2" stroke-linecap="round"/>'
    return f'<circle cy="-5" r="5" fill="{c}"/><path d="M-10 11Q0 -2 10 11Z" fill="{c}"/>'  # people


def card(x, y, w, h, label, value, kind, color, idx):
    dur = 3.2 + idx * .4
    return f'''<g transform="translate({x},{y})" opacity="0">
<animate attributeName="opacity" values="0;1" dur=".8s" begin="{.3+idx*.18:.2f}s" fill="freeze"/>
<g><animateTransform attributeName="transform" type="translate" values="0 0;0 -5;0 0" dur="{dur:.1f}s" repeatCount="indefinite"/>
<g transform="skewY(-5)">
<rect x="7" y="8" width="{w}" height="{h}" rx="14" fill="#2a1558"/>
<rect width="{w}" height="{h}" rx="14" fill="url(#cardG)" stroke="{color}" stroke-opacity=".55" stroke-width="1.4"/>
<rect x="1" y="1" width="{w-2}" height="{h/2:.0f}" rx="13" fill="url(#shine)"/>
<circle cx="{h/2+4:.0f}" cy="{h/2:.0f}" r="{h/2-12:.0f}" fill="{color}" fill-opacity=".14" stroke="{color}" stroke-opacity=".7"/>
<g transform="translate({h/2+4:.0f},{h/2:.0f}) scale({min(1, (h/2-14)/14):.2f})">{icon(kind, color)}</g>
<text x="{h+14:.0f}" y="{h*.42:.0f}" {FONT} font-size="12.5" fill="#c4b5fd" letter-spacing=".4">{escape(label)}</text>
<text x="{h+14:.0f}" y="{h*.82:.0f}" {FONT} font-size="{26 if h>60 else 21}" font-weight="800" fill="#ffffff">{escape(value)}</text>
</g></g></g>'''


def languages(d):
    x0, y0, w, h = 24, 495, 560, 150
    rows = []
    langs = d["langs"] if d else []
    for r in range(5):
        y = 58 + r * 21
        if r < len(langs):
            n, col, p = langs[r]
            col = lighten(col)
            bw = 330 * p / 100
            rows.append(f'''<text x="22" y="{y+4}" {FONT} font-size="13" fill="#e9d5ff">{escape(n)}</text>
<rect x="150" y="{y-6}" width="330" height="11" rx="5.5" fill="#2a1d4d"/>
<rect x="150" y="{y-6}" width="0" height="11" rx="5.5" fill="{col}" filter="url(#glow)"><animate attributeName="width" from="0" to="{bw:.1f}" begin="{.6+r*.15:.2f}s" dur="1.3s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".2 .8 .2 1"/></rect>
<text x="535" y="{y+4}" text-anchor="end" {FONT} font-size="13" font-weight="700" fill="{col}">{p:.1f}%</text>''')
        else:
            rows.append(f'<rect x="150" y="{y-6}" width="330" height="11" rx="5.5" fill="#2a1d4d"/><text x="22" y="{y+4}" {FONT} font-size="13" fill="#6b5b95">—</text>')
    return f'''<g transform="translate({x0},{y0})">
<rect x="6" y="7" width="{w}" height="{h}" rx="16" fill="#2a1558"/>
<rect width="{w}" height="{h}" rx="16" fill="url(#cardG)" stroke="#a855f7" stroke-opacity=".5" stroke-width="1.4"/>
<text x="22" y="30" {FONT} font-size="15" font-weight="800" fill="#f3e8ff" letter-spacing="1">TOP LANGUAGES</text>
{chr(10).join(rows)}</g>'''


def streak(d):
    x0, y0, w, h = 604, 495, 272, 150
    cur = d["cur"] if d else None
    longest = d["longest"] if d else None
    tot = d["total"] if d else None
    R = 36
    C = 2 * math.pi * R
    frac = 0 if not d else min(1, cur / max(longest, 1))
    flame = "M0 -13 C6 -5 9 -1 9 4 C9 10 5 13 0 13 C-5 13 -9 10 -9 4 C-9 0 -5 -3 -3 -8 C-2 -5 1 -5 0 -13 Z"
    return f'''<g transform="translate({x0},{y0})">
<rect x="6" y="7" width="{w}" height="{h}" rx="16" fill="#2a1558"/>
<rect width="{w}" height="{h}" rx="16" fill="url(#cardG)" stroke="#f97316" stroke-opacity=".5" stroke-width="1.4"/>
<text x="22" y="30" {FONT} font-size="15" font-weight="800" fill="#f3e8ff" letter-spacing="1">STREAK</text>
<g transform="translate(70,92)">
<circle r="{R}" fill="none" stroke="#2a1d4d" stroke-width="8"/>
<circle r="{R}" fill="none" stroke="#fb923c" stroke-width="8" stroke-linecap="round" stroke-dasharray="{C:.1f}" stroke-dashoffset="{C:.1f}" transform="rotate(-90)" filter="url(#glow)">
<animate attributeName="stroke-dashoffset" from="{C:.1f}" to="{C*(1-frac):.1f}" begin=".8s" dur="1.6s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".2 .8 .2 1"/></circle>
<g transform="translate(0,-{R})"><circle r="11" fill="#160d33"/><path d="{flame}" transform="scale(.75)" fill="#fb923c"><animateTransform attributeName="transform" type="scale" values=".75;.9;.75" dur="1.2s" repeatCount="indefinite" additive="replace"/></path></g>
<text y="6" text-anchor="middle" {FONT} font-size="24" font-weight="800" fill="#fff">{fmt(cur)}</text>
<text y="21" text-anchor="middle" {FONT} font-size="10" fill="#fdba74" letter-spacing="1">DAYS</text>
</g>
<text x="140" y="62" {FONT} font-size="11.5" fill="#c4b5fd">Longest streak</text>
<text x="140" y="84" {FONT} font-size="20" font-weight="800" fill="#fff">{fmt(longest)} <tspan font-size="12" font-weight="500" fill="#c4b5fd">days</tspan></text>
<text x="140" y="110" {FONT} font-size="11.5" fill="#c4b5fd">Contributions (1 yr)</text>
<text x="140" y="132" {FONT} font-size="20" font-weight="800" fill="#fff">{fmt(tot)}</text>
</g>'''


def particles():
    random.seed(3)
    s = []
    for _ in range(40):
        x, y = random.randint(10, W - 10), random.randint(10, H - 10)
        dur = random.uniform(3, 8)
        s.append(f'<circle cx="{x}" cy="{y}" r="{random.choice([.8,1.2,1.8])}" fill="{random.choice(["#e9d5ff","#c084fc","#fff"])}">'
                 f'<animate attributeName="opacity" values="0;1;0" dur="{dur:.1f}s" begin="{random.uniform(0,5):.1f}s" repeatCount="indefinite"/></circle>')
    return "\n".join(s)


def render(d):
    live = d is not None
    login = d["login"] if live else "ArnabChandraPaul"
    upd = d["updated"] if live else ""
    cards = [
        card(560, 92, 300, 66, "Contributions (last year)", fmt(d["total"] if live else None), "bars", "#c084fc", 0),
        card(560, 176, 300, 66, "Commits", fmt(d["commits"] if live else None), "commit", "#a78bfa", 1),
        card(560, 260, 300, 66, "Pull Requests", fmt(d["prs"] if live else None), "pr", "#e879f9", 2),
        card(560, 344, 300, 66, "Stars Earned", fmt(d["stars"] if live else None), "star", "#fbbf24", 3),
        card(560, 428, 140, 50, "Repos", fmt(d["repos"] if live else None), "repo", "#60a5fa", 4),
        card(722, 428, 140, 50, "Followers", fmt(d["followers"] if live else None), "people", "#34d399", 5),
    ]
    legend = "".join(f'<rect x="{58+k*20}" y="445" width="14" height="14" rx="3" fill="{c}"/>' for k, c in enumerate(LEVELS))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>
<linearGradient id="bgG" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#1c0f45"/><stop offset=".6" stop-color="#0d0720"/><stop offset="1" stop-color="#080414"/></linearGradient>
<linearGradient id="cardG" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2b1a5e"/><stop offset="1" stop-color="#150b33"/></linearGradient>
<linearGradient id="shine" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".13"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<linearGradient id="sweep" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#a855f7" stop-opacity="0"/><stop offset=".5" stop-color="#c084fc" stop-opacity=".16"/><stop offset="1" stop-color="#a855f7" stop-opacity="0"/></linearGradient>
<radialGradient id="floor" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#a855f7" stop-opacity=".35"/><stop offset="1" stop-color="#a855f7" stop-opacity="0"/></radialGradient>
<pattern id="grid" width="30" height="30" patternUnits="userSpaceOnUse"><path d="M30 0H0V30" fill="none" stroke="#a855f7" stroke-opacity=".07"/></pattern>
<filter id="glow" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="2.4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<clipPath id="cp"><rect width="{W}" height="{H}" rx="24"/></clipPath>
</defs>
<g clip-path="url(#cp)">
<rect width="{W}" height="{H}" fill="url(#bgG)"/>
<rect width="{W}" height="{H}" fill="url(#grid)"/>
<rect x="-200" y="0" width="200" height="{H}" fill="url(#sweep)"><animate attributeName="x" values="-200;{W}" dur="7s" repeatCount="indefinite"/></rect>
{particles()}
<ellipse cx="270" cy="320" rx="300" ry="120" fill="url(#floor)"><animate attributeName="opacity" values=".6;1;.6" dur="4s" repeatCount="indefinite"/></ellipse>
<text x="28" y="44" {FONT} font-size="22" font-weight="800" fill="#f3e8ff" letter-spacing="1">@{escape(login)}</text>
<text x="28" y="64" {FONT} font-size="12.5" fill="#a78bfa" letter-spacing="2">3D CONTRIBUTION CITY · LAST {WEEKS} WEEKS</text>
{('<text x="872" y="44" text-anchor="end" ' + FONT + ' font-size="11.5" fill="#7c6bb0">updated ' + upd + '</text>') if upd else ''}
{city(d)}
<text x="24" y="450" {FONT} font-size="11.5" fill="#a78bfa">Less</text>
{legend.replace("y=\"445\"", "y=\"439\"")}
<text x="164" y="450" {FONT} font-size="11.5" fill="#a78bfa">More</text>
{chr(10).join(cards)}
{languages(d)}
{streak(d)}
</g></svg>'''


def main(argv):
    mode = None
    args = [a for a in argv[1:]]
    if args and args[0] in ("--demo", "--placeholder"):
        mode = args.pop(0)
    out = args[0] if args else "assets/github-stats.svg"
    if mode == "--demo":
        d = demo_data()
    elif mode == "--placeholder":
        d = None
    else:
        d = fetch(os.environ["USERNAME"], os.environ["GITHUB_TOKEN"])
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(render(d))
    print("wrote", out)


if __name__ == "__main__":
    main(sys.argv)
