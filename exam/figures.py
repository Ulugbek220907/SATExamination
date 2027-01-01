"""
Figures as code. A question file holds a few numbers, or a formula, and the server draws an SVG from them, so there are no
pictures to keep: a graph is some hundred bytes, and it stays sharp on every screen. See STARTERS for an example of each.

  graph    the xy-plane: curves by formula, lines, circles, shaded regions, points (a scatterplot is a graph with points only)
  bars     a bar graph, for one to three series        lines   a line graph, the same way
  shape    geometry: named points joined by lines, circles, angles and lengths
  drawing  anything else: SVG code, cleaned here, so that only shapes and text are left of it
"""

import hashlib
import html
import math
import re
import xml.etree.ElementTree as ET

from . import formula
from .markup import MarkupError, inline

MOST = 24  # lines of a grid in one direction


class FigureError(MarkupError):
    pass


def _need(fig, *keys):
    if not isinstance(fig, dict):
        raise FigureError("it must be written as { ... }")
    for key in keys:
        if fig.get(key) in (None, "", [], {}):
            raise FigureError("alt is missing: one sentence that says what the picture shows, for students who cannot see it" if key == "alt" else f"{key} is missing")


def _number(v, what="a value"):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise FigureError(f"{what} must be a number")
    return v


def _pair(v, what):
    if not isinstance(v, (list, tuple)) or len(v) != 2:
        raise FigureError(f"{what} must be two numbers, such as [-5, 5]")
    return _number(v[0], what), _number(v[1], what)


def _n(v):
    """A coordinate, short."""
    return f"{v:.1f}".rstrip("0").rstrip(".") if v % 1 else str(int(v))


def _label(v):
    """A number the way the exam prints it."""
    return f"{round(v, 6):,.10g}".replace("-", "−")


def _names(values):
    """What to write at the lines of an axis. Years have no comma: 2015, but 2,000 people."""
    years = all(v % 1 == 0 and 1500 <= v <= 2100 for v in values) and len(values) > 1
    return [(v, str(int(v)) if years else _label(v)) for v in values]


def _esc(text):
    return html.escape(str(text), quote=True)


def _open(w, h, alt, kind=""):
    return f'<svg class="graph{kind}" style="max-width:{round(w * 1.25)}px" viewBox="0 0 {_n(w)} {_n(h)}" role="img" aria-label="{_esc(alt)}">'


def _step(length):
    """1, 2, 5, 10, 20, ... whichever gives a grid that can be read; parts of 1 only for a very short axis."""
    power = 0 if length >= 4 else math.floor(math.log10(length)) - 1
    while True:
        for first in (1, 2, 5):
            if length / (first * 10 ** power) <= (16 if first * 10 ** power == 1 else 12):
                return first * 10 ** power
        power += 1


def _marks(start, end, step):
    first = math.ceil(start / step - 1e-9)
    last = math.floor(end / step + 1e-9)
    if last - first > MOST:
        raise FigureError(f"the grid would have {last - first} lines. Use a larger step")
    return [round(i * step, 9) for i in range(first, last + 1)]


# -- the xy-plane ------------------------------------------------------------------------------------------------------

