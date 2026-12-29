"""Draws the pictures of the story on the About page, gui/images/*.png: white chalk and Emkay's blue on black,
our own drawings, after the clip art and the little guests in emkay-voice/nugget.

    pip install cairosvg pillow
    python tools/pictures.py
"""
import io
import math
from pathlib import Path

import cairosvg
from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "gui" / "images"
W, B, D, G = "#f4f4f4", "#22a7f0", "#000", "#8b97a5"             # chalk, blue, the dark they are drawn on, grey
WIDE, HIGH = 320, 220


def P(d, f="none", s=None, w=0.0, o=1):
    line = f' stroke="{s}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"' if s else ""
    return f'<path d="{d}" fill="{f}"{line} opacity="{o}"/>'


def L(d, s=W, w=5.0, o=1):
    return P(d, "none", s, w, o)


def C(x, y, r, f="none", s=None, w=0.0, ry=None):
    line = f' stroke="{s}" stroke-width="{w}"' if s else ""
    return f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{r}" ry="{ry or r}" fill="{f}"{line}/>'


def T(how, *what):
    return f'<g transform="{how}">' + "".join(what) + "</g>"


def hatch(x, y, n, dx, dy, lx, ly, w=2.2, s=G):
    return "".join(L(f"M{x + i * dx:.1f} {y + i * dy:.1f}l{lx} {ly}", s, w) for i in range(n))


def ground(y, x=30, long=260):
    return L(f"M{x} {y}h{long}", G, 2.4) + L(f"M{x + 24} {y + 8}h{long * .3:.0f}m16 0h{long * .34:.0f}", G, 1.8)


def face(x, y, k=1.0):
    """Emkay's: two rings, the upper half bright, and a smile."""
    out = ""
    for side in (-1, 1):
        out += C(0 + side * 25, 0, 14, "none", "#7a7a7a", 8)
        out += L(f"M{side * 25 - 14} 0a14 14 0 0 1 28 0", W, 8)
    return T(f"translate({x} {y}) scale({k})", out, L("M-15 28q15 13 30 0", W, 7))


