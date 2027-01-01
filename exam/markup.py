"""
Turns the light markup used in question files into safe HTML.

  $...$   maths, in a small part of LaTeX, becomes MathML (drawn by the browser itself: no library to download)
  *...*   italic
  ____    the blank to fill in
  [[...]] underlined, for a question about one sentence
  \\$      a dollar sign

Everything else is escaped, so a question file cannot inject HTML.
"""

import html
import re

SYMBOLS = {"le": "≤", "ge": "≥", "ne": "≠", "pi": "π", "theta": "θ", "cdot": "·", "times": "×", "pm": "±", "circ": "°",
           "angle": "∠", "approx": "≈"}
LETTERS = {"π", "θ"}
FUNCTIONS = ("sin", "cos", "tan")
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
    if t[1:] in FUNCTIONS and t[0] == "\\":
        return f'<mi>{t[1:]}</mi><mspace width="0.17em"/>'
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
    parts = str(text).replace(r"\$", "\0").split("$")
    if len(parts) % 2 == 0:
        raise MarkupError("a $ is not closed")
    out = []
    for i, part in enumerate(parts):
        if i % 2:
            out.append(tex(part))
            continue
        part = html.escape(part)
        part = re.sub(r"_{4,}", '<span class="blank"><span class="sr-only">blank</span></span>', part)
        part = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", part)
        out.append(re.sub(r"\[\[(.+?)\]\]", r"<u>\1</u>", part))
    return "".join(out).replace("\0", "$")