class _Plane:
    def __init__(self, fig):
        (self.x0, self.x1), (self.y0, self.y1) = _pair(fig["x"], "x"), _pair(fig["y"], "y")
        if self.x0 >= self.x1 or self.y0 >= self.y1:
            raise FigureError("x and y go from the smaller number to the larger one")
        steps = fig.get("step") or [_step(self.x1 - self.x0), _step(self.y1 - self.y0)]
        sx, sy = _pair(steps, "step")
        if sx <= 0 or sy <= 0:
            raise FigureError("step must be larger than 0")
        self.xs, self.ys = _marks(self.x0, self.x1, sx), _marks(self.y0, self.y1, sy)
        self.ax, self.ay = min(max(0, self.x0), self.x1), min(max(0, self.y0), self.y1)  # where the axes stand
        wide = max((len(_label(v)) for v in self.xs), default=1) * 7 + 8
        cell = max(30, wide)
        self.ux, self.uy = cell / sx, 30 / sy
        names = fig.get("labels")
        if names is not None and (not isinstance(names, list) or len(names) != 2):
            raise FigureError("labels must be two texts: under the x-axis and beside the y-axis")
        self.names = names
        side = max((len(_label(v)) for v in self.ys), default=1) * 7 + 9 if self.ax == self.x0 else 16
        self.left = max(16, side) + (20 if names else 0)
        self.top = 16
        self.w = self.left + (self.x1 - self.x0) * self.ux + 18
        self.h = self.top + (self.y1 - self.y0) * self.uy + (26 if self.ay == self.y0 else 16) + (22 if names else 0)

    def px(self, x):
        return self.left + (x - self.x0) * self.ux

    def py(self, y):
        return self.top + (self.y1 - y) * self.uy

    def at(self, x, y):
        return f"{_n(self.px(x))} {_n(self.py(y))}"

    def has(self, x, y):
        e = 1e-9
        return self.x0 - e <= x <= self.x1 + e and self.y0 - e <= y <= self.y1 + e

    def frame(self):
        grid = [f'<path d="M{self.at(x, self.y0)}V{_n(self.py(self.y1))}"/>' for x in self.xs]
        grid += [f'<path d="M{self.at(self.x0, y)}H{_n(self.px(self.x1))}"/>' for y in self.ys]
        return (f'<g class="g-grid">{"".join(grid)}</g><path class="g-axis" d="M{self.at(self.x0, self.ay)}H{_n(self.px(self.x1))}'
                f'M{self.at(self.ax, self.y0)}V{_n(self.py(self.y1))}"/>')

    def numbers(self):
        """Drawn last, so that a curve never covers a number. Where the axes cross inside the plane, 0 and the ends stay free."""
        inner_x, inner_y = self.ax > self.x0, self.ay > self.y0
        out = [f'<text x="{_n(self.px(x))}" y="{_n(self.py(self.ay) + 17)}" text-anchor="middle">{name}</text>'
               for x, name in _names(self.xs) if not (inner_x and (x == self.ax or x in (self.x0, self.x1)))]
        out += [f'<text x="{_n(self.px(self.ax) - 5)}" y="{_n(self.py(y) + 4)}" text-anchor="end">{name}</text>'
                for y, name in _names(self.ys) if not (inner_y and (y == self.ay or y in (self.y0, self.y1)))]
        if self.names:
            mid = self.top + (self.y1 - self.y0) * self.uy / 2
            out.append(f'<text x="{_n((self.left + self.w - 18) / 2)}" y="{_n(self.h - 7)}" text-anchor="middle">{_esc(self.names[0])}</text>'
                       f'<text transform="translate(13 {_n(mid)}) rotate(-90)" text-anchor="middle">{_esc(self.names[1])}</text>')
        else:
            out.append(f'<text class="g-name" x="{_n(self.px(self.x1) - 2)}" y="{_n(self.py(self.ay) - 6)}" text-anchor="end">x</text>'
                       f'<text class="g-name" x="{_n(self.px(self.ax) + 7)}" y="{_n(self.py(self.y1) + 9)}">y</text>')
        return f'<g class="g-num">{"".join(out)}</g>'

    def curve(self, f, start, end):
        """The path of y = f(x) inside the plane, drawn right up to its edge, and broken where the function jumps."""
        fits = lambda y: y is not None and self.y0 <= y <= self.y1  # noqa: E731

        def edge(a, b):
            """Where the curve leaves: `a` is inside, `b` is not."""
            for _ in range(24):
                m = (a + b) / 2
                a, b = (m, b) if fits(f(m)) else (a, m)
            return a

        steps, parts, now, before = 400, [], [], None
        for i in range(steps + 1):
            x = start + (end - start) * i / steps
            y = f(x)
            if fits(y):
                if before is not None and not now:
                    e = edge(x, before)
                    now.append((e, f(e)))
                if now and abs(y - now[-1][1]) > (self.y1 - self.y0) * .6:  # a jump, not a line
                    parts.append(now)
                    now = []
                now.append((x, y))
            elif now:
                e = edge(before, x)
                parts.append(now + [(e, f(e))])
                now = []
            before = x
        parts = [p for p in parts + [now] if len(p) > 1]
        if not parts:
            raise FigureError("a curve is outside the part of the plane that is shown. Change x and y, or the formula")
        return "".join("M" + "L".join(self.at(x, y) for x, y in p) for p in parts), parts[-1][-1]


def _function(source):
    if isinstance(source, list):  # a polynomial's coefficients, highest power first
        numbers = [_number(c, "a coefficient") for c in source]

        def f(x):
            total = 0
            for c in numbers:
                total = total * x + c
            return total
        return f
    try:
        return formula.read(source)
    except formula.FormulaError as e:
        raise FigureError(str(e)) from None


