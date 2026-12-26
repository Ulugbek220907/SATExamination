#!/usr/bin/env python3
"""
Draws the site's ornament into public/img/. Everything comes from the geometry below, in the manner of Uzbek suzani
embroidery, Rishtan plates and tile work; nothing is traced from anyone's artwork. To change a picture, change this file
and run it again. The caravan (caravan*.webp) is not from here: the owner made it with Google Flow, and its sky is cut out.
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
            + "".join(at(x, y, bird(side)) for x, y, side in birds))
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


# -- one-colour bands, from TestDay (same owner). The site uses them as CSS masks, so one file is any colour. ----------

def f(x, places=1):
    s = f"{x:.{places}f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def smooth_path(points):
    """A closed smooth outline through the midpoints of a polygon (quadratic curves)."""
    n = len(points)
    mids = [((points[i][0] + points[(i + 1) % n][0]) / 2, (points[i][1] + points[(i + 1) % n][1]) / 2) for i in range(n)]
    d = f"M{f(mids[-1][0])},{f(mids[-1][1])}"
    for i in range(n):
        d += f"Q{f(points[i][0])},{f(points[i][1])} {f(mids[i][0])},{f(mids[i][1])}"
    return d + "Z"


def ribbon(center, widths):
    """The outline of a stroke of varying width along a centre line (a list of points), as a polygon."""
    n = len(center)
    left, right = [], []
    for i, (x, y) in enumerate(center):
        x0, y0 = center[max(i - 1, 0)]
        x1, y1 = center[min(i + 1, n - 1)]
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy) or 1
        nx, ny = -dy / length, dx / length
        w = widths[i] / 2
        left.append((x + nx * w, y + ny * w))
        right.append((x - nx * w, y - ny * w))
    return left + right[::-1]


def lerp(a, b, t):
    return a + (b - a) * t


def spiral(cx, cy, r0, r1, theta0, turns, n, direction):
    """Points of a spiral about (cx, cy) from radius r0 to r1 (angles in degrees, screen space, y down)."""
    pts = []
    for i in range(n + 1):
        t = i / n
        r = r0 * (r1 / r0) ** t
        th = math.radians(theta0) + direction * 2 * math.pi * turns * t
        pts.append((cx + r * math.cos(th), cy + r * math.sin(th)))
    return pts


def vine_leaf(x0, y0, ang, length, width, n=10):
    """A pointed leaf growing from (x0, y0) in direction `ang` degrees."""
    a = math.radians(ang)
    pts, ws = [], []
    for i in range(n + 1):
        t = i / n
        pts.append((x0 + length * t * math.cos(a), y0 + length * t * math.sin(a)))
        ws.append(width * (math.sin(math.pi * min(1, t * 0.96 + 0.02)) ** 0.85))
    return ribbon(pts, ws)


def poly_path(points):
    return "M" + "L".join(f"{f(x)},{f(y)}" for x, y in points) + "Z"


def islimi(P=104.0, H=92.0, A=8.0, stem_w=4.0, R=17.0, leaf_len=22.0, leaf_w=10.0):
    """A scrolling vine: a wave with a curl at each crest and trough and leaves where it crosses the middle."""
    yM = H / 2
    step = 4.0
    xs = [-12 + i * step for i in range(int((P + 24) / step) + 1)]
    stem = [(x, yM - A * math.sin(2 * math.pi * x / P)) for x in xs]

    def curl(xc, up):
        yc = yM - A if up else yM + A
        cy = yc - R if up else yc + R
        pts = spiral(xc, cy, R, 3.4, 90 if up else -90, 2.0, 30, direction=-1 if up else 1)
        ws = [lerp(stem_w * 1.2, 1.1, (i / (len(pts) - 1)) ** 0.85) for i in range(len(pts))]
        return ribbon(pts, ws)

    shapes = [ribbon(stem, [stem_w] * len(stem)), curl(P / 4, True), curl(3 * P / 4, False)]
    for x0, sgn in ((0.0, 1), (P / 2, -1)):
        pair = [vine_leaf(x0, yM, -sgn * 52, leaf_len, leaf_w), vine_leaf(x0, yM, sgn * 128, leaf_len * 0.8, leaf_w * 0.8)]
        shapes += pair
        if x0 == 0.0:
            # These leaves grow past the tile's edge: draw them again one tile over so the part that spills
            # over arrives on the other edge and the repeat has no join.
            shapes += [[(x + dx, y) for x, y in pts] for pts in pair for dx in (-P, P)]
    return P, H, f'<path fill="FILL" d="{"".join(smooth_path(s) for s in shapes)}"/>'


def star_points(cx, cy, R, rot=0.0, inner=0.7654):
    pts = []
    for k in range(16):
        ang = math.radians(-90 + rot + k * 22.5)
        rad = R if k % 2 == 0 else R * inner
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    return pts


def girih_row(W=56.0, H=44.0):
    """A row of eight-point stars of tile work, each with a smaller star cut into it, joined by lozenges."""
    cx, cy = W / 2, H / 2
    star = poly_path(star_points(cx, cy, 19.5))
    hole = poly_path(star_points(cx, cy, 10.0, rot=22.5))
    dot = f'<circle cx="{f(cx)}" cy="{f(cy)}" r="3"/>'
    loz = "".join(f'<path d="M{f(x)},{f(cy - 7)}L{f(x + 4)},{f(cy)}L{f(x)},{f(cy + 7)}L{f(x - 4)},{f(cy)}Z"/>' for x in (0.0, W))
    return W, H, f'<path fill="FILL" fill-rule="evenodd" d="{star}{hole}"/><g fill="FILL">{dot}{loz}</g>'


def key_row(W=48.0, H=30.0, sw=3.4):
    """A key meander (a stepped line that runs on and on)."""
    d = f"M-4,{H - 4} H4 V4 H{W - 4} V{H - 12} H14 V12 H{W - 14} V{H - 4} H{W + 4}"
    return W, H, f'<path d="{d}" fill="none" stroke="FILL" stroke-width="{sw}" stroke-linejoin="miter" stroke-linecap="butt"/>'


def arches_row(W=36.0, H=16.0):
    """A row of pointed (ogee) arches along the top, solid below: the silhouette of a gate or a wall top."""
    d = (f"M0,{H} L0,{H - 3} C0,{H - 7.8} 9,{H - 8.6} 12.2,{H - 12} C14.6,{H - 14.5} 16.6,{H - 15.4} {W / 2},{H - 16} "
         f"C{W - 16.6},{H - 15.4} {W - 14.6},{H - 14.5} {W - 12.2},{H - 12} C{W - 9},{H - 8.6} {W},{H - 7.8} {W},{H - 3} L{W},{H}Z")
    return W, H, f'<path fill="FILL" d="{d}"/>'


def lattice(W=120.0):
    """An all-over tile of eight-point stars and the crosses between them, in thin lines."""
    star = lambda x, y, r: poly_path(star_points(x, y, r))
    c = W / 2
    big = star(c, c, W * .47) + star(c, c, W * .2)
    rays = "".join(f"M{f(c + W * .2 * math.cos(a))},{f(c + W * .2 * math.sin(a))}L{f(c + W * .36 * math.cos(a))},{f(c + W * .36 * math.sin(a))}"
                   for a in (math.radians(22.5 + 45 * i) for i in range(8)))
    corner = "".join(star(x, y, W * .15) for x in (0, W) for y in (0, W))
    joins = f"M{f(W * .47 + c)},{f(c)}H{f(W)}M{f(c - W * .47)},{f(c)}H0M{f(c)},{f(W * .47 + c)}V{f(W)}M{f(c)},{f(c - W * .47)}V0"
    return W, W, f'<path d="{big}{rays}{corner}{joins}" fill="none" stroke="FILL" stroke-width="1.5"/>'


def medallion():
    """The great round flower of a suzani: rings of petals, flames and a corded edge."""
    out = [ring(petal(490, 62, 330), 20, MADDER), ring(petal(490, 62, 330), 20, "url(#t)"), ring(petal(462, 30, 372), 20, SAFFRON),
           ring(petal(470, 14, 352), 20, LEAF, 9), f'<circle r="352" fill="{CLOTH}"/>',
           f'<circle r="338" fill="none" stroke="{MADDER}" stroke-width="12"/><circle r="338" fill="none" stroke="{NIGHT}" stroke-width="12" stroke-dasharray="13 15"/>']
    out += [f'<g transform="rotate({30 * i}) translate(0 -262)">{tulip(46, MADDER, LAPIS) if i % 2 else pomegranate(44, WINE, LEAF)}</g>' for i in range(12)]
    out.append(rosette(202, STITCH, MADDER, SAFFRON, 12))
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-500 -500 1000 1000"><defs>{THREAD}</defs>{"".join(out)}</svg>'


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, draw in (("suzani", suzani), ("plate", plate), ("band", band), ("medallion", medallion)):
        svg = draw()
        with open(os.path.join(OUT, name + ".svg"), "w", encoding="utf-8") as fh:
            fh.write(svg)
        print(f"{name}.svg: {len(svg) // 1024} KB")
    for name, draw in (("girih", girih_row), ("islimi", islimi), ("key", key_row), ("arches", arches_row), ("lattice", lattice)):
        w, h, body = draw()
        with open(os.path.join(OUT, name + ".svg"), "w", encoding="utf-8") as fh:
            fh.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {f(w)} {f(h)}" width="{f(w)}" height="{f(h)}">{body.replace("FILL", "#000")}</svg>')


if __name__ == "__main__":
    main()
