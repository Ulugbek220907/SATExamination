#!/usr/bin/env python3
"""
Draws the site's ornament into public/img/. Everything comes from the geometry below, in the manner of Uzbek suzani
embroidery, Rishtan plates and the caravan road; nothing is traced from anyone's artwork. To change a picture, change
this file and run it again.
"""

import math
import os
import random

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "public", "img")
CLOTH, LAPIS, NIGHT, MADDER, WINE = "#f5efe1", "#14328f", "#0c1d57", "#c4272d", "#7b1b2d"
STITCH, SKY, LEAF, PALE, SAFFRON = "#2b5ba3", "#7fa9d6", "#3d7a58", "#a9c4a4", "#efb431"
# Thread: thin slanted lines over the filled shapes, so that they read as embroidery and not as flat colour.
THREAD = ('<pattern id="t" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(38)">'
          '<path d="M0 0H5" stroke="#fff" stroke-opacity=".34" stroke-width="1.5"/></pattern>')


def n(v):
    return f"{v:.1f}".rstrip("0").rstrip(".") if v % 1 else str(int(v))


def bez(p, t):
    a, b, c, d = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3
    return tuple(a * p[0][i] + b * p[1][i] + c * p[2][i] + d * p[3][i] for i in (0, 1))


def slope(p, t):
    x0, y0 = bez(p, max(0, t - .01))
    x1, y1 = bez(p, min(1, t + .01))
    return math.degrees(math.atan2(y1 - y0, x1 - x0))


def petal(r, w, r0=0.0):
    """An almond standing on (0, -r0), pointing up."""
    h = r - r0
    return (f"M0 {n(-r0)}C{n(w)} {n(-r0 - h * .25)} {n(w)} {n(-r0 - h * .62)} 0 {n(-r)}"
            f"C{n(-w)} {n(-r0 - h * .62)} {n(-w)} {n(-r0 - h * .25)} 0 {n(-r0)}Z")


def ring(d, count, fill, shift=0.0, extra=""):
    """The same shape turned `count` times, as one path group."""
    return f'<g fill="{fill}"{extra}>' + "".join(
        f'<path d="{d}" transform="rotate({n(360 / count * i + shift)})"/>' for i in range(count)) + "</g>"


def rosette(r, a, b, heart, count=8):
    w = r * math.tan(math.pi / count) * 1.02
    return (ring(petal(r * .92, w * .8, r * .2), count, b, 180 / count) + ring(petal(r, w, r * .18), count, a)
            + ring(petal(r, w, r * .18), count, "url(#t)") + ring(petal(r * .74, w * .42, r * .3), count, CLOTH)
            + f'<circle r="{n(r * .3)}" fill="{b}"/><circle r="{n(r * .2)}" fill="{heart}"/><circle r="{n(r * .08)}" fill="{a}"/>')


def tulip(r, a, b):
    """A cup of three flames on a blue foot."""
    side = f"M0 {n(r * .72)}C{n(-r * .8)} {n(r * .6)} {n(-r * .78)} {n(-r * .3)} {n(-r * .5)} {n(-r)}C{n(-r * .44)} {n(-r * .45)} {n(-r * .3)} {n(-r * .1)} {n(-r * .1)} {n(r * .3)}Z"
    mid = f"M0 {n(r * .5)}C{n(r * .34)} {n(r * .05)} {n(r * .26)} {n(-r * .5)} 0 {n(-r * .95)}C{n(-r * .26)} {n(-r * .5)} {n(-r * .34)} {n(r * .05)} 0 {n(r * .5)}Z"
    foot = f"M{n(-r * .42)} {n(r * .5)}Q{n(-r * .2)} {n(r * .2)} 0 {n(r * .46)}Q{n(r * .2)} {n(r * .2)} {n(r * .42)} {n(r * .5)}Q{n(r * .25)} {n(r * .95)} 0 {n(r)}Q{n(-r * .25)} {n(r * .95)} {n(-r * .42)} {n(r * .5)}Z"
    body = f'<path d="{side}"/><path d="{side}" transform="scale(-1 1)"/><path d="{mid}"/>'
    return f'<g fill="{a}">{body}</g><g fill="url(#t)">{body}</g><path d="{foot}" fill="{b}"/>'