def graph(fig):
    _need(fig, "x", "y", "alt")
    p = _Plane(fig)
    s, names = [_open(p.w, p.h, fig["alt"], " wide" if p.w > 380 else ""), p.frame()], []
    shades = fig.get("shade") or []
    for shade in shades if isinstance(shades, list) else [shades]:
        side = next((k for k in ("above", "below") if isinstance(shade, dict) and k in shade), None)
        if not side:
            raise FigureError('shade must be {"above": formula} or {"below": formula}')
        f, limit, top = _function(shade[side]), p.y1 if side == "above" else p.y0, []
        for i in range(161):
            x = p.x0 + (p.x1 - p.x0) * i / 160
            y = f(x)
            top.append((x, limit if y is None else min(max(y, p.y0), p.y1)))
        s.append(f'<path class="g-shade" d="M{"L".join(p.at(x, y) for x, y in top)}L{p.at(p.x1, limit)}L{p.at(p.x0, limit)}Z"/>')
    curves = list(fig.get("curves") or [])
    if fig.get("curve"):
        curves.insert(0, {"f": fig["curve"]})
    for c in curves:
        c = c if isinstance(c, dict) else {"f": c}
        if "f" in c:
            path, end = p.curve(_function(c["f"]), max(p.x0, _number(c.get("from", p.x0), "from")), min(p.x1, _number(c.get("to", p.x1), "to")))
        elif "x" in c:
            x = _number(c["x"], "x")
            if not p.has(x, p.y0):
                raise FigureError(f"the line x = {_label(x)} is outside the part of the plane that is shown")
            path, end = f"M{p.at(x, p.y0)}V{_n(p.py(p.y1))}", (x, p.y1)
        elif "circle" in c:
            if not isinstance(c["circle"], list) or len(c["circle"]) != 3:
                raise FigureError("circle must be [x of the centre, y of the centre, radius]")
            h, k, r = (_number(v, "circle") for v in c["circle"])
            if r <= 0 or not all(p.has(h + a, k + b) for a, b in ((r, 0), (-r, 0), (0, r), (0, -r))):
                raise FigureError("the circle does not fit in the part of the plane that is shown")
            rx, ry = _n(r * p.ux), _n(r * p.uy)
            path, end = f"M{p.at(h - r, k)}A{rx} {ry} 0 1 1 {p.at(h + r, k)}A{rx} {ry} 0 1 1 {p.at(h - r, k)}", (h + r * .7, k + r * .7)
        elif "through" in c:
            points = [_pair(v, "a point of a line") for v in c["through"]]
            if len(points) < 2 or not all(p.has(*v) for v in points):
                raise FigureError("through needs two or more points, all inside the part of the plane that is shown")
            path, end = "M" + "L".join(p.at(*v) for v in points), points[-1]
        else:
            raise FigureError('a curve is a formula, or has one of "f", "x", "circle", "through"')
        s.append(f'<path class="g-curve{" dash" if c.get("dashed") else ""}" d="{path}"/>')
        if c.get("name"):
            x, y = p.px(end[0]), p.py(end[1])
            right = x > p.w - 60
            names.append(f'<text class="g-tag" x="{_n(x - 8 if right else x + 7)}" y="{_n(max(y + 4, 14) + (16 if right and y < 40 else 0))}"'
                         f'{" text-anchor=" + chr(34) + "end" + chr(34) if right else ""}>{_esc(c["name"])}</text>')
    for point in fig.get("points") or []:
        open_, label = False, ""
        if isinstance(point, dict):
            open_, label, point = bool(point.get("open")), point.get("name", ""), point.get("at")
        elif isinstance(point, list) and len(point) == 3:
            label, point = point[2], point[:2]
        x, y = _pair(point, "a point")
        if not p.has(x, y):
            raise FigureError(f"the point ({_label(x)}, {_label(y)}) is outside the part of the plane that is shown")
        s.append(f'<circle class="g-dot{" open" if open_ else ""}" cx="{_n(p.px(x))}" cy="{_n(p.py(y))}" r="4"/>')
        if label:
            left = p.px(x) + 8 + 9 * len(str(label)) > p.w
            names.append(f'<text class="g-tag" x="{_n(p.px(x) + (-8 if left else 8))}" y="{_n(max(p.py(y) - 7, 13))}"{" text-anchor=" + chr(34) + "end" + chr(34) if left else ""}>{_esc(label)}</text>')
    return "".join(s) + p.numbers() + f'<g class="g-num">{"".join(names)}</g></svg>'


# -- bar graphs and line graphs ----------------------------------------------------------------------------------------

