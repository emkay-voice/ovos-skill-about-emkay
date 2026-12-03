# Copyright 2026 emkay-voice
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""The pictures Emkay shows while he tells about himself, drawn in code.

    python tools/draw.py            # writes docs/scenes.png, a sheet of every scene

A picture is drawn for a moment: frame(visual, t) is the SVG of `visual`
`t` seconds after the scene began. The skill sends a few frames a second to
the system image page, so it moves on every screen, also those that do not
play SVG animation; tools/make_video.py draws the same frames into a video.

Nothing but code and four small pictures (the Mark 1 photo and three logos,
CREDITS.md): no video or sound files, so the skill takes very little room on
the device. There are no words in the pictures, only years, names and
numbers, so every language uses them as they are.

A visual is a dict: {"kind": "timeline", "year": 2016, "photo": "mark1.jpg"}.
The kinds are the functions in KINDS at the bottom.
"""
import base64
import math
import random
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
IMAGES = ROOT / "gui" / "images"

SIZE = 400
WHITE, GREY, DIM, BLUE, RED, GREEN = "#f5f5f5", "#6d6d6d", "#2a2f36", "#22a7f0", "#e5534b", "#7ee0a0"
FONT = "Inter, 'Helvetica Neue', Arial, sans-serif"

#: the years on the timeline, and how far along the line each is
YEARS = (2015, 2016, 2018, 2023, 2026)


# -- small helpers -----------------------------------------------------------

def clip(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def ease(x):
    """0..1 -> 0..1, slow at both ends."""
    x = clip(x)
    return x * x * (3 - 2 * x)


def lerp(a, b, f):
    return a + (b - a) * f


def phase(t, start, length):
    """How far (0..1, eased) a step that starts at `start` and lasts `length` seconds has come."""
    return ease((t - start) / length) if length > 0 else float(t >= start)


def svg(body, background="#000"):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SIZE} {SIZE}" '
            f'fill="none" stroke-linecap="round" stroke-linejoin="round">'
            f'<rect width="{SIZE}" height="{SIZE}" fill="{background}"/>{body}</svg>\n')


def text(x, y, words, size=16, color=WHITE, weight=600, anchor="middle", opacity=1.0):
    if opacity <= 0:
        return ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size:.1f}" '
            f'font-weight="{weight}" fill="{color}" text-anchor="{anchor}" '
            f'opacity="{clip(opacity):.2f}">{words}</text>')


@lru_cache(maxsize=None)
def picture_data(name):
    """A picture from gui/images as a data: URL, so the frame carries it."""
    path = IMAGES / name
    kind = "jpeg" if path.suffix.lower() in (".jpg", ".jpeg") else "png"
    return f"data:image/{kind};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


@lru_cache(maxsize=None)
def picture_size(name):
    """(width, height) of a PNG or JPEG, read from its header."""
    data = (IMAGES / name).read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    i = 2
    while i < len(data):
        marker, length = data[i + 1], int.from_bytes(data[i + 2:i + 4], "big")
        if marker in (0xC0, 0xC1, 0xC2):
            return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
        i += 2 + length
    return 400, 300


def picture(name, cx, cy, width, height, opacity=1.0, zoom=1.0):
    """A picture fitted into a box around (cx, cy), slowly zoomed."""
    if opacity <= 0 or not (IMAGES / name).is_file():
        return ""
    w, h = picture_size(name)
    s = min(width / w, height / h) * zoom
    return (f'<image href="{picture_data(name)}" x="{cx - w * s / 2:.1f}" y="{cy - h * s / 2:.1f}" '
            f'width="{w * s:.1f}" height="{h * s:.1f}" opacity="{clip(opacity):.2f}"/>')


def emkay_face(cx, cy, r, t=0.0, opacity=1.0, smile=1.0, talk=0.0):
    """Emkay's face as ovos-visage draws it: ring eyes, white on top and
    grey below, a smile; it blinks now and then. `talk` (0..1) opens the
    mouth, for a video where he speaks (on a device his own face does)."""
    if opacity <= 0:
        return ""
    s = r / 100
    blink = 1.0
    b = t % 5.0
    if 4.6 < b < 4.9:
        blink = 0.35 + 0.65 * abs(b - 4.75) / 0.15
    er, st, dx, ey = 27 * s, 13 * s, 62 * s, cy - 14 * s
    eyes = ""
    for x in (cx - dx, cx + dx):
        eyes += (f'<g transform="translate({x:.1f} {ey:.1f}) scale(1 {blink:.2f})">'
                 f'<circle r="{er:.1f}" stroke="{GREY}" stroke-width="{st:.1f}"/>'
                 f'<path d="M{-er:.1f} 0a{er:.1f} {er:.1f} 0 0 1 {2 * er:.1f} 0" stroke="{WHITE}" '
                 f'stroke-width="{st:.1f}"/></g>')
    my, mw = cy + 48 * s, 40 * s
    if talk > 0.05:
        w, up, down = mw * (1 - 0.35 * talk), 6 * s * talk, (22 + 30 * talk) * s
        mouth = (f'<path d="M{cx - w:.1f} {my:.1f}Q{cx:.1f} {my - up:.1f} {cx + w:.1f} {my:.1f}'
                 f'Q{cx:.1f} {my + down:.1f} {cx - w:.1f} {my:.1f}Z" fill="{WHITE}" stroke="{WHITE}" '
                 f'stroke-width="{6 * s:.1f}"/>')
    else:
        mouth = (f'<path d="M{cx - mw:.1f} {my:.1f}q{mw:.1f} {22 * s * smile:.1f} {2 * mw:.1f} 0" '
                 f'stroke="{WHITE}" stroke-width="{11 * s:.1f}"/>')
    return f'<g opacity="{clip(opacity):.2f}">{eyes}{mouth}</g>'


def device(cx, cy, w, h, face_t=None, opacity=1.0, glow=0.0):
    """A screen device (phone, tablet, PC) with Emkay's face on it."""
    if opacity <= 0:
        return ""
    out = (f'<rect x="{cx - w / 2:.1f}" y="{cy - h / 2:.1f}" width="{w:.1f}" height="{h:.1f}" '
           f'rx="{min(w, h) * 0.14:.1f}" fill="#000" stroke="{WHITE}" stroke-width="4"/>')
    if glow > 0:
        out += (f'<rect x="{cx - w / 2 - 8:.1f}" y="{cy - h / 2 - 8:.1f}" width="{w + 16:.1f}" '
                f'height="{h + 16:.1f}" rx="{min(w, h) * 0.18:.1f}" stroke="{BLUE}" stroke-width="3" '
                f'opacity="{clip(glow):.2f}"/>')
    if face_t is not None:
        out += emkay_face(cx, cy, min(w, h) * 0.38, face_t)
    return f'<g opacity="{clip(opacity):.2f}">{out}</g>'