def pomegranate(r, a, b):
    crown = f"M{n(-r * .3)} {n(-r * .6)}L{n(-r * .38)} {n(-r * 1.02)}L{n(-r * .12)} {n(-r * .8)}L0 {n(-r * 1.08)}L{n(r * .12)} {n(-r * .8)}L{n(r * .38)} {n(-r * 1.02)}L{n(r * .3)} {n(-r * .6)}Z"
    seeds = "".join(f'<circle cx="{n(x * r)}" cy="{n(y * r)}" r="{n(r * .085)}"/>' for x, y in
                    ((0, -.22), (-.17, -.02), (.17, -.02), (0, .14), (-.17, .3), (.17, .3), (0, .46)))
    return (f'<path d="{crown}" fill="{b}"/><circle cy="{n(r * .1)}" r="{n(r * .78)}" fill="{a}"/><circle cy="{n(r * .1)}" r="{n(r * .78)}" fill="url(#t)"/>'
            f'<path d="{petal(r * .62, r * .62, -r * .78)}" fill="{CLOTH}"/><g fill="{a}">{seeds}</g>')


def leaf(length, w, fill, vein=CLOTH):
    """A long leaf that bends to one side, pointing up from (0, 0)."""
    L = length
    d = f"M0 0C{n(w)} {n(-L * .2)} {n(w * 1.2)} {n(-L * .62)} {n(w * .3)} {n(-L)}C{n(-w * .5)} {n(-L * .72)} {n(-w * .8)} {n(-L * .3)} 0 0Z"
    return (f'<path d="{d}" fill="{fill}"/><path d="{d}" fill="url(#t)"/>'
            f'<path d="M0 {n(-L * .1)}Q{n(w * .35)} {n(-L * .45)} {n(w * .28)} {n(-L * .8)}" fill="none" stroke="{vein}" stroke-width="{n(max(1.2, w * .1))}"/>')


def at(x, y, inner, turn=0, scale=1, cls="", delay=None):
    t = f"translate({n(x)} {n(y)})" + (f" rotate({n(turn)})" if turn else "") + (f" scale({scale})" if scale != 1 else "")
    if delay is None:
        return f'<g transform="{t}">{inner}</g>'
    return f'<g transform="{t}"><g class="{cls}" style="animation-delay:{delay}ms">{inner}</g></g>'


def limb(p, w0, w1, fill):
    """A branch that gets thinner towards its end."""
    left, right = [], []
    for i in range(25):
        t = i / 24
        (x, y), a, w = bez(p, t), math.radians(slope(p, t) + 90), (w0 + (w1 - w0) * t) / 2
        left.append((x + math.cos(a) * w, y + math.sin(a) * w))
        right.append((x - math.cos(a) * w, y - math.sin(a) * w))
    d = "M" + "L".join(f"{n(x)} {n(y)}" for x, y in left + right[::-1]) + "Z"
    return f'<path d="{d}" fill="{fill}"/><path d="{d}" fill="url(#t)"/>'