def _chart(fig, kind):
    """What both have: the axes, the lines to read values against, the names under them, and the key for two or three series."""
    _need(fig, "caption", "x", "y", "max", "step", "alt")
    if fig.get("items"):  # the short form: [name, value] pairs
        if not all(isinstance(i, list) and len(i) == 2 for i in fig["items"]):
            raise FigureError('items must be pairs, such as ["Mon", 20]')
        labels, series = [i[0] for i in fig["items"]], [{"name": "", "values": [i[1] for i in fig["items"]]}]
    else:
        _need(fig, "labels", "series")
        labels, series = fig["labels"], fig["series"]
    low, high, step = _number(fig.get("min", 0), "min"), _number(fig["max"], "max"), _number(fig["step"], "step")
    if high <= low or step <= 0:
        raise FigureError("max must be larger than min, and step larger than 0")
    if kind == "bars" and low:
        raise FigureError("a bar graph starts at 0, so it has no min")
    if len(labels) > MOST:
        raise FigureError(f"there can be up to {MOST} labels")
    if not 1 <= len(series) <= 3:
        raise FigureError("there can be one, two or three series")
    for one in series:
        _need(one, "values")
        if len(one["values"]) != len(labels):
            raise FigureError(f"there are {len(labels)} labels but {len(one['values'])} values")
        if len(series) > 1 and not one.get("name"):
            raise FigureError("each series needs a name when there are two or three")
        for v in one["values"]:
            if v is not None and not low <= _number(v) <= high:
                raise FigureError(f"{_label(v)} is outside the axis, which goes from {_label(low)} to {_label(high)}")
    marks = _marks(low, high, step)
    words = [str(name).split() or [""] for name in labels]
    slot = max([62, 26 + 24 * len(series) if kind == "bars" else 0] + [7 * len(w) + 12 for name in words for w in name])
    rows = []
    for name in words:  # a long name goes on two or three lines
        lines = [name[0]]
        for w in name[1:]:
            if len(lines[-1]) + 1 + len(w) <= (slot - 8) / 7:
                lines[-1] += " " + w
            else:
                lines.append(w)
        rows.append(lines)
    left, top, height = 30 + max(len(_label(v)) for v in marks) * 7, 14, 230
    under = 15 * max(len(r) for r in rows)
    w, h = left + slot * len(labels) + 10, top + height + under + 41

    def py(v):
        return top + height * (1 - (v - low) / (high - low))

    key = "" if len(series) < 2 else '<ul class="g-key">' + "".join(
        f'<li><svg viewBox="0 0 30 14" aria-hidden="true">' + (f'<rect class="g-bar s{i}" x="6" y="1" width="18" height="12"/>' if kind == "bars"
                                                             else f'<path class="g-curve s{i}" d="M0 7H30"/>{_mark(i, 15, 7)}') + f'</svg>{_esc(one["name"])}</li>'
        for i, one in enumerate(series)) + "</ul>"
    start = (f'<figure class="chart"><figcaption>{inline(fig["caption"])}</figcaption>{key}{_open(w, h, fig["alt"])}'
             f'<g class="g-grid">{"".join(f"""<path d="M{left} {_n(py(v))}H{w - 10}"/>""" for v in marks)}</g>')
    end = [f'<path class="g-axis" d="M{left} {top}V{top + height}H{w - 10}"/><g class="g-num">']
    end += [f'<text x="{left - 7}" y="{_n(py(v) + 4)}" text-anchor="end">{_label(v)}</text>' for v in marks]
    for i, lines in enumerate(rows):
        x = _n(left + slot * i + slot / 2)
        end.append(f'<text text-anchor="middle">{"".join(f"""<tspan x="{x}" y="{top + height + 18 + 15 * n}">{_esc(line)}</tspan>""" for n, line in enumerate(lines))}</text>')
    end.append(f'<text x="{_n((left + w - 10) / 2)}" y="{h - 8}" text-anchor="middle">{_esc(fig["x"])}</text>'
               f'<text transform="translate(13 {top + height / 2}) rotate(-90)" text-anchor="middle">{_esc(fig["y"])}</text></g></svg></figure>')
    return start, "".join(end), series, left, slot, py


def bars(fig):
    start, end, series, left, slot, py = _chart(fig, "bars")
    wide = (slot - 26) / len(series)
    out = [f'<rect class="g-bar s{n}" x="{_n(left + slot * i + 13 + wide * n)}" y="{_n(py(v))}" width="{_n(wide - (2 if len(series) > 1 else 0))}" height="{_n(py(0) - py(v))}"/>'
           for n, one in enumerate(series) for i, v in enumerate(one["values"]) if v is not None]
    return start + "".join(out) + end