def house(cx, base, w, h, opacity=1.0, color=WHITE):
    """A house outline: walls from `base` up `h`, a roof on top."""
    x0, x1, top = cx - w / 2, cx + w / 2, base - h
    roof = top - w * 0.42
    return (f'<path d="M{x0:.1f} {base:.1f}V{top:.1f}L{cx:.1f} {roof:.1f}L{x1:.1f} {top:.1f}V{base:.1f}Z" '
            f'stroke="{color}" stroke-width="4" opacity="{clip(opacity):.2f}"/>')


def cloud(cx, cy, s, opacity=1.0, color=WHITE, fill="none"):
    if opacity <= 0:
        return ""
    return (f'<path transform="translate({cx:.1f} {cy:.1f}) scale({s:.2f})" '
            f'd="M-40 18h80a22 22 0 0 0 0-44a30 30 0 0 0-56-10a24 24 0 0 0-24 54z" '
            f'stroke="{color}" stroke-width="{4 / s:.1f}" fill="{fill}" opacity="{clip(opacity):.2f}"/>')


def dash_flow(points, t, color=BLUE, width=4, opacity=1.0, speed=60):
    """A dashed path whose dashes travel along it: something on its way."""
    if opacity <= 0:
        return ""
    d = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points)
    return (f'<path d="{d}" stroke="{color}" stroke-width="{width}" stroke-dasharray="8 12" '
            f'stroke-dashoffset="{-t * speed:.1f}" opacity="{clip(opacity):.2f}"/>')


def ring_of_dots(cx, cy, r, t, n=4, color=BLUE, opacity=1.0):
    """Dots going round in a circle: it all stays here."""
    if opacity <= 0:
        return ""
    out = f'<circle cx="{cx}" cy="{cy}" r="{r}" stroke="{DIM}" stroke-width="3"/>'
    for i in range(n):
        a = t * 1.6 + i * 2 * math.pi / n
        out += f'<circle cx="{cx + r * math.cos(a):.1f}" cy="{cy + r * math.sin(a):.1f}" r="6" fill="{color}"/>'
    return f'<g opacity="{clip(opacity):.2f}">{out}</g>'


