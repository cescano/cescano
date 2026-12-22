#!/usr/bin/env python3
"""Draws the profile. Standard library only.

  profile.py fetch            read contributions from GitHub into data/activity.json
  profile.py render           redraw every SVG and the generated README blocks
"""
import base64, itertools, json, math, os, re, sys, textwrap, urllib.request
from datetime import date, datetime, timedelta
from html import escape
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "profile.json").read_text())
ACTIVITY = ROOT / "data/activity.json"
MONO = "font-family=\"ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace\""
GREEN, BLUE, AMBER, PINK = "#34d399", "#38bdf8", "#fbbf24", "#f472b6"
TEXT, DIM, SCREEN, LINE = "#e6f4ee", "#8aa39b", "#081210", "#1d3a32"
CASE = ('<linearGradient id="case" x2="0" y2="1"><stop stop-color="#4a5058"/>'
        '<stop offset="1" stop-color="#272b31"/></linearGradient>')
GLOW = ('<filter id="glow" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="3.5" result="b"/>'
        '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>')
SCAN = ('<pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse">'
        '<rect width="4" height="1.6" fill="#000" opacity=".34"/></pattern>')
VIGNETTE = ('<radialGradient id="vig" r=".75"><stop offset=".55" stop-color="#000" stop-opacity="0"/>'
            '<stop offset="1" stop-color="#000" stop-opacity=".7"/></radialGradient>')
DEFS = CASE + GLOW + SCAN + VIGNETTE
ROLL = "@keyframes roll{from{transform:translateY(-90px)}to{transform:translateY(560px)}}.roll{animation:roll 7s linear infinite}"
SPIN = "@keyframes spin{to{transform:rotate(360deg)}}.sweep{animation:spin 6s linear infinite}"
STILL = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"


def svg(name, w, h, title, body, css=""):
    (ROOT / "assets" / name).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">'
        f"<title>{escape(title)}</title><style>{css}{STILL}</style>{body}</svg>\n")


# ---------- the numbers ----------

def plural(n, word):
    return f"{n:,} {word}" + ("" if n == 1 else "s")


