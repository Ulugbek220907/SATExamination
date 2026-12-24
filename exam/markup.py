"""
Turns the light markup used in question files into safe HTML.

  $...$   maths, in a small part of LaTeX, becomes MathML (drawn by the browser itself: no library to download)
  *...*   italic
  ____    the blank to fill in

Everything else is escaped, so a question file cannot inject HTML.
"""

import html
import re

SYMBOLS = {"le": "≤", "ge": "≥", "ne": "≠", "pi": "π", "theta": "θ", "cdot": "·", "times": "×", "pm": "±", "circ": "°",
           "angle": "∠", "approx": "≈"}
LETTERS = {"π", "θ"}
TOKEN = re.compile(r"\\[a-zA-Z]+|\d+(?:[.,]\d+)*|[a-zA-Z]|\s+|.")


class MarkupError(ValueError):
    pass


def _tokens(tex):
    return [t for t in TOKEN.findall(tex) if not t.isspace()]


def _group(tokens):
    """The next item: a {...} group or a single token."""
    if not tokens:
        raise MarkupError("something is missing after a command, ^ or _")
    if tokens[0] != "{":
        return _atom(tokens)
    tokens.pop(0)
    out = _row(tokens, "}")
    return f"<mrow>{out}</mrow>"


def _atom(tokens):
    t = tokens.pop(0)
    if t == r"\frac":
        top = _group(tokens)
        return f"<mfrac>{top}{_group(tokens)}</mfrac>"
    if t == r"\sqrt":
        return f"<msqrt>{_group(tokens)}</msqrt>"
    if t.startswith("\\"):
        sign = SYMBOLS.get(t[1:])
        if not sign:
            raise MarkupError(f"unknown command {t}")
        return f"<mi>{sign}</mi>" if sign in LETTERS else f"<mo>{sign}</mo>"
    if t[0].isdigit():
        return f"<mn>{t}</mn>"
    if t.isalpha():
        return f"<mi>{t}</mi>"
    if t in "{}^_":
        raise MarkupError(f"unexpected {t}")
    if t in "()|":
        return f'<mo stretchy="false">{t}</mo>'
    return f"<mo>{'−' if t == '-' else html.escape(t)}</mo>"


def _row(tokens, end=None):
    out, sign = [], True  # sign: a minus here belongs to the number after it, so it stands close to it
    while tokens:
        if tokens[0] == end:
            tokens.pop(0)
            return "".join(out)
        if tokens[0] in ("^", "_"):
            if not out:
                raise MarkupError("nothing to raise or lower")
            tag = "msup" if tokens.pop(0) == "^" else "msub"
            out.append(f"<{tag}>{out.pop()}{_group(tokens)}</{tag}>")
            continue
        if sign and tokens[0] == "-":
            tokens.pop(0)
            out.append('<mo form="prefix" lspace="0" rspace="0">−</mo>')
            continue
        sign = tokens[0] in ("(", "=", ",", "<", ">", "|", r"\le", r"\ge", r"\ne")
        out.append(_atom(tokens))
    if end:
        raise MarkupError("a { is not closed")
    return "".join(out)


def tex(source):
    return f"<math displaystyle=\"true\"><mrow>{_row(_tokens(source))}</mrow></math>"


def inline(text):
    parts = str(text).split("$")
    if len(parts) % 2 == 0:
        raise MarkupError("a $ is not closed")
    out = []
    for i, part in enumerate(parts):
        if i % 2:
            out.append(tex(part))
            continue
        part = html.escape(part)
        part = re.sub(r"_{4,}", '<span class="blank"><span class="sr-only">blank</span></span>', part)
        out.append(re.sub(r"\*([^*]+)\*", r"<em>\1</em>", part))
    return "".join(out)


# -- graphs ----------------------------------------------------------------------------------------------------------

def graph(fig):
    """An xy-plane with one curve, drawn as SVG. `curve` holds a polynomial's coefficients, highest power first."""
    x0, x1 = fig["x"]
    y0, y1 = fig["y"]
    unit, pad = 30, 16
    w, h = (x1 - x0) * unit + 2 * pad, (y1 - y0) * unit + 2 * pad

    def px(x):
        return pad + (x - x0) * unit

    def py(y):
        return pad + (y1 - y) * unit

    def f(x):
        total = 0
        for c in fig["curve"]:
            total = total * x + c
        return total

    s = [f'<svg class="graph" viewBox="0 0 {w} {h}" role="img" aria-label="{html.escape(fig["alt"], quote=True)}">', '<g class="g-grid">']
    s += [f'<path d="M{px(x)} {py(y0)}V{py(y1)}"/>' for x in range(x0, x1 + 1)]
    s += [f'<path d="M{px(x0)} {py(y)}H{px(x1)}"/>' for y in range(y0, y1 + 1)]
    s.append(f'</g><path class="g-axis" d="M{px(x0)} {py(0)}H{px(x1)}M{px(0)} {py(y0)}V{py(y1)}"/>')
    nums = [f'<text x="{px(x)}" y="{py(0) + 17}" text-anchor="middle">{str(x).replace("-", "−")}</text>' for x in range(x0 + 1, x1) if x]
    nums += [f'<text x="{px(0) - 5}" y="{py(y) + 4}" text-anchor="end">{str(y).replace("-", "−")}</text>' for y in range(y0 + 1, y1) if y]
    nums.append(f'<text class="g-name" x="{px(x1) - 2}" y="{py(0) - 6}" text-anchor="end">x</text>'
             f'<text class="g-name" x="{px(0) + 7}" y="{py(y1) + 9}">y</text>')
    steps = 240
    points, started = [], False
    for i in range(steps + 1):
        x = x0 + (x1 - x0) * i / steps
        y = f(x)
        if y0 <= y <= y1:
            points.append(f"{'L' if started else 'M'}{px(x):.1f} {py(y):.1f}")
            started = True
        else:
            started = False
    s.append(f'<path class="g-curve" d="{"".join(points)}"/>')
    s += [f'<circle class="g-dot" cx="{px(x)}" cy="{py(y)}" r="4"/>' for x, y in fig.get("points", [])]
    s.append('<g class="g-num">' + "".join(nums) + "</g></svg>")  # last, so the curve never covers a number
    return "".join(s)