# -- icons: what is inside an assistant -----------------------------------------

def icon(kind, cx, cy, s=1.0, color=WHITE, opacity=1.0):
    """ear, mouth (speech), brain (understanding), puzzle (skills), globe (the internet)."""
    if opacity <= 0:
        return ""
    k = {
        "ear": 'M-6 14c0 8 14 8 14-2c0-10 10-12 10-24a18 18 0 0 0-36 0M-4-12a8 8 0 0 1 14 2',
        "mouth": 'M-18-14h36a6 6 0 0 1 6 6v16a6 6 0 0 1-6 6h-20l-12 10v-10h-4a6 6 0 0 1-6-6v-16a6 6 0 0 1 6-6z'
                 'M-10 0h20',
        "brain": 'M-2-18c-10-6-22 2-18 12c-8 4-6 16 2 18c0 8 10 10 16 4zM2-18c10-6 22 2 18 12c8 4 6 16-2 18'
                 'c0 8-10 10-16 4zM0-18v34',
        "puzzle": 'M-18-18h12a6 6 0 0 1 12 0h12v12a6 6 0 0 1 0 12v12h-12a6 6 0 0 0-12 0h-12z',
        "globe": 'M0-20a20 20 0 1 0 0.1 0zM-20 0h40M0-20c-10 10-10 30 0 40M0-20c10 10 10 30 0 40',
        "gear": 'M0-9a9 9 0 1 0 0.1 0zM-3-22h6l1 6l5 2l5-4l4 4l-4 5l2 5l6 1v6l-6 1l-2 5l4 5l-4 4l-5-4l-5 2'
                'l-1 6h-6l-1-6l-5-2l-5 4l-4-4l4-5l-2-5l-6-1v-6l6-1l2-5l-4-5l4-4l5 4l5-2z',
        "plane": 'M-22 4l18-4l-6-18h6l14 16l14-2a4 4 0 0 1 0 8l-14-2l-14 16h-6l6-18l-18-4z',
        "clock": 'M0-20a20 20 0 1 0 0.1 0zM0-10v10l8 6',
        "book": 'M-20-16h16a6 6 0 0 1 4 4a6 6 0 0 1 4-4h16v30h-16a6 6 0 0 0-4 4a6 6 0 0 0-4-4h-16zM0-12v30',
        "pot": 'M-18-4h36v14a10 10 0 0 1-10 10h-16a10 10 0 0 1-10-10zM-24-4h48M-8-12c0-4 4-4 4-8M6-12c0-4 4-4 4-8',
        "lock": 'M-14-2h28v22h-28zM-8-2v-8a8 8 0 0 1 16 0v8',
        "code": 'M-8-14l-14 14l14 14M8-14l14 14l-14 14',
    }[kind]
    return (f'<path transform="translate({cx:.1f} {cy:.1f}) scale({s:.2f})" d="{k}" stroke="{color}" '
            f'stroke-width="{3.5 / s:.1f}" opacity="{clip(opacity):.2f}"/>')


# -- chapter 1: where I come from -------------------------------------------------

def _timeline_x(year):
    return lerp(50, 350, YEARS.index(year) / (len(YEARS) - 1))


def timeline(t, year, photo=None, logo=None, drawn=None, **_):
    """The years along the bottom: the line grows to `year`, whose dot
    pulses; above it the photo or logo of that year (fading in, slowly
    zooming) or a drawing ("mark2", "face")."""
    i = YEARS.index(year)
    y = 340
    x_from = _timeline_x(YEARS[i - 1]) if i else 50
    x_to = _timeline_x(year)
    grow = phase(t, 0.2, 1.2)
    x_now = lerp(x_from, x_to, grow)
    out = f'<path d="M50 {y}H350" stroke="{DIM}" stroke-width="4"/>'
    out += f'<path d="M50 {y}H{x_now:.1f}" stroke="{BLUE}" stroke-width="4"/>'
    for j, yr in enumerate(YEARS):
        x = _timeline_x(yr)
        if j < i or (j == i and grow >= 1):
            out += f'<circle cx="{x:.1f}" cy="{y}" r="{8 if j == i else 6}" fill="{BLUE}"/>'
            out += text(x, y + 34, yr, 15 if j < i else 22, WHITE if j == i else GREY,
                        800 if j == i else 500)
        elif j > i:
            out += f'<circle cx="{x:.1f}" cy="{y}" r="4" fill="{DIM}"/>'
    if grow >= 1:
        p = (t - 1.4) % 1.6 / 1.6
        out += (f'<circle cx="{x_to:.1f}" cy="{y}" r="{8 + 16 * p:.1f}" stroke="{BLUE}" stroke-width="2" '
                f'opacity="{1 - p:.2f}"/>')
    show = phase(t, 0.6, 1.0)
    zoom = 1 + 0.06 * clip(t / 10)
    if photo:
        out += picture(photo, 200, 160, 330, 250, show, zoom)
    if logo:
        out += picture(logo, 200, 160, 300, 220, show, zoom)
    if drawn == "mark2":
        out += mark2(200, 165, t, show)
    elif drawn == "face":
        out += device(200, 165, 200, 200, t, show, glow=show)
    return svg(out)