def _mark(n, x, y):
    """The series differ in the shape of their marks too, so the graph is clear in black and white."""
    if n == 0:
        return f'<circle class="g-dot" cx="{_n(x)}" cy="{_n(y)}" r="4"/>'
    if n == 1:
        return f'<rect class="g-dot open" x="{_n(x - 4)}" y="{_n(y - 4)}" width="8" height="8"/>'
    return f'<path class="g-dot" d="M{_n(x)} {_n(y - 5)}L{_n(x + 5)} {_n(y + 4)}H{_n(x - 5)}Z"/>'


def lines(fig):
    start, end, series, left, slot, py = _chart(fig, "lines")
    out = []
    for n, one in enumerate(series):
        points, path, pen = [(left + slot * i + slot / 2, v) for i, v in enumerate(one["values"])], "", "M"
        for x, v in points:
            path += "" if v is None else f"{pen}{_n(x)} {_n(py(v))}"
            pen = "M" if v is None else "L"
        out.append(f'<path class="g-curve s{n}" d="{path}"/>' + "".join(_mark(n, x, py(v)) for x, v in points if v is not None))
    return start + "".join(out) + end


# -- geometry ----------------------------------------------------------------------------------------------------------

def _written(text):
    """Letters that stand for numbers are in italics, as in print: 2x, but not 5 cm."""
    return re.sub(r"(?<![a-zA-Z;&#])([a-z])(?![a-zA-Z;])", r'<tspan font-style="italic">\1</tspan>', _esc(text))


