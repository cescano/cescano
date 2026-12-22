#!/usr/bin/env python3
"""Draws the profile. Standard library only.

  profile.py fetch            read the last year of contributions from GitHub
  profile.py render           redraw every SVG and the generated README blocks
  profile.py play TITLE USER  flip one pixel, e.g. "pixel|B|3"
"""
import base64, json, math, os, re, sys, urllib.request
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "profile.json").read_text())
CONTRIB, PIXELS = ROOT / "data/contributions.json", ROOT / "data/pixels.json"
MONO = "font-family=\"ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace\""
GREEN, TEXT, DIM, SCREEN, LINE = "#34d399", "#e6f4ee", "#8aa39b", "#081210", "#1d3a32"
STILL = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"


def svg(name, w, h, title, body, css=""):
    (ROOT / "assets" / name).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">'
        f"<title>{escape(title)}</title><style>{css}{STILL}</style>{body}</svg>\n")


# ---------- pictures ----------

GLOW = ('<filter id="glow" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="3.5" result="b"/>'
        '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>')
SCAN = '<pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="1.6" fill="#000" opacity=".34"/></pattern>'
VIGNETTE = ('<radialGradient id="vig" r=".75"><stop offset=".55" stop-color="#000" stop-opacity="0"/>'
            '<stop offset="1" stop-color="#000" stop-opacity=".7"/></radialGradient>')
ROLL = "@keyframes roll{from{transform:translateY(-90px)}to{transform:translateY(560px)}}.roll{animation:roll 7s linear infinite}"


def monitor():
    avatar = base64.b64encode((ROOT / "assets/avatar.png").read_bytes()).decode()
    hits = CFG["highlights"]
    n, each = len(hits), 4
    css = (ROLL + "@keyframes blink{50%{opacity:0}}"
           "@keyframes flicker{0%,100%{opacity:1}48%{opacity:.95}50%{opacity:.88}52%{opacity:.97}}"
           ".on{animation:flicker 5s linear infinite}"
           ".cur{animation:blink 1.1s steps(1) infinite}"
           f"@keyframes show{{0%,{100/n-.1:.1f}%{{opacity:1}}{100/n:.1f}%,100%{{opacity:0}}}}"
           f".t{{opacity:0;animation:show {n*each}s linear infinite}}.t0{{opacity:1}}")
    rows = "".join(
        f'<text x="330" y="{142 + i * 33}" font-size="19">'
        f'<tspan fill="{GREEN}" font-weight="700">{escape(k)}</tspan><tspan x="430" fill="{TEXT}">{escape(v)}</tspan></text>'
        for i, (k, v) in enumerate(CFG["neofetch"]))
    swatches = "".join(f'<rect x="{330 + i * 38}" y="326" width="30" height="16" fill="{c}"/>'
                       for i, c in enumerate(["#f87171", "#34d399", "#fbbf24", "#60a5fa", "#f472b6", "#38bdf8", "#e6f4ee"]))
    cmds = "".join(
        f'<g class="t t{i}" style="animation-delay:{i * each}s"><text x="104" y="392" font-size="19" fill="{TEXT}">open {escape(h["name"])}</text>'
        f'<rect class="cur" x="{104 + (len(h["name"]) + 5) * 11.6 + 4:.0f}" y="376" width="11" height="20" fill="{GREEN}"/></g>'
        for i, h in enumerate(hits))
    tube = "M76 40Q420 22 764 40Q790 42 792 68Q802 230 792 392Q790 418 764 420Q420 438 76 420Q50 418 48 392Q38 230 48 68Q50 42 76 40Z"
    svg("monitor.svg", 840, 540, f'{CFG["name"]}: a CRT monitor running a terminal, listing ' + ", ".join(v for _, v in CFG["neofetch"]), f'''
<defs>{GLOW}{SCAN}{VIGNETTE}<linearGradient id="case" x2="0" y2="1"><stop stop-color="#4a5058"/><stop offset="1" stop-color="#272b31"/></linearGradient>
<radialGradient id="ph" r=".8"><stop stop-color="#0f2a22"/><stop offset="1" stop-color="#050c0a"/></radialGradient>
<clipPath id="tube"><path d="{tube}"/></clipPath></defs>
<path d="M300 490h240l26 44H274z" fill="#1f2328"/><rect x="230" y="528" width="380" height="12" rx="6" fill="#30353c"/>
<rect x="8" y="4" width="824" height="492" rx="34" fill="url(#case)" stroke="#5d646e" stroke-width="2"/>
<path d="{tube}" fill="#0c0e11" stroke="#0c0e11" stroke-width="20" stroke-linejoin="round"/>
<g clip-path="url(#tube)"><path d="{tube}" fill="url(#ph)"/>
<g class="on" {MONO}><g filter="url(#glow)">
<text x="80" y="90" font-size="19" fill="{GREEN}">$ neofetch --github</text>
<text x="330" y="90" font-size="19" font-weight="700" fill="#38bdf8">{CFG["user"]}@github</text>
<path d="M330 104H760" stroke="{LINE}" stroke-width="2"/>
<rect x="80" y="122" width="214" height="214" fill="none" stroke="{GREEN}" stroke-width="2"/>{rows}{swatches}
<text x="80" y="392" font-size="19" fill="{GREEN}">$</text>{cmds}</g>
<image href="data:image/png;base64,{avatar}" x="87" y="129" width="200" height="200" style="image-rendering:pixelated"/></g>
<rect class="roll" width="840" height="80" y="0" fill="#8fffd8" opacity=".05"/>
<rect width="840" height="450" fill="url(#scan)"/><rect x="38" y="22" width="764" height="416" fill="url(#vig)"/>
<path d="M90 52Q420 36 750 52Q600 70 420 74Q200 78 70 130Q66 66 90 52Z" fill="#fff" opacity=".045"/></g>
<circle cx="776" cy="466" r="6" fill="{GREEN}" filter="url(#glow)"/><rect x="690" y="457" width="60" height="18" rx="9" fill="#1b1e23"/><circle cx="700" cy="466" r="7" fill="#5d646e"/>
<text x="62" y="472" {MONO} font-size="15" font-weight="700" fill="#aab2bd">{CFG["user"].upper()}</text>''', css)