def mark2(cx, cy, t, opacity=1.0):
    """A screen with a face on a stand: the idea of the Mark 2 (there is no
    free photo of it yet, CREDITS.md). Its face is Emkay's ring eyes."""
    if opacity <= 0:
        return ""
    w, h = 220, 150
    out = (f'<rect x="{cx - w / 2:.1f}" y="{cy - h / 2:.1f}" width="{w}" height="{h}" rx="26" '
           f'fill="#111" stroke="{WHITE}" stroke-width="5"/>'
           f'<path d="M{cx - 40:.1f} {cy + h / 2:.1f}l-14 26h108l-14-26" stroke="{WHITE}" stroke-width="5"/>')
    out += emkay_face(cx, cy - 4, 52, t)
    return f'<g opacity="{clip(opacity):.2f}">{out}</g>'


def mk(t, **_):
    """MK1 and MK2 side by side; the 1 and the 2 fall away, the two M K's
    slide into one, and the letters become Emkay's face."""
    a = phase(t, 0.2, 0.8)
    drop = phase(t, 1.8, 0.9)
    join = phase(t, 2.8, 1.0)
    to_face = phase(t, 4.2, 1.0)
    out = ""
    letters = 1 - to_face
    for side, digit in ((-1, "1"), (1, "2")):
        x = lerp(200 + side * 100, 200, join)
        out += text(x - 18, 225, "MK", 70, WHITE, 800, opacity=a * letters * (1 if side < 0 else 1 - join))
        out += text(x + 52, 225 + 120 * drop, digit, 70, BLUE, 800, opacity=a * (1 - drop))
    out += emkay_face(200, 200, 120, t - 4.2, to_face)
    return svg(out)


def community(t, logo="ovos.png", after=0.0, **_):
    """People all over joining in: dots appear and link up, and the logo
    of OpenVoiceOS comes forward in the middle. `after`: the dots go on
    from an earlier scene that had them (seconds), the logo comes now."""
    logo_t, t = t, t + after
    rnd = random.Random(7)
    dots = [(rnd.uniform(30, 370), rnd.uniform(30, 370), rnd.uniform(0, 3)) for _ in range(46)]
    out = ""
    shown = [(x, y) for x, y, start in dots if t > start]
    for i, (x, y) in enumerate(shown):
        for (x2, y2) in shown[i + 1:]:
            d = math.hypot(x - x2, y - y2)
            if d < 80:
                out += (f'<path d="M{x:.1f} {y:.1f}L{x2:.1f} {y2:.1f}" stroke="{BLUE}" stroke-width="1.5" '
                        f'opacity="{0.6 * (1 - d / 80):.2f}"/>')
    for x, y, start in dots:
        if t > start:
            out += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{lerp(0, 5, phase(t, start, 0.4)):.1f}" fill="{WHITE}"/>'
    if logo:
        show = phase(logo_t, 0.8 if after else 2.5, 1.2)
        out += f'<circle cx="200" cy="200" r="{118 * show:.1f}" fill="#000" opacity="{0.9 * show:.2f}"/>'
        out += picture(logo, 200, 200, 210, 200, show, 1 + 0.04 * clip(logo_t / 8))
    return svg(out)