def shape(fig):
    _need(fig, "points", "alt")
    raw = {}
    for name, at in fig["points"].items():
        if not re.fullmatch(r"[A-Z][0-9']?", name):
            raise FigureError(f"the point {name}: name points A, B, C, or A1, B'")
        raw[name] = _pair(at, f"the point {name}")

    def read(text, count, what):
        found = re.findall(r"[A-Z][0-9']?", str(text))
        if len(found) != count or "".join(found) != text or any(n not in raw for n in found):
            raise FigureError(f"{what} \"{text}\" must name {count} of the points")
        return found

    circles = []
    for c in fig.get("circles") or []:
        if not isinstance(c, list) or len(c) != 2 or _number(c[1], "a radius") <= 0:
            raise FigureError('a circle is ["O", 5]: its centre and its radius')
        circles.append((read(c[0], 1, "the circle")[0], c[1]))
    xs = [x for x, _ in raw.values()] + [raw[o][0] + s * r for o, r in circles for s in (1, -1)]
    ys = [y for _, y in raw.values()] + [raw[o][1] + s * r for o, r in circles for s in (1, -1)]
    span_x, span_y = max(xs) - min(xs), max(ys) - min(ys)
    if not span_x and not span_y:
        raise FigureError("the points are all in one place")
    k = min(280 / (span_x or 1e-9), 230 / (span_y or 1e-9))
    pad = 34
    at = {n: (pad + (x - min(xs)) * k, pad + (max(ys) - y) * k) for n, (x, y) in raw.items()}
    w, h = span_x * k + 2 * pad, span_y * k + 2 * pad
    mx, my = sum(x for x, _ in at.values()) / len(at), sum(y for _, y in at.values()) / len(at)

    def unit(a, b):
        d = math.dist(a, b) or 1
        return (b[0] - a[0]) / d, (b[1] - a[1]) / d

    def text(x, y, words, kind="g-tag"):
        return f'<text class="{kind}" x="{_n(x)}" y="{_n(y + 5)}" text-anchor="middle">{words}</text>'

    s, words = [_open(w, h, fig["alt"])], []
    s += [f'<circle class="g-curve" cx="{_n(at[o][0])}" cy="{_n(at[o][1])}" r="{_n(r * k)}"/>' for o, r in circles]
    joined = {n: [] for n in at}  # which way the lines go from each point, to put its name where there is room
    for kind, dash in (("lines", ""), ("dashed", " dash")):
        for line in fig.get(kind) or []:
            a, b = read(line, 2, "the line")
            s.append(f'<path class="g-curve{dash}" d="M{_n(at[a][0])} {_n(at[a][1])}L{_n(at[b][0])} {_n(at[b][1])}"/>')
            joined[a].append(unit(at[a], at[b]))
            joined[b].append(unit(at[b], at[a]))
    for corner in fig.get("right") or []:
        a, v, b = read(corner, 3, "the right angle")
        (ax, ay), (bx, by), (x, y) = unit(at[v], at[a]), unit(at[v], at[b]), at[v]
        if abs(ax * bx + ay * by) > .02:
            raise FigureError(f"the angle {corner} is not a right angle with these points")
        s.append(f'<path class="g-thin" d="M{_n(x + ax * 13)} {_n(y + ay * 13)}L{_n(x + (ax + bx) * 13)} {_n(y + (ay + by) * 13)}L{_n(x + bx * 13)} {_n(y + by * 13)}"/>')
    for item in fig.get("angles") or []:
        if not isinstance(item, list) or len(item) != 2:
            raise FigureError('an angle is ["ABC", "30°"]: three points, the corner in the middle, and what to write')
        a, v, b = read(item[0], 3, "the angle")
        (ax, ay), (bx, by), (x, y) = unit(at[v], at[a]), unit(at[v], at[b]), at[v]
        half = math.acos(max(-1, min(1, ax * bx + ay * by))) / 2
        turn = 1 if ax * by - ay * bx > 0 else 0
        s.append(f'<path class="g-thin" d="M{_n(x + ax * 20)} {_n(y + ay * 20)}A20 20 0 0 {turn} {_n(x + bx * 20)} {_n(y + by * 20)}"/>')
        mid = unit((0, 0), (ax + bx, ay + by)) if half < 1.55 else (-ay, ax)
        far = min(70, max(34, 15 / max(math.sin(half), .05)))  # a narrow angle has room only further out
        words.append(text(x + mid[0] * far, y + mid[1] * far, _written(item[1])))
    for item in fig.get("sides") or []:
        if not isinstance(item, list) or len(item) != 2:
            raise FigureError('a side is ["AB", "5"]: its ends, and what to write')
        a, b = read(item[0], 2, "the side")
        x, y = (at[a][0] + at[b][0]) / 2, (at[a][1] + at[b][1]) / 2
        dx, dy = unit(at[a], at[b])
        out = (-dy, dx) if (-dy) * (x - mx) + dx * (y - my) >= 0 else (dy, -dx)  # the side away from the middle
        far = 13 + 3.2 * max(0, len(str(item[1])) - 1) * abs(out[0])
        words.append(text(x + out[0] * far, y + out[1] * far, _written(item[1])))
    hidden = set(fig.get("hide") or [])
    for name, (x, y) in at.items():
        if name in (fig.get("dots") or []):
            s.append(f'<circle class="g-dot" cx="{_n(x)}" cy="{_n(y)}" r="3.5"/>')
        if name in hidden:
            continue
        ways = joined[name]
        ox, oy = -sum(d[0] for d in ways), -sum(d[1] for d in ways)
        if math.hypot(ox, oy) < .1:  # in the middle of a line, or on none
            ox, oy = (-ways[0][1], ways[0][0]) if ways else (0, -1)
            if oy > 0:
                ox, oy = -ox, -oy
        d = math.hypot(ox, oy)
        words.append(text(x + ox / d * 16, y + oy / d * 16, _esc(name), "g-tag g-point"))
    note = f'<p class="g-note">{inline(fig["note"])}</p>' if fig.get("note") else ""
    return "".join(s) + f'<g class="g-num">{"".join(words)}</g></svg>{note}'


# -- SVG code ----------------------------------------------------------------------------------------------------------

TAGS = {"svg", "g", "path", "line", "polyline", "polygon", "rect", "circle", "ellipse", "text", "tspan", "defs", "marker", "clipPath",
        "linearGradient", "radialGradient", "stop", "pattern"}
DROPPED = {"title", "desc", "metadata"}  # the picture is described by alt
LOOK = {"fill", "fill-opacity", "fill-rule", "stroke", "stroke-width", "stroke-dasharray", "stroke-dashoffset", "stroke-linecap", "stroke-linejoin",
        "stroke-opacity", "stroke-miterlimit", "opacity", "font-size", "font-style", "font-weight", "text-anchor", "dominant-baseline", "alignment-baseline",
        "baseline-shift", "letter-spacing", "stop-color", "stop-opacity", "marker-start", "marker-mid", "marker-end", "clip-path", "clip-rule", "paint-order"}
ATTRIBUTES = LOOK | {"d", "x", "y", "x1", "y1", "x2", "y2", "cx", "cy", "r", "rx", "ry", "fx", "fy", "dx", "dy", "rotate", "width", "height", "points", "transform",
                     "viewBox", "preserveAspectRatio", "offset", "gradientUnits", "gradientTransform", "patternUnits", "patternTransform", "patternContentUnits",
                     "clipPathUnits", "markerWidth", "markerHeight", "refX", "refY", "orient", "markerUnits", "textLength", "id"}