ICONS = {
    "chat": '<path d="M-20-16h40a5 5 0 0 1 5 5v18a5 5 0 0 1-5 5H-4l-11 10v-10h-5a5 5 0 0 1-5-5v-18a5 5 0 0 1 5-5z"/><path d="M-11-2h.1M0-2h.1M11-2h.1" stroke-width="6"/>',
    "bus": '<rect x="-22" y="-20" width="44" height="34" rx="6"/><path d="M-22 0h44M0-20v20"/><circle cx="-12" cy="16" r="5" fill="#081210"/><circle cx="12" cy="16" r="5" fill="#081210"/>',
    "chart": '<path d="M-23-20v40h46"/><path d="M-14 9l10-13 9 7 15-20"/>',
    "code": '<path d="M-10-14l-14 14 14 14M10-14l14 14-14 14"/>',
    "star": '<path d="M0-22l7 14 15 2-11 11 3 15-14-7-14 7 3-15-11-11 15-2z"/>',
}


def scopes():
    css = "@keyframes spin{to{transform:rotate(360deg)}}.sweep{animation:spin 6s linear infinite}@keyframes hum{50%{opacity:.8}}.hum{animation:hum 3s ease-in-out infinite}"
    for i, h in enumerate(CFG["highlights"], 1):
        c = h["color"]
        grid = "".join(f'<path d="M{v}-112V112M-112 {v}H112"/>' for v in range(-84, 85, 28))
        svg(f"scope-{i}.svg", 280, 400, f'{h["name"]}: {h["line1"]} {h["line2"]}. {h["status"]}', f'''
<defs>{GLOW}{SCAN}{VIGNETTE}<linearGradient id="case" x2="0" y2="1"><stop stop-color="#4a5058"/><stop offset="1" stop-color="#272b31"/></linearGradient>
<linearGradient id="fade" x1="1" x2="0"><stop stop-color="{c}" stop-opacity=".5"/><stop offset="1" stop-color="{c}" stop-opacity="0"/></linearGradient>
<clipPath id="c"><circle r="110"/></clipPath></defs>
<g transform="translate(140 136)"><circle r="131" fill="url(#case)" stroke="#5d646e" stroke-width="2"/><circle r="117" fill="#0c0e11"/>
<g clip-path="url(#c)"><circle r="110" fill="{SCREEN}"/><g stroke="{c}" stroke-width="1" opacity=".2">{grid}</g>
<g fill="none" stroke="{c}" opacity=".4"><circle r="56"/><circle r="100"/></g>
<g class="sweep"><path d="M0 0L-78-78A110 110 0 0 1 0-110Z" fill="url(#fade)"/><path d="M0 0V-110" stroke="{c}" stroke-width="2"/></g>
<circle r="44" fill="{SCREEN}" opacity=".85"/>
<g class="hum" filter="url(#glow)" fill="none" stroke="{c}" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round" transform="scale(1.25)">{ICONS.get(h["icon"], ICONS["code"])}</g>
<rect x="-110" y="-110" width="220" height="220" fill="url(#scan)"/><circle r="110" fill="url(#vig)"/></g></g>
<rect x="6" y="284" width="268" height="112" rx="8" fill="{SCREEN}" stroke="{c}" stroke-width="2"/>
<g {MONO} text-anchor="middle" font-size="18" fill="{TEXT}"><text x="140" y="313" font-size="23" font-weight="700">{escape(h["name"])}</text>
<text x="140" y="338">{escape(h["line1"])}</text><text x="140" y="359">{escape(h["line2"])}</text>
<text x="140" y="383" font-size="16" fill="{DIM}">[{escape(h["status"])}]</text></g>''', css)