def github(t, **_):
    """The code, in the open: lines being written in a window, and many
    people around it; everything freely on GitHub."""
    out = (f'<rect x="70" y="80" width="260" height="200" rx="16" fill="#0b0f14" stroke="{WHITE}" '
           f'stroke-width="4"/><path d="M70 112H330" stroke="{GREY}" stroke-width="3"/>')
    for i, c in enumerate((RED, "#f2cc60", GREEN)):
        out += f'<circle cx="{92 + i * 18}" cy="96" r="5" fill="{c}"/>'
    rnd = random.Random(3)
    lines = [(rnd.randint(0, 3), rnd.randint(60, 170)) for _ in range(8)]
    for i, (indent, length) in enumerate(lines):
        f = phase(t, 0.3 + i * 0.45, 0.4)
        if f > 0:
            x = 92 + indent * 16
            out += (f'<path d="M{x} {132 + i * 18}h{length * f:.1f}" stroke="{BLUE if i % 3 else WHITE}" '
                    f'stroke-width="6" opacity="0.85"/>')
    out += icon("code", 200, 330, 1.4, BLUE, phase(t, 3.6, 0.8))
    for i in range(7):
        f = phase(t, 4.0 + i * 0.15, 0.5)
        out += f'<circle cx="{40 + i * 53:.1f}" cy="372" r="{9 * f:.1f}" fill="{WHITE}" opacity="{f:.2f}"/>'
    return svg(out)


def face(t, talk=0.0, **_):
    """Just Emkay: in the skill this is his own face (the screen is let go),
    in a video the same face drawn here, talking."""
    return svg(emkay_face(200, 200, 140, t, talk=talk))


# -- chapter 2: it's you who decides ---------------------------------------------

def houses(t, show="both", **_):
    """Two houses. Left: the voice goes out through the roof, up to a cloud
    and on to a data centre. Right: it all goes round inside the house."""
    out = ""
    left = 1.0 if show in ("both", "cloud") else 0.25
    right = 1.0 if show in ("both", "home") else 0.25
    # the house where it leaves
    out += house(105, 350, 150, 120, left)
    out += device(105, 300, 46, 64, t, left)
    out += cloud(105, 70, 1.1, left)
    out += (f'<g opacity="{left:.2f}"><rect x="20" y="40" width="34" height="56" rx="4" stroke="{GREY}" '
            f'stroke-width="3"/><rect x="156" y="40" width="34" height="56" rx="4" stroke="{GREY}" '
            f'stroke-width="3"/>' + "".join(
                f'<path d="M26 {52 + k * 12}h22M162 {52 + k * 12}h22" stroke="{GREY}" stroke-width="3"/>'
                for k in range(3)) + "</g>")
    out += dash_flow([(105, 266), (105, 188), (105, 96)], t, RED, 4, left * phase(t, 0.5, 0.6))
    out += dash_flow([(80, 70), (54, 70)], t, RED, 3, left * phase(t, 1.2, 0.6))
    out += dash_flow([(130, 70), (156, 70)], t, RED, 3, left * phase(t, 1.2, 0.6))
    # the house where it stays
    out += house(295, 350, 150, 120, right)
    out += device(295, 300, 46, 64, t, right)
    out += ring_of_dots(295, 300, 50, t, 4, GREEN, right * phase(t, 0.8, 0.6))
    out += cloud(295, 70, 1.1, right * 0.25, GREY)
    return svg(out)


def inside(t, icons=("ear", "brain", "mouth", "puzzle"), **_):
    """What an assistant is made of - ears, understanding, voice, skills -
    each one landing inside the device's outline, with a lock on the house."""
    out = house(200, 385, 320, 190)
    out += device(200, 292, 84, 104, t)
    for i, k in enumerate(icons):
        a = -math.pi / 2 + i * 2 * math.pi / len(icons)
        f = phase(t, 0.5 + i * 0.6, 0.7)
        x = lerp(200 + 260 * math.cos(a), 200 + 105 * math.cos(a), f)
        y = lerp(292 + 260 * math.sin(a), 292 + 66 * math.sin(a), f)
        out += icon(k, x, y, 0.95, GREEN, f)
    out += icon("lock", 200, 140, 1.2, BLUE, phase(t, 3.2, 0.6))
    return svg(out)