def bird(flip=1):
    """A small pheasant with a long tail, facing left."""
    tail = "".join(at(52, 8, leaf(96 - 7 * abs(i - 1), 13, c), 78 + 15 * i) for i, c in ((0, MADDER), (3, WINE), (1, STITCH), (2, SAFFRON)))
    body = "M-46 -34C-30 -52 -8 -40 -8 -20C6 -28 44 -22 62 6C44 34 4 42 -20 22C-38 8 -26 -10 -34 -20L-58 -20Z"
    wing = "M-6 -6C16 -20 44 -10 56 10C36 24 8 22 -6 -6Z"
    return at(0, 0, f'{tail}<path d="{body}" fill="{LEAF}"/><path d="{body}" fill="url(#t)"/><path d="{wing}" fill="{SAFFRON}"/>'
              f'<path d="M4 -2Q26 -6 44 9M4 4Q22 4 36 13" fill="none" stroke="{MADDER}" stroke-width="3.5"/><circle cx="-30" cy="-31" r="3.4" fill="{CLOTH}"/>'
              f'<path d="M-24 -43q-2 -14 -12 -18M-18 -42q3 -13 -3 -21" fill="none" stroke="{MADDER}" stroke-width="3" stroke-linecap="round"/>'
              f'<path d="M4 30v18M20 30v18" stroke="{WINE}" stroke-width="3"/>').replace("<g transform=\"translate(0 0)\"", f'<g transform="scale({flip} 1)"', 1)