def streaks(days, today, unit):
    """(current, longest) run of active days or weeks. Today may still be empty."""
    size = 7 if unit == "week" else 1
    # date.toordinal() % 7 == 0 is a Sunday, so weeks run Sunday to Saturday as on GitHub
    active = {date.fromisoformat(d).toordinal() // size for d, n in days.items() if n}
    longest = run = 0
    for k in sorted(active):
        run = run + 1 if k - 1 in active else 1
        longest = max(longest, run)
    now = today.toordinal() // size
    k = now if now in active else now - 1
    current = 0
    while k in active:
        current, k = current + 1, k - 1
    return current, longest


def weekly(days, today):
    end = today - timedelta((today.weekday() + 1) % 7)
    out = []
    for i in range(51, -1, -1):
        start = end - timedelta(7 * i)
        out.append((start, sum(days.get(str(start + timedelta(d)), 0) for d in range(7))))
    return out


def monthly(days, today):
    out = []
    for i in range(11, -1, -1):
        y, m = divmod(today.year * 12 + today.month - 1 - i, 12)
        first = date(y, m + 1, 1)
        out.append((first, sum(n for d, n in days.items() if d.startswith(f"{first:%Y-%m}"))))
    return out


# ---------- monitor channels ----------

def picture(name, x, y, w, h):
    data = base64.b64encode((ROOT / "assets" / name).read_bytes()).decode()
    return (f'<rect x="{x-7}" y="{y-7}" width="{w+14}" height="{h+14}" fill="#000" stroke="{GREEN}" stroke-width="2"/>'
            f'<image href="data:image/{"jpeg" if name.endswith("jpg") else "png"};base64,{data}" x="{x}" y="{y}" width="{w}" height="{h}"/>')


GLITCH_CSS = (
    "@keyframes jump{0%{transform:translate(-16px,10px) skewX(6deg)}20%{transform:translate(12px,-14px)}40%{transform:translate(-6px,4px) skewX(-4deg)}"
    "60%{transform:translateY(38px)}80%{transform:translateY(-9px)}100%{transform:none}}.jump{animation:jump .8s steps(1)}"
    "@keyframes tear{0%{opacity:1;transform:translateX(var(--d))}20%{opacity:1;transform:translateX(calc(var(--d)*-.8))}40%{opacity:1;transform:translateX(calc(var(--d)*1.5))}"
    "60%{opacity:0}70%{opacity:1;transform:translateX(calc(var(--d)*-.4))}90%,100%{opacity:0}}.tear{opacity:0;animation:tear .8s steps(1)}"
    "@keyframes snow{0%{opacity:.8}15%{opacity:.6}30%{opacity:.45}45%{opacity:.3}60%{opacity:.15}80%,100%{opacity:0}}.snow{opacity:0;animation:snow .8s steps(1)}")


def cycle(states, height, period=7):
    """Stacks the states in one picture. Each takes its turn, with a burst of static between."""
    burst = 100 * 0.9 / period
    css = ("@keyframes jump{0%{transform:translate(-16px,10px) skewX(6deg)}" +
           "".join(f"{burst*k/5:.2f}%{{transform:{t}}}" for k, t in enumerate(
               ("translate(12px,-14px)", "translate(-6px,4px) skewX(-4deg)", "translateY(38px)", "translateY(-9px)"), 1)) +
           f"{burst:.2f}%,100%{{transform:none}}}}.jump{{animation:jump {period}s steps(1) infinite}}"
           "@keyframes tear{0%{opacity:1;transform:translateX(var(--d))}" +
           f"{burst*.25:.2f}%{{opacity:1;transform:translateX(calc(var(--d)*-.8))}}{burst*.5:.2f}%{{opacity:1;transform:translateX(calc(var(--d)*1.5))}}"
           f"{burst*.72:.2f}%{{opacity:0}}{burst*.84:.2f}%{{opacity:1;transform:translateX(calc(var(--d)*-.4))}}{burst:.2f}%,100%{{opacity:0}}}}"
           f".tear{{opacity:0;animation:tear {period}s steps(1) infinite}}"
           "@keyframes snow{0%{opacity:.8}" +
           "".join(f"{burst*k/5:.2f}%{{opacity:{v}}}" for k, v in enumerate((".6", ".45", ".3", ".15"), 1)) +
           f"{burst:.2f}%,100%{{opacity:0}}}}.snow{{opacity:0;animation:snow {period}s steps(1) infinite}}")
    n = len(states)
    if n > 1:
        share = 100 / n
        css += (f"@keyframes show{{0%,{share - .01:.3f}%{{opacity:1}}{share:.3f}%,100%{{opacity:0}}}}"
                f".c{{opacity:0;animation:show {n * period}s steps(1) infinite}}")
    content = "".join(f'<g class="c" style="animation-delay:{i * period}s">{state}</g>' if n > 1 else state
                      for i, state in enumerate(states))
    bands = ((.09, .1, 46), (.25, .07, -70), (.39, .13, 30), (.58, .06, -40), (.71, .12, 64), (.86, .08, -26))
    clips = "".join(f'<clipPath id="b{i}"><rect y="{y*height:.0f}" width="840" height="{h*height:.0f}"/></clipPath>' for i, (y, h, _) in enumerate(bands))
    tears = "".join(f'<g class="tear" style="--d:{d}px"><g clip-path="url(#b{i})"><rect width="840" height="{height}" fill="#07140f"/>'
                    f'<use href="#s" x="7" opacity=".7" filter="url(#red)"/><use href="#s" x="-7" opacity=".7" filter="url(#cyan)"/></g></g>'
                    for i, (_, _, d) in enumerate(bands))
    body = f'''<defs>{clips}<filter id="red"><feColorMatrix values="1 1 1 0 0 0 0 0 0 .1 0 0 0 0 .2 0 0 0 1 0"/></filter>
<filter id="cyan"><feColorMatrix values="0 0 0 0 0 .6 .6 .6 0 0 1 1 1 0 0 0 0 0 1 0"/></filter>
<filter id="noise" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency=".35 .9" numOctaves="2"/><feColorMatrix values="0 0 0 0 .75 0 0 0 0 1 0 0 0 0 .9 3 3 0 0 -2.6"/></filter></defs>
<g class="jump"><g id="s">{content}</g></g>{tears}<rect class="snow" width="840" height="{height}" filter="url(#noise)"/>'''
    return body, css


def ticker(labels, x, y, period=7):
    """The little channel number under the screen, in step with the picture."""
    return "".join(f'<g class="c" style="animation-delay:{i * period}s"><circle cx="{x}" cy="{y-5}" r="6" fill="{GREEN}" filter="url(#glow)"/>'
                   f'<text x="{x+18}" y="{y}" {MONO} font-size="15" font-weight="700" fill="#aab2bd">{escape(t)}</text></g>'
                   for i, t in enumerate(labels))


def sticky(x, y, what):
    hand = "font-family=\"'Bradley Hand','Segoe Print','Marker Felt','Comic Sans MS','Comic Neue',cursive\""
    return (f'<g transform="translate({x} {y}) rotate(-4)"><path d="M5 7H151V104H5Z" fill="#000" opacity=".35"/>'
            f'<path d="M0 0H148V82L130 100H0Z" fill="#ffe66d"/><path d="M148 82L130 100V82Z" fill="#d9b93b"/><path d="M0 0H148V16H0Z" fill="#f5d84f"/>'
            f'<g {hand} font-size="25" font-weight="700" fill="#3a2f0b" text-anchor="middle"><text x="73" y="47">click for</text>'
            f'<text x="72" y="75" textLength="132" lengthAdjust="spacingAndGlyphs">next {what}</text></g></g>')


def monitor(screens):
    tube = "M76 40Q420 22 764 40Q790 42 792 68Q802 230 792 392Q790 418 764 420Q420 438 76 420Q50 418 48 392Q38 230 48 68Q50 42 76 40Z"
    states = [f'''<g {MONO} font-size="19" fill="{TEXT}">{screen}
<text x="80" y="402" fill="{GREEN}">CH {i}/{len(screens)}</text><rect class="cur" x="164" y="386" width="11" height="20" fill="{GREEN}"/></g>'''
              for i, (screen, _) in enumerate(screens, 1)]
    body, css = cycle(states, 450)
    svg("monitor.svg", 840, 544, " ".join(title for _, title in screens), f'''
<defs>{DEFS}<radialGradient id="ph" r=".8"><stop stop-color="#0f2a22"/><stop offset="1" stop-color="#050c0a"/></radialGradient>
<clipPath id="tube"><path d="{tube}"/></clipPath></defs>
<path d="M300 490h240l26 44H274z" fill="#1f2328"/><rect x="230" y="528" width="380" height="12" rx="6" fill="#30353c"/>
<rect x="8" y="4" width="824" height="492" rx="34" fill="url(#case)" stroke="#5d646e" stroke-width="2"/>
<path d="{tube}" fill="#0c0e11" stroke="#0c0e11" stroke-width="20" stroke-linejoin="round"/>
<g clip-path="url(#tube)"><path d="{tube}" fill="url(#ph)"/>{body}
<rect class="roll" width="840" height="80" fill="#8fffd8" opacity=".05"/>
<rect width="840" height="450" fill="url(#scan)"/><rect x="38" y="22" width="764" height="416" fill="url(#vig)"/>
<path d="M90 52Q420 36 750 52Q600 70 420 74Q200 78 70 130Q66 66 90 52Z" fill="#fff" opacity=".045"/></g>
<text x="62" y="472" {MONO} font-size="15" font-weight="700" fill="#aab2bd">{CFG["user"].upper()}</text>
<rect x="690" y="457" width="60" height="18" rx="9" fill="#1b1e23"/>
{"".join(f'<g class="c" style="animation-delay:{i * 7}s"><circle cx="{700 + 20 * i}" cy="466" r="7" fill="#8b939e"/></g>' for i in range(len(screens)))}
<circle cx="776" cy="466" r="6" fill="{GREEN}" filter="url(#glow)"/>''',
        ROLL + css + "@keyframes blink{50%{opacity:0}}.cur{animation:blink 1.1s steps(1) infinite}")


def prompt(cmd):
    return f'<text x="80" y="90" fill="{GREEN}">$ {escape(cmd)}</text>'


def about_text():
    return " ".join(CFG["about"])


def hello_text():
    return (f'Open to {", ".join(CFG["open_to"][:-1])} and {CFG["open_to"][-1]}. '
            f'Find me on {" or ".join(l["label"] for l in CFG["links"])}.')


def terminal_text():
    return f'{CFG["name"]}. ' + ". ".join(f"{k}: {v}" for k, v in CFG["neofetch"])


def channels():
    made = []

    rows = "".join(
        f'<text x="330" y="{142 + i * 33}"><tspan fill="{GREEN}" font-weight="700">{escape(k)}</tspan>'
        f'<tspan x="430">{escape(v)}</tspan></text>' for i, (k, v) in enumerate(CFG["neofetch"]))
    swatches = "".join(f'<rect x="{330 + i * 38}" y="326" width="30" height="16" fill="{c}"/>'
                       for i, c in enumerate(["#f87171", GREEN, AMBER, "#60a5fa", PINK, BLUE, TEXT]))
    face = picture("avatar.png", 87, 129, 200, 200).replace("<image ", '<image style="image-rendering:pixelated" ')
    made.append((f'''
<g filter="url(#glow)">{prompt("neofetch --github")}<text x="330" y="90" font-weight="700" fill="{BLUE}">{CFG["user"]}@github</text>
<path d="M330 104H760" stroke="{LINE}" stroke-width="2"/>{rows}{swatches}</g>{face}''', terminal_text()))

    y, text = 124, ""
    for para in CFG["about"]:
        for ln in textwrap.wrap(para, 33):
            text += f'<text x="80" y="{y}">{escape(ln)}</text>'
            y += 25
        y += 12
    made.append((f'<g filter="url(#glow)" font-size="17">{prompt("cat about-me.txt")}{text}</g>{picture("statistics.png", 446, 82, 310, 291)}', about_text()))

    asks = "".join(f'<text x="80" y="{172 + i * 40}" font-size="22" font-weight="700"><tspan fill="{GREEN}">[ OK ]</tspan> {escape(t)}</text>'
                   for i, t in enumerate(CFG["open_to"]))
    finds = "".join(f'<text x="80" y="{320 + i * 28}"><tspan fill="{BLUE}">[LINK]</tspan> {escape(l["label"])}</text>' for i, l in enumerate(CFG["links"]))
    made.append((f'''<g filter="url(#glow)">{prompt("systemctl status")}
<text x="80" y="134" fill="{DIM}">Open to:</text>{asks}<text x="80" y="292" fill="{DIM}">Find me on:</text>{finds}</g>{picture("coding.png", 416, 96, 340, 274)}''', hello_text()))
    monitor(made)
    for l in CFG["links"]:
        svg(f'key-{l["label"].lower()}.svg', 200, 56, l["label"], key(l["label"], 200))


def key(label, width):
    return (f'<rect x="2" y="6" width="{width-4}" height="48" rx="10" fill="#1b1e23"/><rect x="2" y="2" width="{width-4}" height="46" rx="10" fill="#30353c" stroke="#5d646e" stroke-width="2"/>'
            f'<text x="{width/2:.0f}" y="32" text-anchor="middle" {MONO} font-size="{fit(label, width - 28, 20):.1f}" font-weight="700" fill="{TEXT}">{escape(label)}</text>')


# ---------- three round screens ----------

def scope(name, color, screen, head, lines, foot, css=""):
    grid = "".join(f'<path d="M{v}-112V112M-112 {v}H112"/>' for v in range(-84, 85, 28))
    rows = "".join(f'<text x="140" y="{338 + i * 21}">{escape(t)}</text>' for i, t in enumerate(lines))
    svg(name, 280, 400, f'{head}: {" ".join(lines)}. {foot}', f'''
<defs>{DEFS}<linearGradient id="fade" x1="1" x2="0"><stop stop-color="{color}" stop-opacity=".45"/><stop offset="1" stop-color="{color}" stop-opacity="0"/></linearGradient>
<clipPath id="c"><circle r="110"/></clipPath></defs>
<g transform="translate(140 136)"><circle r="131" fill="url(#case)" stroke="#5d646e" stroke-width="2"/><circle r="117" fill="#0c0e11"/>
<g clip-path="url(#c)"><circle r="110" fill="{SCREEN}"/><g stroke="{color}" opacity=".16">{grid}</g>
<circle r="100" fill="none" stroke="{color}" opacity=".4"/>{screen}
<rect x="-110" y="-110" width="220" height="220" fill="url(#scan)"/><circle r="110" fill="url(#vig)"/></g></g>
<rect x="6" y="284" width="268" height="112" rx="8" fill="{SCREEN}" stroke="{color}" stroke-width="2"/>
<g {MONO} text-anchor="middle" font-size="18" fill="{TEXT}"><text x="140" y="313" font-size="23" font-weight="700">{escape(head)}</text>{rows}
<text x="140" y="383" font-size="16" fill="{DIM}">[{escape(foot)}]</text></g>''', css)


def fit(text, width, biggest):
    return min(biggest, width / (0.61 * len(text)))


def sweep(color):
    return (f'<g class="sweep"><path d="M0 0L-78-78A110 110 0 0 1 0-110Z" fill="url(#fade)"/>'
            f'<path d="M0 0V-110" stroke="{color}" stroke-width="2"/></g>')


def stack_scope():
    items, each = CFG["stack"], 1.8
    p = 100 / len(items)
    at = lambda f: f"{p * f:.3f}%"
    hide = f"{p + .01:.3f}%,100%{{opacity:0}}"
    css = (f"@keyframes main{{0%{{opacity:1;transform:translateX(-14px) skewX(28deg)}}{at(.05)}{{opacity:1;transform:translateX(11px) skewX(-20deg)}}"
           f"{at(.1)}{{opacity:1;transform:translateX(-5px) scaleY(1.25)}}{at(.15)},{at(.86)}{{opacity:1;transform:none}}"
           f"{at(.9)}{{opacity:1;transform:translateX(9px) skewX(-24deg)}}{at(.95)}{{opacity:1;transform:translateX(-12px) scaleY(.6)}}{hide}}}"
           + "".join(f"@keyframes {n}{{0%{{opacity:.9;transform:translate({a}px,-5px)}}{at(.08)}{{opacity:.9;transform:translate({b}px,4px)}}"
                     f"{at(.17)}{{opacity:0}}{at(.86)}{{opacity:.9;transform:translate({b}px,3px)}}{at(.94)}{{opacity:.9;transform:translate({a}px,-4px)}}{hide}}}"
                     for n, a, b in (("red", -13, 9), ("cyan", 13, -9)))
           + f"@keyframes tear{{0%{{opacity:.8;transform:translateY(-34px)}}5%{{opacity:.8;transform:translateY(20px)}}10%{{opacity:.6;transform:translateY(-8px)}}"
             f"15%,86%{{opacity:0}}90%{{opacity:.7;transform:translateY(30px)}}95%{{opacity:.8;transform:translateY(-18px)}}}}"
           + "".join(f".{c}{{opacity:0;animation:{c} {each * len(items):.1f}s steps(1) infinite}}" for c in ("main", "red", "cyan"))
           + f".first{{opacity:1}}.tear{{opacity:0;animation:tear {each}s steps(1) infinite}}")
    words = ""
    for i, t in enumerate(items):
        size = fit(t, 186, 52)
        for cls, color in (("red", "#ff4d6d"), ("cyan", "#22e1ff"), ("main", TEXT)):
            first = " first" if cls == "main" and i == 0 else ""
            words += (f'<text class="{cls}{first}" style="animation-delay:{i * each:.1f}s" y="{size * .34:.0f}" '
                      f'font-size="{size:.0f}" fill="{color}">{escape(t)}</text>')
    screen = (f'<g {MONO} font-weight="700" text-anchor="middle" filter="url(#glow)">{words}</g>'
              f'<g class="tear"><rect x="-110" width="220" height="7" fill="{GREEN}"/><rect x="-70" y="15" width="150" height="4" fill="#ff4d6d"/></g>')
    scope("scope-stack.svg", GREEN, screen, "Tech stack", ["What I", "build with"], plural(len(items), "tool"), css)


def streak_scope(days, today):
    unit = CFG["streak_unit"]
    now, best = streaks(days, today, unit)
    word = unit if now == 1 else unit + "s"
    scope("scope-streak.svg", AMBER, f'''{sweep(AMBER)}<g {MONO} text-anchor="middle" fill="{TEXT}" filter="url(#glow)">
<text y="8" font-size="{fit(str(now), 120, 84):.0f}" font-weight="700" fill="{AMBER}">{now}</text><text y="38" font-size="22" font-weight="700">{word}</text>
<text y="66" font-size="15">longest: {plural(best, unit)}</text></g>''', "Current streak", [f"{unit.capitalize()}s in a row", "on GitHub"], f"as of {today:%b} {today.day}", SPIN)
    return f"Current streak: {plural(now, unit)}. Longest: {plural(best, unit)}"


def latest_scope(latest):
    repo = latest["repo"].split("/")[-1]
    when = datetime.fromisoformat(latest["at"].replace("Z", "+00:00")).astimezone(ZoneInfo(CFG["timezone"]))
    lines = (textwrap.wrap(repo, 14) or [repo])[:3]
    size = min(fit(t, 180, 34) for t in lines)
    top = -(len(lines) - 1) * size * .6
    name = "".join(f'<text y="{top + 44 + i * size * 1.2:.0f}" font-size="{size:.0f}">{escape(t)}</text>' for i, t in enumerate(lines))
    icon = f'<g fill="none" stroke="{BLUE}" stroke-width="4" stroke-linecap="round" transform="translate(0 -38)"><circle r="13"/><path d="M-46 0H-13M13 0H46"/></g>'
    scope("scope-latest.svg", BLUE, f'{sweep(BLUE)}<g filter="url(#glow)">{icon}<g {MONO} font-weight="700" text-anchor="middle" fill="{TEXT}">{name}</g></g>',
          "Latest", textwrap.wrap(latest["what"], 18)[:2], f"{when:%b} {when.day}, {when.year}", SPIN)
    return f'Latest contribution: {latest["what"]} in {latest["repo"]}, {when:%b} {when.day}, {when.year}'


# ---------- three graphs ----------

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


def case(name, title, states, height, labels, css=""):
    body, extra = cycle(states, height) if isinstance(states, list) else cycle([states], height)
    labels = labels if isinstance(labels, list) else [labels]
    svg(f"{name}.svg", 840, height + 50, title, f'''
<defs>{DEFS}<clipPath id="c"><rect x="12" y="12" width="816" height="{height - 22}" rx="22"/></clipPath></defs>
<rect x="1" y="1" width="838" height="{height + 48}" rx="28" fill="url(#case)" stroke="#5d646e" stroke-width="2"/>
<g clip-path="url(#c)"><rect width="840" height="{height}" fill="{SCREEN}"/>{body}
<rect class="roll" width="840" height="70" fill="#8fffd8" opacity=".05"/>
<rect width="840" height="{height}" fill="url(#scan)" opacity=".7"/><rect width="840" height="{height}" fill="url(#vig)" opacity=".5"/></g>
{ticker(labels, 46, height + 26)}''', ROLL + css + extra)


GRAPHS = []


def panel(number, title, total, body, note, css=""):
    GRAPHS.append((number, title, f'''<text x="36" y="66" {MONO} font-size="27" font-weight="700" fill="{TEXT}">{plural(total, "contribution")} <tspan font-size="17" font-weight="400" fill="{DIM}">in the last 12 months</tspan></text>
<g {MONO} font-size="14" fill="{DIM}">{body}<text x="36" y="324">{escape(note)}</text></g>''', css))


def rules(top, L, R, T, B):
    return "".join(f'<path d="M{L} {B-(B-T)*v/top:.1f}H{R}" stroke="{LINE}"/>'
                   f'<text x="{L-12}" y="{B-(B-T)*v/top+5:.1f}" text-anchor="end">{v}</text>'
                   for v in sorted({0, top // 2, top}))


def graphs(data, days, today):
    GRAPHS.clear()
    total, note = data["total"], data.get("note")
    L, R, T, B = 60, 800, 118, 268

    weeks = weekly(days, today)
    top = max([n for _, n in weeks] + [4])
    pts = [(L + (R - L) * i / 51, B - (B - T) * n / top) for i, (_, n) in enumerate(weeks)]
    path, ticks, last = smooth(pts), "", -99
    for (x, _), (d, _), (before, _) in zip(pts[1:], weeks[1:], weeks):
        if d.month != before.month and x - last > 50 and x < R - 10:
            ticks += f'<text x="{x:.0f}" y="296" text-anchor="middle">{d:%b}</text>'
            last = x
    peak = ""
    i = max(range(52), key=lambda k: weeks[k][1])
    if weeks[i][1]:
        (x, y), (d, n) = pts[i], weeks[i]
        side = -1 if x > 600 else 1
        peak = (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="{TEXT}" stroke="{SCREEN}" stroke-width="2"/>'
                f'<text x="{x + 14 * side:.0f}" y="{y-10:.0f}" text-anchor="{"end" if side < 0 else "start"}" '
                f'font-size="16" font-weight="700" fill="{TEXT}">Busiest week: {n}, {d:%b} {d.day}</text>')
    panel(1, f"{total} contributions in 12 months, as a weekly line", total, f'''{rules(top, L, R, T, B)}{ticks}
<path d="{path}L{R} {B}L{L} {B}Z" fill="{GREEN}" opacity=".14"/><g filter="url(#glow)" fill="none"><path d="{path}" stroke="{GREEN}" stroke-width="3"/>
<path class="trace" pathLength="1" stroke-dasharray=".05 1" stroke-dashoffset="1.05" d="{path}" stroke="#eafff6" stroke-width="4"/></g>{peak}''',
          note or "One point per week, redrawn daily",
          "@keyframes trace{from{stroke-dashoffset:1.05}to{stroke-dashoffset:0}}.trace{animation:trace 5s linear infinite}")

    months = monthly(days, today)
    top = max([n for _, n in months] + [4])
    bars, w = "", (R - L) / 12
    for i, (d, n) in enumerate(months):
        x, blocks = L + w * i + 9, 12
        lit = math.ceil(blocks * n / top)
        h = (B - T) / blocks
        bars += "".join(f'<rect x="{x:.1f}" y="{B - h * (k + 1) + 2:.1f}" width="{w - 18:.1f}" height="{h - 3:.1f}" rx="1.5" fill="{BLUE if k < lit else LINE}" opacity="{1 if k < lit else .45}"/>' for k in range(blocks))
        bars += f'<text x="{x + w / 2 - 9:.1f}" y="296" text-anchor="middle">{d:%b}</text>'
        if n:
            bars += f'<text x="{x + w / 2 - 9:.1f}" y="{B - h * lit - 6:.1f}" text-anchor="middle" font-size="17" font-weight="700" fill="{TEXT}">{n}</text>'
    panel(2, f"{total} contributions in 12 months, as monthly bars", total, bars, note or "One bar per month, redrawn daily")

    cx, cy, r = 640, 178, 118
    wedges = ""
    for i, (d, n) in enumerate(months):
        a0, a1, mid = (math.radians(30 * i - 90 + k) for k in (2, 28, 15))
        q = 22 + (r - 22) * math.sqrt(n / top) if n else 22
        wedges += (f'<path d="M{cx} {cy}L{cx + q*math.cos(a0):.1f} {cy + q*math.sin(a0):.1f}A{q:.1f} {q:.1f} 0 0 1 {cx + q*math.cos(a1):.1f} {cy + q*math.sin(a1):.1f}Z" '
                   f'fill="{AMBER if n else LINE}" opacity="{.85 if n else 1}"/>'
                   f'<text x="{cx + (r+22)*math.cos(mid):.0f}" y="{cy + (r+16)*math.sin(mid) + 5:.0f}" text-anchor="middle">{d:%b}</text>')
    rings = "".join(f'<circle cx="{cx}" cy="{cy}" r="{k}" fill="none" stroke="{AMBER}" opacity=".25"/>' for k in (22, 70, r))
    best = max(months, key=lambda m: m[1])
    start = weeks[0][0]
    active = sum(1 for d, n in days.items() if n and date.fromisoformat(d) >= start)
    facts = "".join(f'<text x="36" y="{y}" font-size="16">{k}</text><text x="36" y="{y+28}" font-size="24" font-weight="700" fill="{TEXT}">{v}</text>'
                    for y, k, v in ((130, "Busiest month", f"{best[0]:%B}, {best[1]}" if best[1] else "None yet"), (208, "Days with activity", active)))
    panel(3, f"{total} contributions in 12 months, as a round monthly radar", total, f'''{facts}{rings}{wedges}
<g transform="translate({cx} {cy})"><g class="sweep"><path d="M0 0V-{r}" stroke="{TEXT}" stroke-width="2" opacity=".8"/></g></g>''',
          note or "One slice per month, redrawn daily", SPIN)

    case("graph", f'{plural(data["total"], "contribution")} in the last 12 months, in three views',
         [body for _, _, body, _ in sorted(GRAPHS)], 350, [f"GRAPH {n}/{len(GRAPHS)}" for n, *_ in sorted(GRAPHS)],
         "".join(css for *_, css in GRAPHS))



# ---------- now showing ----------

def compare(chart, x, y):
    """Two bars per row: this project's result, then the one it is measured against."""
    out = f'<text x="{x}" y="{y}" font-size="16" font-weight="700" fill="{TEXT}">{escape(chart["title"])}</text>'
    for i, (name, color) in enumerate(zip(chart["names"], (GREEN, BLUE))):
        out += f'<rect x="{x + i * 160}" y="{y + 16}" width="12" height="12" fill="{color}"/><text x="{x + 19 + i * 160}" y="{y + 27}" font-size="15">{escape(name)}</text>'
    for k, (label, a, b, fa, fb) in enumerate(chart["rows"]):
        top = y + 62 + k * 70
        out += f'<text x="{x}" y="{top}" font-size="15">{escape(label)}</text>'
        for i, (value, share, color) in enumerate(((a, fa, GREEN), (b, fb, BLUE))):
            out += (f'<rect x="{x}" y="{top + 9 + i * 20}" width="{max(4, 270 * share):.0f}" height="15" rx="2" fill="{color}"/>'
                    f'<text x="{x + max(4, 270 * share) + 8:.0f}" y="{top + 22 + i * 20}" font-size="15" font-weight="700" fill="{TEXT}">{escape(value)}</text>')
    return out


def project_text(p):
    return f'{p["title"]}. {p["about"]} {". ".join(p["did"])}. Built with {p["tools"]}.'


def projects():
    states, labels = [], []
    for n, p in enumerate(CFG["projects"], 1):
        y, left = 66, ""
        def write(text, width, size, color, step, lead="", bold=False):
            nonlocal y, left
            for i, ln in enumerate(textwrap.wrap(text, width)):
                mark = f'<tspan fill="{GREEN}">{lead if i == 0 else ""}</tspan>' if lead else ""
                left += f'<text x="{36 + (24 if lead and i else 0)}" y="{y}" font-size="{size}" fill="{color}"{" font-weight=" + chr(34) + "700" + chr(34) if bold else ""}>{mark}{escape(ln)}</text>'
                y += step
            y += 12
        write(p["title"], 24, 25, TEXT, 31, bold=True)
        write(p["about"], 37, 17, TEXT, 24)
        for item in p["did"]:
            write(item, 34, 17, TEXT, 24, lead="&gt; ")
        write(p["tools"], 37, 17, BLUE, 24)
        if p["picture"] == "chart":
            right = compare(p["chart"], 458, 74)
        elif p["picture"] == "commands":
            right = f'<rect x="452" y="50" width="348" height="{len(p["commands"]) * 46 + 24}" fill="#0a1a15" stroke="{GREEN}" stroke-width="2"/>' + "".join(
                f'<text x="470" y="{90 + i * 46}" font-size="16" font-weight="700" fill="{GREEN}">{escape(c)}</text>'
                f'<text x="786" y="{90 + i * 46}" text-anchor="end" font-size="{fit(d, 150, 15):.1f}" fill="{TEXT}">{escape(d)}</text>' for i, (c, d) in enumerate(p["commands"]))
        else:
            right = picture(p["picture"], 456, 72, 342, 168)
        states.append(f'<g {MONO} fill="{DIM}">{left}{right}</g>')
        labels.append(f'PROJECT {n}/{len(CFG["projects"])}')
        svg(f"key-{n}.svg", 260, 56, p["title"], key(p.get("short") or p["repo"].split("/")[-1], 260))
    case("projects", " ".join(project_text(p) for p in CFG["projects"]), states, 390, labels)


# ---------- skills ----------

def skills_text():
    return (f'Tools: {", ".join(CFG["stack"])}. Coursework: {", ".join(CFG["coursework"])}. '
            f'Learning now: {"; ".join(CFG["learning"])}.')


def skills():
    out, column = "", {36: 62, 456: 372}

    def say(x, text, color=TEXT, step=None, bold=False, mark=""):
        nonlocal out
        lead = f'<tspan fill="{GREEN}">{mark}</tspan>' if mark else ""
        out += (f'<text x="{x}" y="{column[x]}" font-size="17" fill="{color}" xml:space="preserve"'
                f'{" font-weight=" + chr(34) + "700" + chr(34) if bold else ""}>{lead}{escape(text)}</text>')
        column[x] += step or (31 if x == 36 else 25)

    def listing(x, items, width):
        for item in items:
            for i, ln in enumerate(textwrap.wrap(item, width)):
                say(x, ln if i == 0 else "  " + ln, mark="&gt; " if i == 0 else "")

    say(36, "$ ls tools/", GREEN, 34, True)
    for ln in textwrap.wrap("  ".join(t.replace(" ", "\u00a0") for t in CFG["stack"]), 37, break_on_hyphens=False):
        say(36, ln)
    column[36] += 28
    say(36, "$ cat coursework.txt", GREEN, 34, True)
    listing(36, CFG["coursework"], 37)
    say(456, "$ tail -f learning.log", GREEN, 28, True)
    listing(456, CFG["learning"], 32)
    out += f'<rect class="cur" x="456" y="{column[456] - 15}" width="10" height="18" fill="{GREEN}"/>'
    height = max(column.values()) + 26
    case("skills", skills_text(), f'<g {MONO}>{out}{picture("reading.png", 463, 45, 330, 264)}</g>', height, "NOW STUDYING",
         css="@keyframes blink{50%{opacity:0}}.cur{animation:blink 1.1s steps(1) infinite}")


# ---------- channel guide ----------

def guide_text():
    return " ".join(f"{name}, {lang}: {about}." for name, _, lang, about, _ in CFG["guide"])


def guide():
    rows = ""
    for i, (name, _, lang, about, state) in enumerate(CFG["guide"]):
        y, lit = 96 + i * 38, state == "live"
        color, mark = (GREEN, "ON AIR") if lit else (AMBER, "IN PROGRESS")
        if i % 2:
            rows += f'<rect x="20" y="{y-26}" width="800" height="36" fill="#ffffff" opacity=".03"/>'
        rows += (f'<circle cx="46" cy="{y-9}" r="5" fill="{color}"/>'
                 f'<text x="64" y="{y}" font-size="{fit(name, 240, 18):.1f}" font-weight="700" fill="{TEXT}">{escape(name)}</text>'
                 f'<text x="330" y="{y}" font-size="15" fill="{BLUE if lang != "Planned" else DIM}">{escape(lang)}</text>'
                 f'<text x="438" y="{y}" font-size="{fit(about, 248, 15):.1f}">{escape(about)}</text>'
                 f'<text x="804" y="{y}" text-anchor="end" font-size="13" font-weight="700" fill="{color}">{mark}</text>')
    head = "".join(f'<text x="{x}" y="58" font-size="14" font-weight="700" fill="{DIM}">{t}</text>'
                   for x, t in ((36, "PROJECT"), (330, "BUILT WITH"), (438, "WHAT IT DOES")))
    case("guide", guide_text(), f'<g {MONO} fill="{DIM}"><text x="36" y="34" font-size="17" font-weight="700" fill="{GREEN}">$ ls --all projects/</text>'
         f'{head}<path d="M36 68H804" stroke="{LINE}" stroke-width="2"/>{rows}</g>', 96 + len(CFG["guide"]) * 38, "PROGRAM GUIDE")


# ---------- README blocks ----------

def block(text, name, body):
    pat = re.compile(rf"(<!-- {name}:start -->).*?(<!-- {name}:end -->)", re.S)
    if not pat.search(text):
        sys.exit(f"README.md has lost its {name} markers")
    return pat.sub(lambda m: f"{m[1]}\n{body}\n{m[2]}", text)


def picture_block(src, alt, extra=""):
    return f'<p align="center"><picture><img src="assets/{src}" width="100%" alt="{escape(alt)}"></picture></p>' + extra


def write_blocks(blocks):
    path = ROOT / "README.md"
    text = path.read_text()
    for name, body in blocks.items():
        text = block(text, name, body)
    path.write_text(text)


def render():
    data = json.loads(ACTIVITY.read_text())
    days, today, user = data["days"], date.fromisoformat(data["as_of"]), CFG["user"]
    channels(); stack_scope(); graphs(data, days, today); projects(); skills(); guide()
    streak_alt, latest_alt = streak_scope(days, today), latest_scope(data["latest"])
    circles = "".join(f'<a href="{escape(url)}"><img src="assets/scope-{n}.svg" width="32%" alt="{escape(alt)}"></a>' for n, url, alt in (
        ("stack", f"https://github.com/{user}?tab=repositories", "Tech stack: " + ", ".join(CFG["stack"])),
        ("streak", f"https://github.com/{user}", streak_alt),
        ("latest", data["latest"]["url"], latest_alt)))
    keys = " ".join(f'<a href="{escape(l["url"])}"><img src="assets/key-{l["label"].lower()}.svg" width="150" alt="{escape(l["label"])}"></a>' for l in CFG["links"])
    buttons = " ".join(f'<a href="https://github.com/{p["repo"]}"><img src="assets/key-{n}.svg" width="190" alt="See the code for {escape(p["title"])}"></a>'
                       for n, p in enumerate(CFG["projects"], 1))
    total = plural(data["total"], "contribution") + " in the last 12 months, as a weekly line, monthly bars and a round radar."
    write_blocks({
        "screen": picture_block("monitor.svg", " ".join((terminal_text(), about_text(), hello_text()))),
        "links": f'<p align="center">{keys}</p>',
        "project": picture_block("projects.svg", " ".join(project_text(p) for p in CFG["projects"]),
                                 f'\n\n<p align="center">{buttons}</p>'),
        "circles": f'<p align="center">{circles}</p>',
        "graph": picture_block("graph.svg", total),
        "skills": picture_block("skills.svg", skills_text()),
        "guide": picture_block("guide.svg", guide_text())})


# ---------- inputs ----------

def ask(query, **variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql", json.dumps({"query": query, "variables": variables}).encode(),
        {"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        reply = json.load(r)
    if reply.get("errors"):
        sys.exit(f"GitHub API error: {reply['errors']}")
    return reply["data"]["user"]["contributionsCollection"]


CALENDAR = "contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}"
REPO = "repository{nameWithOwner url isPrivate}"


def newest(c):
    """The most recent public thing done, ignoring this profile repository's own issues."""
    found = []
    for group in c["commitContributionsByRepository"]:
        for n in group["contributions"]["nodes"]:
            found.append((n["occurredAt"], "Pushed " + plural(n["commitCount"], "commit"), group["repository"], group["repository"]["url"]))
    for key, inner, what in (("pullRequestContributions", "pullRequest", "Opened a pull request"), ("issueContributions", "issue", "Opened an issue")):
        for n in c[key]["nodes"]:
            found.append((n["occurredAt"], what, n[inner]["repository"], n[inner]["url"]))
    for n in c["repositoryContributions"]["nodes"]:
        found.append((n["occurredAt"], "Created a repository", n["repository"], n["repository"]["url"]))
    own = f'{CFG["user"]}/{CFG["user"]}'.lower()
    found = [f for f in found if not f[2]["isPrivate"] and not (f[1] == "Opened an issue" and f[2]["nameWithOwner"].lower() == own)]
    if not found:
        return None
    at, what, repo, url = max(found, key=lambda f: f[0])
    return {"what": what, "repo": repo["nameWithOwner"], "url": url, "at": at}


def fetch():
    user = CFG["user"]
    c = ask("query($u:String!){user(login:$u){contributionsCollection{contributionYears " + CALENDAR +
            " commitContributionsByRepository(maxRepositories:50){" + REPO + " contributions(first:1){nodes{occurredAt commitCount}}}"
            " pullRequestContributions(first:20){nodes{occurredAt pullRequest{url " + REPO + "}}}"
            " issueContributions(first:50){nodes{occurredAt issue{url " + REPO + "}}}"
            " repositoryContributions(first:20){nodes{occurredAt " + REPO + "}}}}}", u=user)
    listed = lambda cal: [(d["date"], d["contributionCount"]) for w in cal["weeks"] for d in w["contributionDays"]]
    recent = listed(c["contributionCalendar"])
    days = {}
    for year in c["contributionYears"]:
        past = ask("query($u:String!,$a:DateTime!,$b:DateTime!){user(login:$u){contributionsCollection(from:$a,to:$b){" + CALENDAR + "}}}",
                   u=user, a=f"{year}-01-01T00:00:00Z", b=f"{year}-12-31T23:59:59Z")
        days.update((d, n) for d, n in listed(past["contributionCalendar"]) if n)
    days.update((d, n) for d, n in recent if n)
    old = json.loads(ACTIVITY.read_text())
    ACTIVITY.write_text(json.dumps({
        "as_of": max(d for d, _ in recent), "total": c["contributionCalendar"]["totalContributions"],
        "days": dict(sorted(days.items())), "latest": newest(c) or old["latest"]}, indent=1) + "\n")


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["fetch"]: fetch()
        case ["render"]: render()
        case _: sys.exit(__doc__)