def where(t, facts=None, **_):
    """This device, now: where it hears (ear), speaks (mouth) and thinks
    (brain) - in the house, or out on a server - and how many times it
    has been on the internet today."""
    facts = facts or {}
    out = ""
    rows = (("ear", facts.get("hears", "device")), ("mouth", facts.get("speaks", "device")),
            ("brain", facts.get("thinks", "device")))
    for i, (k, place) in enumerate(rows):
        y = 80 + i * 90
        f = phase(t, 0.3 + i * 0.5, 0.5)
        out += icon(k, 70, y, 1.2, WHITE, f)
        out += f'<path d="M110 {y}H190" stroke="{DIM}" stroke-width="3" opacity="{f:.2f}"/>'
        if place == "server":
            out += cloud(245, y + 4, 0.75, f, RED)
        elif place == "home":
            out += house(245, y + 26, 56, 34, f, GREEN)
        else:
            out += device(245, y, 34, 46, None, f)
            out += f'<circle cx="245" cy="{y}" r="5" fill="{GREEN}" opacity="{f:.2f}"/>'
    calls = facts.get("calls")
    if calls is not None:
        f = phase(t, 2.0, 0.6)
        out += icon("globe", 70, 350, 1.2, BLUE, f)
        out += text(200, 362, str(calls), 40, WHITE, 800, opacity=f)
    if facts.get("local_only"):
        out += icon("lock", 340, 80, 1.1, GREEN, phase(t, 1.0, 0.5))
    return svg(out)


def switch(t, **_):
    """The choice is yours: a switch going between the house and the cloud,
    and stopping at the house."""
    if t < 2.4:
        pos = 0.5 - 0.5 * math.cos(t * math.pi / 1.2)      # over to the cloud and back, twice
    else:
        pos = lerp(0.5 - 0.5 * math.cos(2.4 * math.pi / 1.2), 1.0, phase(t, 2.4, 0.6))
    out = house(110, 300, 120, 90, 1, GREEN if pos > 0.5 else GREY)
    out += cloud(300, 220, 1.2, 1, RED if pos <= 0.5 else GREY)
    out += f'<rect x="120" y="320" width="160" height="56" rx="28" stroke="{WHITE}" stroke-width="4"/>'
    out += f'<circle cx="{lerp(256, 144, pos):.1f}" cy="348" r="20" fill="{GREEN if pos > 0.5 else RED}"/>'
    out += emkay_face(200, 110, 60, t, phase(t, 3.6, 0.6))
    return svg(out)


# -- chapter 3: how can a browser be an assistant? ------------------------------

def myth(t, **_):
    """What many think: the browser is out there, on the internet. A
    browser window on the device, a line up to the cloud - and then the
    line fades: the window is here, on the device."""
    gone = phase(t, 2.6, 1.0)
    out = cloud(200, 70, 1.4, 1 - 0.7 * gone)
    out += dash_flow([(200, 100), (200, 170)], t, GREY, 4, 1 - gone)
    out += (f'<rect x="90" y="170" width="220" height="170" rx="14" fill="#0b0f14" stroke="{WHITE}" '
            f'stroke-width="4"/><path d="M90 200H310" stroke="{GREY}" stroke-width="3"/>'
            f'<rect x="130" y="180" width="140" height="11" rx="5" fill="{DIM}"/>')
    out += emkay_face(200, 268, 46, t)
    out += (f'<rect x="76" y="156" width="248" height="198" rx="20" stroke="{GREEN}" stroke-width="3" '
            f'opacity="{gone:.2f}"/>')
    return svg(out)


def parcel(t, **_):
    """The page comes down once, like a parcel, and unpacks into building
    blocks inside the device: OpenVoiceOS, ears, voice, skills."""
    drop = phase(t, 0.3, 1.2)
    open_ = phase(t, 1.8, 0.6)
    out = cloud(200, 50, 1.0, 1 - open_ * 0.6)
    out += f'<rect x="80" y="150" width="240" height="230" rx="26" stroke="{WHITE}" stroke-width="4"/>'
    y = lerp(70, 250, drop)
    if open_ < 1:
        out += (f'<g opacity="{1 - open_:.2f}"><rect x="170" y="{y - 30:.1f}" width="60" height="60" rx="6" '
                f'fill="#3a2a14" stroke="#d9a35a" stroke-width="4"/>'
                f'<path d="M170 {y - 8:.1f}h60M200 {y - 30:.1f}v60" stroke="#d9a35a" stroke-width="4"/></g>')
    blocks = (("gear", 135, 205), ("ear", 200, 205), ("mouth", 265, 205),
              ("puzzle", 135, 290), ("brain", 200, 290), ("puzzle", 265, 290))
    for i, (k, x, by) in enumerate(blocks):
        f = phase(t, 2.2 + i * 0.3, 0.5)
        if f > 0:
            bx, byy = lerp(200, x, f), lerp(250, by, f)
            out += (f'<rect x="{bx - 28:.1f}" y="{byy - 28:.1f}" width="56" height="56" rx="10" '
                    f'fill="#0f1a24" stroke="{BLUE}" stroke-width="3" opacity="{f:.2f}"/>')
            out += icon(k, bx, byy, 0.85, WHITE, f)
    return svg(out)