MOST_SVG = 60_000


def drawing(fig):
    """
    SVG code from the file, rebuilt from the list above: whatever is not a shape or a text in it does not reach the page.
    Names inside it get a prefix of their own, because several drawings can stand on one page.
    """
    _need(fig, "svg", "alt")
    code = "\n".join(fig["svg"]) if isinstance(fig["svg"], list) else fig["svg"]
    if not isinstance(code, str) or len(code) > MOST_SVG:
        raise FigureError(f"svg must be a text of up to {MOST_SVG:,} letters")
    code = re.sub(r"<\?xml.*?\?>|<!--.*?-->", "", code, flags=re.S).strip()
    if "<!" in code or "<?" in code:
        raise FigureError("svg must start with <svg and hold only shapes and text")
    code = re.sub(r"&(?!amp;|lt;|gt;|quot;|apos;|#)(\w+);", lambda m: html.unescape(m[0]), code)
    try:
        root = ET.fromstring(code)
    except ET.ParseError as e:
        raise FigureError(f"the SVG code has a mistake in line {e.position[0]}, column {e.position[1] + 1}: {str(e).split(':')[0]}") from None
    prefix = "d" + hashlib.sha256(code.encode()).hexdigest()[:8] + "-"

    def value(name, v):
        v = v.strip()
        if name == "id":
            if not re.fullmatch(r"[\w.-]{1,60}", v):
                raise FigureError(f"the id \"{v[:30]}\" may hold letters, digits and hyphens")
            return prefix + v
        v = re.sub(r"url\(\s*['\"]?#([\w.-]+)['\"]?\s*\)", rf"url(#{prefix}\1)", v)
        if re.search(r"url\((?!#)|[<>\\]|script:|data:", v, re.I):
            raise FigureError(f"{name}=\"{v[:30]}\" points outside the drawing, which is not allowed")
        return v

    def write(node, depth):
        tag = node.tag.split("}")[-1]
        if tag in DROPPED:
            return ""
        if tag not in TAGS or depth > 30:
            raise FigureError("use attributes such as fill=\"none\" instead of a <style> block" if tag == "style"
                              else f"<{tag}> is not allowed in a drawing. Use shapes and text: {', '.join(sorted(TAGS - {'svg'}))}")
        found = {}
        for name, v in node.attrib.items():
            if name == "style":
                for part in v.split(";"):
                    key, _, one = part.partition(":")
                    if key.strip() in LOOK:
                        found[key.strip()] = value(key.strip(), one)
            elif name in ATTRIBUTES:
                found.setdefault(name, value(name, v))
        if depth == 0:
            found.pop("id", None)
            size = [re.fullmatch(r"\s*(\d+\.?\d*)(px)?\s*", found.pop(k, "")) for k in ("width", "height")]
            if "viewBox" not in found and all(size):
                found["viewBox"] = f"0 0 {size[0][1]} {size[1][1]}"
            box = re.split(r"[\s,]+", found.get("viewBox", ""))
            try:
                wide = float(box[2]) > 380 and float(box[3]) > 0 and len(box) == 4
            except (IndexError, ValueError):
                raise FigureError('the <svg> needs viewBox="0 0 width height"') from None
            start = f'<svg class="graph own{" wide" if wide else ""}" role="img" aria-label="{_esc(fig["alt"])}"'
        else:
            start = f"<{tag}"
        inside = "".join([html.escape(node.text or "")] + [write(child, depth + 1) + html.escape(child.tail or "") for child in node])
        if tag not in ("text", "tspan"):
            inside = re.sub(r">\s+<", "><", inside.strip())
        return start + "".join(f' {k}="{_esc(v)}"' for k, v in found.items()) + f">{inside}</{tag}>"

    if root.tag.split("}")[-1] != "svg":
        raise FigureError("svg must start with <svg")
    return write(root, 0)


FIGURES = {"graph": graph, "bars": bars, "lines": lines, "shape": shape, "drawing": drawing}


def draw(name, fig):
    try:
        return FIGURES[name](fig)
    except FigureError as e:
        raise FigureError(f"{name}: {e}") from None
    except (TypeError, AttributeError, KeyError, ValueError, IndexError, ArithmeticError) as e:
        if isinstance(e, MarkupError):
            raise FigureError(f"{name}: {e}") from None
        raise FigureError(f"{name}: something in it has the wrong shape. Compare it with the example") from None


# -- what the admin page offers to start from ----------------------------------------------------------------------------