def save(name, *what, wide=WIDE, high=HIGH, out=480, card=True):
    if card:                                     # a control panel may be light: the chalk needs its board
        what = (f'<rect width="{wide}" height="{high}" rx="16" fill="{D}"/>',) + what
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {wide} {high}">{"".join(what)}</svg>'
    png = cairosvg.svg2png(bytestring=svg.encode(), output_width=out)
    pic = Image.open(io.BytesIO(png)).convert("RGBA").quantize(48, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    pic.save(OUT / f"{name}.png", optimize=True)


# Mycroft's mark, without the name: the blue shield with the half moon in its ring
save("mycroft", P("M100 6L190 56Q196 110 190 164L100 214L10 164Q4 110 10 56Z", B, B, 6),
     C(100, 36, 9, D), C(100, 110, 45, "none", D, 8), P("M100 76a34 34 0 0 0 0 68z", D),
     wide=200, high=220, out=300, card=False)

# Mark 1: a loaf of a box on short legs, two rings of lights and a mouth of dots
ring = lambda x, y, r=21: "".join(C(x + r * math.cos(a), y + r * math.sin(a), 3.7, B)
                                  for a in (i * math.tau / 12 for i in range(12)))
mouth = [(-22, -6), (-17, 0), (-10, 3), (-4, 3), (4, 3), (10, 3), (17, 0), (22, -6)]
save("mark1", ground(190),
     P("M70 170l-6 16h20l4-10zM206 172l10 17h16l-2-26z", D, W, 4.5),
     P("M22 130C24 78 96 52 180 52C262 52 300 80 300 116C300 142 280 158 250 164L60 172C36 166 22 152 22 130Z", D, W, 5),
     C(182, 52, 21, D, W, 4.5, ry=8), P("M161 51v-9q21-10 42 0v9", D, W, 4.5),
     hatch(214, 66, 8, 9, 2.4, 14, 22), L("M262 138q22-6 36-18", G, 2.4),
     C(136, 128, 114, D, W, 5, ry=43), C(136, 128, 104, "none", G, 1.8, ry=35),
     ring(66, 128), ring(206, 128), *[C(136 + x, 130 + y, 2.9, B) for x, y in mouth])

# Mark 2: a screen that leans back a little on its loudspeaker
holes = "".join(C(122 + i * 9.3 + (j % 2) * 4.6, 160.5 + j * 7.6 - i * .42, 1.7, G) for j in range(5) for i in range(14))
eye = lambda x: C(x, 86, 15, "none", W, 5.5) + C(x + 1, 88, 6.5, B) + C(x + 4, 85, 1.9, W)
save("mark2", ground(204),
     P("M62 54q0-10 10-12l34-8v164l-36-14q-8-4-8-12z", D, W, 5), hatch(72, 58, 9, 0, 13, 22, -4),
     P("M106 146l148-7v50q0 7-8 8l-128 7q-12 0-12-10z", D, W, 5), holes,
     P("M98 40q0-10 10-11l146-7q12 0 12 11v98q0 10-11 11l-146 9q-11 0-11-10z", D, W, 5.5),
     P("M112 49q0-6 6-6l128-6q6 0 6 6v76q0 6-6 6l-128 8q-6 0-6-6z", "none", G, 1.8),
     C(182, 30, 3, G), eye(156), eye(209), L("M160 112q22 15 44-1", W, 6))

# M K 1 and M K 2: the numbers fall off, and M K is left
em, kay = "M0 60V0L24 34L48 0V60", "M0 0V60M40 0L2 34M14 24L42 60"
save("mk", T("translate(84 52) scale(1.25)", L(em, W, 11), T("translate(72 0)", L(kay, W, 11))),
     T("translate(74 166) rotate(-24)", L("M-7-14L3-22V16M-9 16h24", B, 7)),
     T("translate(246 172) rotate(28)", L("M-11-12q2-12 12-12q12 0 12 12q0 9-24 28h26", B, 7)),
     L("M62 128l4 10M48 136l6 9M262 134l-4 10M276 142l-6 9", G, 3), ground(204, 40, 240))

# 2023: the light is passed on – the petroleum lamp from the paper, and those who gathered round it
def person(x, y, k):
    return T(f"translate({x} {y}) scale({k})", C(0, 0, 13, D, W, 5), P("M-23 46q0-28 23-28t23 28z", D, W, 5))
rays = "".join(L(f"M{160 + math.cos(a) * 52:.1f} {86 + math.sin(a) * 52:.1f}L{160 + math.cos(a) * r:.1f} {86 + math.sin(a) * r:.1f}", B, 3.6)
               for i in range(11) for a in [math.pi * (.92 + i * 1.16 / 10)] for r in [76 if i % 2 else 68])
save("closed", ground(204, 14, 292), rays,
     *[person(x, y, k) for x, y, k in ((30, 142, .92), (290, 142, .92), (76, 152, 1.05), (244, 152, 1.05))],
     P("M146 48h28v7c0 8 18 20 18 38 0 14-11 22-15 31h-34c-4-9-15-17-15-31 0-18 18-30 18-38z", D, W, 4.6),
     P("M160 74c11 15 14 22 14 30 0 9-6 15-14 15s-14-6-14-15c0-8 3-15 14-30z", B), P("M160 96c5 7 7 10 7 14 0 5-3 7-7 7s-7-2-7-7c0-4 2-7 7-14z", W),
     L("M137 56C124 20 196 20 183 56", W, 3.6), P("M138 126h44l6 12h-56z", D, W, 4.4),
     P("M134 140h52c14 8 20 22 22 38H112c2-16 8-30 22-38z", D, W, 4.8), hatch(126, 168, 9, 8.5, 0, 7, -14), P("M106 180h108l6 14H100z", D, W, 4.4))

# Emkay: the face in the window of a browser
save("me", ground(204),
     P("M40 40q0-14 14-14h212q14 0 14 14v134q0 14-14 14H54q-14 0-14-14z", D, W, 5.5), L("M42 62h236", W, 4),
     *[C(62 + i * 16, 45, 4.4, c) for i, c in enumerate((W, G, B))], L("M124 45h132", G, 7), face(160, 116, 1.42))

# Open: the lid is off, and anybody may look
def gear(x, y, r, n, s):
    pts = []
    for i in range(n * 4):
        a, q = i * math.tau / (n * 4), r if i % 4 in (0, 1) else r * .77
        pts.append(f"{x + q * math.cos(a):.1f} {y + q * math.sin(a):.1f}")
    return P("M" + "L".join(pts) + "Z", D, s, 4.2) + C(x, y, r * .32, "none", s, 4)
save("open", ground(204),
     T("rotate(-17 66 84)", P("M60 60h196q10 0 10 10v12H50V70q0-10 10-10z", D, W, 5.5)),
     gear(196, 86, 30, 9, W), gear(140, 92, 22, 8, B), gear(236, 104, 17, 7, G),
     P("M54 106h212v78q0 12-12 12H66q-12 0-12-12z", D, W, 5.5), L("M112 136l-20 15 20 15M208 136l20 15-20 15M172 130l-24 42", W, 7),
     L("M38 122l-14-6M36 140H20M282 122l14-6M284 140h16", B, 4))

for p in sorted(OUT.glob("*.png")):
    print(p.name, p.stat().st_size)