def offline(t, **_):
    """The line to the internet fades out - and Emkay still answers."""
    cut = phase(t, 1.0, 1.0)
    out = cloud(200, 60, 1.2, 1 - 0.75 * cut)
    out += dash_flow([(200, 92), (200, 160)], t, GREY, 4, 1 - cut)
    if cut > 0:
        out += (f'<path d="M180 110l40 40M220 110l-40 40" stroke="{RED}" stroke-width="5" '
                f'opacity="{cut:.2f}"/>')
    out += device(200, 270, 150, 190, t)
    answer = phase(t, 2.4, 0.6)
    out += icon("mouth", 300, 190, 1.2, GREEN, answer)
    return svg(out)


def cookbook(t, **_):
    """A cookbook delivered once: then you cook at home, and the shop does
    not know what you make."""
    arrive = phase(t, 0.2, 1.2)
    out = house(200, 370, 300, 220)
    out += cloud(60, 60, 0.9, 1 - phase(t, 2.0, 1.0) * 0.7, GREY)
    out += icon("book", lerp(60, 150, arrive), lerp(60, 280, arrive), 1.6, WHITE)
    cook = phase(t, 1.8, 0.6)
    out += icon("pot", 260, 300, 1.8, GREEN, cook)
    for i in range(3):
        p = (t * 0.6 + i / 3) % 1
        out += (f'<path d="M{248 + i * 12} {262 - p * 40:.1f}q-6-8 0-14" stroke="{GREY}" stroke-width="3" '
                f'opacity="{cook * (1 - p):.2f}"/>')
    return svg(out)


def stored(t, facts=None, **_):
    """What is kept on this device: a box filling up to the megabytes
    stored, and the number of skills."""
    facts = facts or {}
    mb = facts.get("stored_mb")
    skills = facts.get("skills")
    out = device(200, 175, 150, 210, None)
    fill = phase(t, 0.3, 1.6)
    out += (f'<rect x="140" y="{260 - 150 * fill:.1f}" width="120" height="{150 * fill:.1f}" rx="8" '
            f'fill="{BLUE}" opacity="0.35"/>')
    out += emkay_face(200, 150, 40, t)
    if mb is not None:
        out += text(200, 335, f"{round(mb * fill)} MB", 34, WHITE, 800, opacity=phase(t, 0.3, 0.4))
    if skills is not None:
        f = phase(t, 1.8, 0.5)
        out += icon("puzzle", 150, 375, 0.8, GREEN, f)
        out += text(200, 386, str(skills), 26, WHITE, 700, opacity=f)
    return svg(out)


def flightmode(t, **_):
    """Try it yourself: flight mode on, and ask what time it is."""
    out = device(200, 200, 160, 230, t)
    on = phase(t, 0.6, 0.5)
    out += f'<circle cx="320" cy="90" r="34" fill="{BLUE}" opacity="{on:.2f}"/>'
    out += icon("plane", 320, 90, 1.0, WHITE, max(on, 0.4))
    out += icon("clock", 80, 320, 1.4, GREEN, phase(t, 1.6, 0.5))
    return svg(out)


#: every kind of picture, by name (a visual's "kind")
KINDS = {f.__name__: f for f in (timeline, mk, community, github, face, houses, inside, where, switch,
                                 myth, parcel, offline, cookbook, stored, flightmode)}


def frame(visual: dict, t: float, facts: dict = None, **extra) -> str:
    """The SVG of `visual` at `t` seconds into its scene."""
    args = {k: v for k, v in visual.items() if k != "kind"}
    if visual["kind"] == "face":
        args.update(extra)
    return KINDS[visual["kind"]](max(0.0, t), facts=facts, **args)


def moving(visual: dict, t: float) -> bool:
    """Does the picture still change? (Everything settles within ~6 s but
    the slow zoom, the pulse and the dots going round, which go on for as
    long as the scene - a few frames a second is plenty for those.)"""
    return visual["kind"] != "face" or t < 30