def border(W, H, b):
    """A vine with buds between two corded lines, all the way round."""
    out = [f'<rect width="{W}" height="{H}" fill="{CLOTH}"/>']
    for inset, colour in ((14, MADDER), (b - 12, MADDER)):
        size = f'x="{inset}" y="{inset}" width="{W - 2 * inset}" height="{H - 2 * inset}" fill="none"'
        out.append(f'<rect {size} stroke="{colour}" stroke-width="7"/><rect {size} stroke="{NIGHT}" stroke-width="7" stroke-dasharray="7 9"/>')
    mid = b / 2 + 1
    vine, buds = [], []

    def side(x0, y0, dx, dy, length):
        count = max(2, round(length / 62) // 2 * 2)
        step = length / count
        nx, ny = -dy, dx
        d = f"M{n(x0)} {n(y0)}"
        for i in range(count):
            s = 1 if i % 2 else -1
            ax, ay = x0 + dx * step * (i + .5), y0 + dy * step * (i + .5)
            ex, ey = x0 + dx * step * (i + 1), y0 + dy * step * (i + 1)
            d += f"Q{n(ax + nx * 26 * s)} {n(ay + ny * 26 * s)} {n(ex)} {n(ey)}"
            turn = math.degrees(math.atan2(dy, dx)) + (0 if s > 0 else 180)
            fill = (MADDER, STITCH, WINE, SAFFRON)[i % 4]
            buds.append(at(ax - nx * 7 * s, ay - ny * 7 * s, ring(petal(17, 6.5), 5, fill) + f'<circle r="5" fill="{CLOTH}"/><circle r="2.6" fill="{fill}"/>'
                           if i % 2 else leaf(25, 9, fill), turn + 60))
            buds.append(at(ex, ey, leaf(17, 5, LEAF), math.degrees(math.atan2(dy, dx)) + (40 if s > 0 else 140)))
        vine.append(d)

    c = b
    side(c, mid, 1, 0, W - 2 * c)
    side(W - mid, c, 0, 1, H - 2 * c)
    side(W - c, H - mid, -1, 0, W - 2 * c)
    side(mid, H - c, 0, -1, H - 2 * c)
    out.append(f'<path d="{"".join(vine)}" fill="none" stroke="{LEAF}" stroke-width="3.5"/>')
    out += buds
    for x, y in ((mid, mid), (W - mid, mid), (W - mid, H - mid), (mid, H - mid)):
        out.append(at(x, y, rosette(25, MADDER, STITCH, SAFFRON)))
    return "".join(out)


def suzani():
    """The tree of life on cloth. The branches are set by hand; flowers fill the space between them, largest first."""
    W, H, b = 900, 1240, 84
    rnd = random.Random(12)
    limbs = [  # points, widths
        (((450, 1130), (425, 950), (485, 860), (446, 690)), 34, 24), (((446, 690), (420, 570), (490, 440), (440, 250)), 24, 7),
        (((452, 800), (330, 770), (250, 800), (185, 660)), 18, 7), (((185, 660), (150, 580), (210, 520), (180, 440)), 8, 4),
        (((450, 770), (590, 750), (660, 800), (722, 650)), 18, 7), (((722, 650), (760, 560), (690, 500), (730, 410)), 8, 4),
        (((445, 640), (330, 610), (300, 480), (320, 330)), 15, 5), (((452, 560), (570, 540), (600, 420), (580, 290)), 15, 5),
        (((320, 330), (315, 260), (250, 220), (190, 220)), 6, 3), (((580, 290), (580, 230), (650, 190), (715, 210)), 6, 3),
    ]
    points = [bez(p, i / 40) for p, _, _ in limbs for i in range(41)]
    trunk = [bez(p, i / 40) for p, _, _ in limbs[:2] for i in range(41)]
    birds = [(236, 905, 1), (664, 905, -1)]
    taken = [(x, y, 92) for x, y, _ in birds]
    flowers = []
    for r in (66, 58, 50, 42, 34, 27, 21):
        for _ in range(1500):
            x, y = rnd.uniform(b + r + 8, W - b - r - 8), rnd.uniform(b + r + 8, 1010 - r)
            if any(math.hypot(x - a, y - c) < r + q + 7 for a, c, q in taken) or any(math.hypot(x - a, y - c) < r * .8 + 14 for a, c in trunk):
                continue
            taken.append((x, y, r))
            flowers.append((x, y, r))
    stems, blooms = [], []
    pairs = [(MADDER, STITCH, SAFFRON), (STITCH, MADDER, SAFFRON), (WINE, SKY, SAFFRON), (SKY, WINE, MADDER), (MADDER, LEAF, SAFFRON), (STITCH, SKY, MADDER)]
    for i, (x, y, r) in enumerate(flowers):
        px, py = min(points, key=lambda p: math.hypot(p[0] - x, p[1] - y - 40))
        stems.append(f"M{n(px)} {n(py)}Q{n((px + x) / 2 + (y - py) * .22)} {n((py + y) / 2 + (px - x) * .22)} {n(x)} {n(y)}")
        delay = round(math.hypot(x - 450, y - 1000) * .9)
        a, c, h = pairs[i % len(pairs)]
        if r >= 42 or r <= 27 and i % 3:
            shape = rosette(r, a, c, h, 10 if r >= 58 else 8)
        elif i % 3 == 0:
            shape = pomegranate(r * .92, MADDER if i % 2 else WINE, LEAF)
        else:
            shape = tulip(r, MADDER, LAPIS)
        lean = 0 if r >= 42 else max(-38, min(38, (x - px) * .4))
        blooms.append(at(x, y, shape, lean, cls="b", delay=delay))
    leaves = []
    for p, w0, _ in limbs:
        for i in range(2, 23):
            t = i / 23
            (x, y), a = bez(p, t), slope(p, t)
            s = 1 if i % 2 else -1
            leaves.append(at(x, y, leaf(17 + w0 * .35, 5.5, LEAF if i % 4 < 2 else STITCH), a + 90 + 48 * s))
    for size in (30, 23, 17):
        for _ in range(900):
            x, y = rnd.uniform(b + size + 6, W - b - size - 6), rnd.uniform(b + size + 6, 1000)
            if any(math.hypot(x - a, y - c) < size + q + 3 for a, c, q in taken) or any(math.hypot(x - a, y - c) < size + 6 for a, c in points):
                continue
            taken.append((x, y, size))
            turn, k = rnd.uniform(0, 360), len(taken) % 4
            if k == 3:
                leaves.append(at(x, y, ring(petal(size * .8, size * .3), 5, (MADDER, SAFFRON, STITCH)[len(taken) % 3]) + f'<circle r="{n(size * .2)}" fill="{WINE}"/>', turn))
            else:
                a = math.radians(turn)
                leaves.append(at(x - math.sin(a) * size, y + math.cos(a) * size, leaf(size * 2, size * .5, (LEAF, STITCH, WINE)[k]), turn))
    ground = []
    for s in (1, -1):
        base = 450 + 150 * s
        for turn, length, colour in ((-52, 150, MADDER), (-26, 178, STITCH), (2, 196, LEAF), (30, 170, WINE), (56, 128, STITCH)):
            ground.append(at(base, 1138, leaf(length, 25, colour), turn * s, 1))
        ground.append(at(450 + 285 * s, 1138, leaf(118, 19, LEAF), -24 * s) + at(450 + 285 * s, 1138, leaf(128, 19, MADDER), 8 * s))
        for turn, colour in ((-70, LEAF), (-46, STITCH)):
            ground.append(at(450 + 26 * s, 1132, leaf(70, 12, colour), -turn * s))
    body = (border(W, H, b) + f'<path d="{"".join(stems)}" fill="none" stroke="{LEAF}" stroke-width="3.2"/>' + "".join(ground)
            + "".join(leaves) + "".join(limb(p, w0, w1, STITCH) for p, w0, w1 in limbs) + "".join(blooms)
            + "".join(at(x, y, bird(f)) for x, y, f in birds))
    style = ("<style>.b{animation:o 1s cubic-bezier(.2,.9,.3,1.15) backwards}@keyframes o{from{transform:scale(.25)}}"
             "@media(prefers-reduced-motion:reduce){.b{animation:none}}</style>")
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">{style}<defs>{THREAD}</defs>{body}</svg>'


def plate():
    """A glazed plate: rings of peacock-feather eyes round a rosette."""
    G, D = "#1f6d4e", "#123f33"
    out = [f'<circle r="498" fill="{D}"/><circle r="488" fill="{CLOTH}"/><circle r="478" fill="{G}"/>']
    out.append(ring(petal(470, 40, 372), 24, CLOTH) + ring(petal(456, 25, 384), 24, SAFFRON) + ring(petal(440, 14, 392), 24, MADDER))
    out.append(f'<circle r="374" fill="{CLOTH}"/>')
    for r, count, shift in ((362, 22, 0), (306, 22, 180 / 22), (250, 16, 0), (200, 16, 180 / 16)):
        w = r * math.tan(math.pi / count) * 1.32
        r0 = r - w * 2.5
        out.append(ring(petal(r, w, r0), count, G, shift, f' stroke="{SAFFRON}" stroke-width="3"') + ring(petal(r - w * .4, w * .62, r0 + w * .5), count, "url(#t)", shift)
                   + ring(petal(r - w * .38, w * .5, r - w * 1.35), count, MADDER, shift) + ring(petal(r - w * .55, w * .25, r - w * 1.15), count, SAFFRON, shift))
    out.append(f'<circle r="150" fill="{CLOTH}" stroke="{D}" stroke-width="4"/>' + rosette(140, MADDER, LAPIS, SAFFRON, 10))
    out.append('<path d="M-330 -330A467 467 0 0 1 60 -463" fill="none" stroke="#fff" stroke-opacity=".5" stroke-width="13" stroke-linecap="round"/>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-500 -500 1000 1000"><defs>{THREAD}</defs>{"".join(out)}</svg>'


def band():
    """A strip that repeats sideways: tulips on a wave."""
    W = 240
    out = [f'<path d="M0 60Q60 8 120 60T240 60" fill="none" stroke="{LEAF}" stroke-width="5"/>']
    out.append(at(60, 70, tulip(27, MADDER, LAPIS)) + at(180, 50, tulip(27, MADDER, LAPIS), 180))
    out += [at(x, 60, ring(petal(18, 7), 6, WINE) + f'<circle r="5" fill="{SAFFRON}"/>') for x in (0, 120, 240)]
    out += [at(28, 40, leaf(26, 8, LEAF), 60), at(92, 40, leaf(26, 8, LEAF), -60), at(148, 80, leaf(26, 8, LEAF), 120), at(212, 80, leaf(26, 8, LEAF), 240)]
    for y in (6, 114):
        out.append(f'<path d="M0 {y}H{W}" stroke="{MADDER}" stroke-width="6"/><path d="M0 {y}H{W}" stroke="{NIGHT}" stroke-width="6" stroke-dasharray="6 10"/>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} 120" width="{W}" height="120"><defs>{THREAD}</defs>{"".join(out)}</svg>'


CAMEL = ("M8 46C2 45 0 38 5 34C11 29 20 27 26 31C31 34 32 40 31 48C31 62 36 72 46 73C54 73 56 62 60 50C63 40 70 38 74 46C78 55 82 62 90 62"
         "C98 62 100 54 104 45C108 36 116 37 119 47C122 57 128 63 134 70C140 78 141 90 138 101"
         "C137 112 141 124 139 140L141 172L144 178H133L131 142C129 128 125 118 120 112L112 138L111 172L114 178H103L104 138C104 126 103 118 101 110"
         "C88 114 74 113 62 109L60 138L60 172L63 178H52L52 140L48 116L41 142L37 172L39 178H28L31 140C33 126 33 112 31 100C22 90 18 74 17 58C16 51 14 47 8 46Z")


def caravan():
    """The road at the foot of every page: blue domes, dunes and a line of two-humped camels."""
    W, H = 1600, 420
    rnd = random.Random(4)
    sand, shade, ink = "#f3e7cc", "#dfcda4", LAPIS
    out = []

    def dome(x, y, r, h):
        """A drum and a ribbed dome with a pointed top."""
        top = y - h
        ribs = "".join(f'<path d="M{n(x + r * k)} {n(top)}Q{n(x + r * k * 1.25)} {n(top - r * .75)} {n(x)} {n(top - r * 1.55)}" fill="none" stroke="{SKY}" stroke-width="2.5"/>' for k in (-.66, -.33, 0, .33, .66))
        shell = f"M{n(x - r)} {n(top)}C{n(x - r * 1.25)} {n(top - r * .8)} {n(x - r * .5)} {n(top - r * 1.15)} {n(x)} {n(top - r * 1.62)}C{n(x + r * .5)} {n(top - r * 1.15)} {n(x + r * 1.25)} {n(top - r * .8)} {n(x + r)} {n(top)}Z"
        return (f'<rect x="{n(x - r * .86)}" y="{n(top)}" width="{n(r * 1.72)}" height="{h}" fill="{shade}"/>'
                f'<path d="M{n(x - r * .86)} {n(top + h * .3)}H{n(x + r * .86)}" stroke="{STITCH}" stroke-width="{n(h * .16)}" stroke-dasharray="7 5"/><path d="{shell}" fill="#3f86bd"/>{ribs}'
                f'<path d="M{n(x)} {n(top - r * 1.6)}v{n(-r * .3)}" stroke="{SAFFRON}" stroke-width="3"/>')

    def gate(x, y, w, h):
        a = w * .3
        return (f'<rect x="{x}" y="{y - h}" width="{w}" height="{h}" fill="{shade}"/><rect x="{x + 7}" y="{y - h + 7}" width="{w - 14}" height="{h}" fill="{STITCH}"/>'
                f'<rect x="{x + 7}" y="{y - h + 7}" width="{w - 14}" height="{h}" fill="url(#t)"/>'
                f'<path d="M{n(x + w / 2 - a)} {y}V{n(y - h * .5)}Q{n(x + w / 2 - a)} {n(y - h * .72)} {n(x + w / 2)} {n(y - h * .84)}Q{n(x + w / 2 + a)} {n(y - h * .72)} {n(x + w / 2 + a)} {n(y - h * .5)}V{y}Z" fill="{sand}"/>')

    def tower(x, y, w, h):
        rows = "".join(f'<path d="M{n(x - w / 2 * k)} {n(y - h * f)}h{n(w * k)}" stroke="{STITCH}" stroke-width="6" stroke-dasharray="6 4"/>' for f, k in ((.2, .95), (.45, .87), (.7, .78)))
        return (f'<path d="M{n(x - w / 2)} {y}L{n(x - w * .34)} {y - h}H{n(x + w * .34)}L{n(x + w / 2)} {y}Z" fill="{shade}"/>{rows}'
                f'<rect x="{n(x - w * .5)}" y="{y - h - 12}" width="{n(w)}" height="14" fill="{sand}"/>')

    y = 258
    out.append(f'<path d="M0 262C180 196 330 236 520 214S880 246 1060 210S1420 236 1600 200V420H0Z" fill="#3a59ad"/>')
    out.append(tower(1128, y, 30, 176) + gate(1156, y, 118, 128) + dome(1318, y, 46, 62) + gate(1370, y, 92, 100) + dome(1500, y, 34, 46) + tower(1550, y, 26, 150))
    out.append(f'<path d="M0 286C200 238 420 300 660 264S1100 236 1320 254S1520 262 1600 246V420H0Z" fill="{shade}"/>')
    out.append(f'<path d="M0 312C260 268 520 330 800 300S1300 276 1600 300V420H0Z" fill="{sand}"/>')
    for _ in range(70):  # tufts and stones
        x, yy = rnd.uniform(0, W), rnd.uniform(330, 412)
        s = (yy - 300) / 90
        if rnd.random() < .45:
            out.append(f'<path d="M{n(x)} {n(yy)}l{n(-9 * s)} {n(-10 * s)}M{n(x)} {n(yy)}l{n(-3 * s)} {n(-15 * s)}M{n(x)} {n(yy)}l{n(4 * s)} {n(-14 * s)}M{n(x)} {n(yy)}l{n(10 * s)} {n(-9 * s)}" stroke="{ink}" stroke-width="{n(1.4 * s + .8)}"/>')
        else:
            out.append(f'<path d="M{n(x)} {n(yy)}h{n(26 * s)}" stroke="{shade}" stroke-width="{n(2 * s + 1)}" stroke-linecap="round"/>')
    camels = [(900, MADDER), (700, SAFFRON), (500, STITCH), (300, MADDER)]
    for i, (x, colour) in enumerate(camels):
        load = (f'<path d="M72 60Q82 52 97 60L104 96Q86 104 66 96Z" fill="{colour}"/><path d="M72 60Q82 52 97 60L104 96Q86 104 66 96Z" fill="url(#t)"/><path d="M68 90Q86 98 103 90" fill="none" stroke="{CLOTH}" stroke-width="3" stroke-dasharray="4 3"/>')
        rider = (f'<path d="M70 62C68 40 74 22 84 20C95 22 100 42 97 62Z" fill="{MADDER}"/><circle cx="83" cy="13" r="8" fill="{shade}"/><path d="M73 10Q83 -6 93 10Q83 4 73 10Z" fill="{SAFFRON}"/>' if i == 1 else "")
        rope = f'<path d="M-62 74Q-30 78 6 42" fill="none" stroke="{ink}" stroke-width="1.6"/>' if i else ""
        out.append(f'<ellipse cx="{x - 86}" cy="368" rx="82" ry="5" fill="{shade}"/>' + at(x, 190, f'{rope}<path d="{CAMEL}" fill="{ink}"/><path d="{CAMEL}" fill="url(#t)" opacity=".7"/>{load}{rider}<circle cx="13" cy="37" r="1.8" fill="{CLOTH}"/>', scale="-1 1"))
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}"><defs>{THREAD}</defs>{"".join(out)}</svg>'


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, draw in (("suzani", suzani), ("plate", plate), ("band", band), ("caravan", caravan)):
        svg = draw()
        with open(os.path.join(OUT, name + ".svg"), "w", encoding="utf-8") as f:
            f.write(svg)
        print(f"{name}.svg: {len(svg) // 1024} KB")


if __name__ == "__main__":
    main()