STARTERS = [
    {"kind": "graph", "name": "Graph of a function", "code": {
        "x": [-5, 5], "y": [-4, 6], "curves": ["x^2 - 3"], "points": [[0, -3]],
        "alt": "A parabola that opens up, with its lowest point at (0, -3)."}},
    {"kind": "graph", "name": "Two lines", "code": {
        "x": [-5, 5], "y": [-5, 5], "curves": [{"f": "2x - 1", "name": "p"}, {"f": "-x + 2", "name": "q", "dashed": True}], "points": [[1, 1]],
        "alt": "Line p rises and line q falls. They cross at (1, 1)."}},
    {"kind": "graph", "name": "Inequality", "code": {
        "x": [-5, 5], "y": [-5, 5], "shade": {"below": "x + 1"}, "curves": [{"f": "x + 1", "dashed": True}],
        "alt": "The region below the dashed line y = x + 1 is shaded."}},
    {"kind": "graph", "name": "Circle in the xy-plane", "code": {
        "x": [-2, 8], "y": [-3, 7], "curves": [{"circle": [3, 2, 4]}], "points": [[3, 2]],
        "alt": "A circle with its centre at (3, 2) and a radius of 4."}},
    {"kind": "graph", "name": "Scatterplot", "code": {
        "x": [0, 10], "y": [0, 100], "step": [1, 10], "labels": ["Hours of practice", "Score"],
        "points": [[1, 22], [2, 35], [3, 38], [4, 52], [5, 55], [6, 68], [7, 71], [8, 84]], "curves": [{"f": "8.5x + 15"}],
        "alt": "Eight points rise from left to right, close to a line of best fit from (0, 15) to (10, 100)."}},
    {"kind": "table", "name": "Table", "code": {
        "caption": "Cost of a taxi ride", "head": ["Kilometres", "Cost (dollars)"], "rows": [["1", "5"], ["2", "7"], ["3", "9"]]}},
    {"kind": "bars", "name": "Bar graph", "code": {
        "caption": "Books borrowed in one week", "x": "Day", "y": "Books", "max": 60, "step": 20, "items": [["Mon", 20], ["Wed", 40], ["Fri", 60]],
        "alt": "Bar graph: Monday 20 books, Wednesday 40, Friday 60."}},
    {"kind": "bars", "name": "Bar graph, two series", "code": {
        "caption": "Visitors to two museums", "x": "Season", "y": "Visitors (thousands)", "max": 50, "step": 10, "labels": ["Spring", "Summer", "Autumn"],
        "series": [{"name": "Art museum", "values": [30, 45, 25]}, {"name": "History museum", "values": [20, 35, 40]}],
        "alt": "Art museum: 30, 45, 25 thousand. History museum: 20, 35, 40 thousand."}},
    {"kind": "lines", "name": "Line graph", "code": {
        "caption": "Average temperature", "x": "Month", "y": "Temperature (°C)", "max": 40, "step": 10, "labels": ["May", "June", "July", "Aug"],
        "series": [{"name": "City", "values": [22, 30, 36, 34]}, {"name": "Mountains", "values": [10, 16, 21, 20]}],
        "alt": "City: 22, 30, 36, 34 degrees. Mountains: 10, 16, 21, 20 degrees."}},
    {"kind": "shape", "name": "Triangle and other shapes", "code": {
        "points": {"A": [0, 0], "B": [4, 0], "C": [0, 3]}, "lines": ["AB", "BC", "CA"], "right": ["BAC"], "sides": [["AB", "4"], ["AC", "3"], ["BC", "x"]],
        "angles": [["ABC", "y°"]], "note": "Note: Figure not drawn to scale.", "alt": "A right triangle ABC with the right angle at A, AB = 4 and AC = 3."}},
    {"kind": "shape", "name": "Circle with lines", "code": {
        "points": {"O": [0, 0], "A": [5, 0], "B": [-3, 4]}, "circles": [["O", 5]], "lines": ["OA", "OB"], "dots": ["O"], "angles": [["AOB", "x°"]], "sides": [["OA", "5"]],
        "alt": "A circle with its centre at O, two radii OA and OB, and the angle AOB."}},
    {"kind": "drawing", "name": "Your own SVG code", "code": {
        "svg": "<svg viewBox=\"0 0 220 130\">\n  <rect x=\"20\" y=\"20\" width=\"180\" height=\"80\" fill=\"none\" stroke=\"black\" stroke-width=\"2\"/>\n"
               "  <text x=\"110\" y=\"120\" text-anchor=\"middle\" font-size=\"14\">12 cm</text>\n</svg>",
        "alt": "A rectangle that is 12 cm long."}},
]