def smooth(pts):
    """Monotone cubic path: never dips below zero or invents a higher peak."""
    d = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(pts, pts[1:])]
    m = [d[0]] + [0 if a * b <= 0 else 2 * a * b / (a + b) for a, b in zip(d, d[1:])] + [d[-1]]
    out = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    for i in range(len(pts) - 1):
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
        k = (x1 - x0) / 3
        out += f"C{x0+k:.1f} {y0+m[i]*k:.1f} {x1-k:.1f} {y1-m[i+1]*k:.1f} {x1:.1f} {y1:.1f}"
    return out


def graph():
    data = json.loads(CONTRIB.read_text())
    weeks = data["weeks"]
    counts = [w["count"] for w in weeks]
    top = max(max(counts), 4)
    L, R, T, B = 60, 800, 118, 268
    pts = [(L + (R - L) * i / (len(weeks) - 1), B - (B - T) * c / top) for i, c in enumerate(counts)]
    line = smooth(pts)
    ticks, seen, last = "", None, -99
    for (x, _), w in zip(pts, weeks):
        day = date.fromisoformat(w["start"])
        if day.month != seen:
            if seen is not None and x - last > 50 and x < R - 10:
                ticks += f'<text x="{x:.0f}" y="296" text-anchor="middle">{day:%b}</text>'
                last = x
            seen = day.month
    grid = "".join(f'<path d="M{L} {B-(B-T)*v/top:.1f}H{R}" stroke="{LINE}"/>'
                   f'<text x="{L-12}" y="{B-(B-T)*v/top+5:.1f}" text-anchor="end">{v}</text>'
                   for v in sorted({0, top // 2, top}))
    peak = ""
    if max(counts):
        i = max(range(len(counts)), key=lambda k: counts[k])
        x, y = pts[i]
        day = date.fromisoformat(weeks[i]["start"])
        anchor = "end" if x > 600 else "start"
        peak = (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="{TEXT}" stroke="{SCREEN}" stroke-width="2"/>'
                f'<text x="{x + (-14 if anchor == "end" else 14):.0f}" y="{y-10:.0f}" text-anchor="{anchor}" {MONO} '
                f'font-size="16" font-weight="700" fill="{TEXT}">Busiest week: {counts[i]}, {day:%b} {day.day}</text>')
    note = "Weekly values are approximate in this preview" if data.get("estimated") else "One point per week, redrawn daily"
    total = data["total"]
    css = (ROLL + "@keyframes trace{from{stroke-dashoffset:1.05}to{stroke-dashoffset:0}}"
           ".trace{stroke-dasharray:.05 1;animation:trace 5s linear infinite}")
    svg("contributions.svg", 840, 350, f"{total} contributions in the last year, as a weekly line graph", f'''
<defs>{GLOW}{SCAN}{VIGNETTE}<clipPath id="c"><rect x="10" y="10" width="820" height="330" rx="22"/></clipPath></defs>
<rect x="1" y="1" width="838" height="348" rx="28" fill="#30353c" stroke="#5d646e" stroke-width="2"/>
<g clip-path="url(#c)"><rect width="840" height="350" fill="{SCREEN}"/>
<text x="36" y="66" {MONO} font-size="27" font-weight="700" fill="{TEXT}">{total:,} contributions <tspan font-size="17" font-weight="400" fill="{DIM}">in the last 12 months</tspan></text>
<g {MONO} font-size="14" fill="{DIM}">{grid}{ticks}<text x="36" y="324">{note}</text></g>
<path d="{line}L{R} {B}L{L} {B}Z" fill="{GREEN}" opacity=".14"/>
<g filter="url(#glow)"><path d="{line}" fill="none" stroke="{GREEN}" stroke-width="3" stroke-linejoin="round"/><path class="trace" pathLength="1" stroke-dasharray=".05 1" stroke-dashoffset="1.05" d="{line}" fill="none" stroke="#eafff6" stroke-width="4"/></g>{peak}
<rect class="roll" width="840" height="70" fill="#8fffd8" opacity=".05"/>
<rect width="840" height="350" fill="url(#scan)" opacity=".7"/><rect width="840" height="350" fill="url(#vig)" opacity=".6"/></g>''', css)


def pixels():
    svg("px-off.svg", 60, 50, "off", f'<rect x="4" y="4" width="52" height="42" rx="4" fill="#10231e" stroke="{LINE}" stroke-width="2"/>')
    svg("px-on.svg", 60, 50, "on", f'<rect class="g" x="4" y="4" width="52" height="42" rx="4" fill="{GREEN}"/><path d="M4 14h52M4 25h52M4 36h52" stroke="#000" stroke-width="2" opacity=".2"/>',
        "@keyframes glow{50%{opacity:.8}}.g{animation:glow 2.6s ease-in-out infinite}")


# ---------- README blocks ----------

def block(text, name, body):
    pat = re.compile(rf"(<!-- {name}:start -->).*?(<!-- {name}:end -->)", re.S)
    if not pat.search(text):
        sys.exit(f"README.md has lost its {name} markers")
    return pat.sub(lambda m: f"{m[1]}\n{body}\n{m[2]}", text)


def readme():
    user = CFG["user"]
    top = "".join(
        f'<a href="https://github.com/{user}/{quote(h["repo"])}"><img src="assets/scope-{i}.svg" width="32%" '
        f'alt="{escape(h["name"])}: {escape(h["line1"])} {escape(h["line2"])}"></a>'
        for i, h in enumerate(CFG["highlights"], 1))
    grid = json.loads(PIXELS.read_text())
    body = quote("Press Create to flip this pixel. The README updates in about a minute.")
    lines = []
    for letter, row in zip("ABCDEFG", grid["rows"]):
        cells = ""
        for i, px in enumerate(row, 1):
            state = "on" if px == "#" else "off"
            url = f"https://github.com/{user}/{user}/issues/new?title={quote(f'pixel|{letter}|{i}')}&amp;body={body}"
            cells += f'<a href="{url}"><img src="assets/px-{state}.svg" width="7.5%" alt="{letter}{i} {state}"></a>'
        lines.append(cells)
    plays = grid["plays"][-5:][::-1]
    credits = ("Last at the keyboard: " + ", ".join(f"[{p['user']}](https://github.com/{p['user']}) ({p['cell']})" for p in plays)
               if plays else "Nobody has touched the screen yet. Go first.")
    path = ROOT / "README.md"
    text = path.read_text()
    text = block(text, "top3", f'<p align="center">{top}</p>')
    text = block(text, "pixels", f'<p align="center">{"<br>".join(lines)}</p>\n\n{credits}')
    path.write_text(text)


def render():
    monitor(); scopes(); graph(); pixels(); readme()


# ---------- inputs ----------

def fetch():
    query = ("query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{"
             "totalContributions weeks{firstDay contributionDays{contributionCount}}}}}}")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": query, "variables": {"u": CFG["user"]}}).encode(),
        {"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        reply = json.load(r)
    if reply.get("errors"):
        sys.exit(f"GitHub API error: {reply['errors']}")
    cal = reply["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    weeks = [{"start": w["firstDay"], "count": sum(d["contributionCount"] for d in w["contributionDays"])}
             for w in cal["weeks"]]
    CONTRIB.write_text(json.dumps({"total": cal["totalContributions"], "weeks": weeks}, indent=1) + "\n")


def play(title, user):
    # The title is written by a stranger: accept only an exact move.
    m = re.fullmatch(r"pixel\|([A-G])\|([1-9]|1[0-2])", title.strip())
    if not m or not re.fullmatch(r"[A-Za-z0-9-]{1,39}", user):
        sys.exit("Not a valid move")
    r, c = "ABCDEFG".index(m[1]), int(m[2]) - 1
    grid = json.loads(PIXELS.read_text())
    row = grid["rows"][r]
    grid["rows"][r] = row[:c] + ("." if row[c] == "#" else "#") + row[c + 1:]
    grid["plays"] = (grid["plays"] + [{"user": user, "cell": m[1] + m[2]}])[-50:]
    PIXELS.write_text(json.dumps(grid, indent=1) + "\n")
    readme()


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["fetch"]: fetch()
        case ["render"]: render()
        case ["play", title, user]: play(title, user)
        case _: sys.exit(__doc__)
