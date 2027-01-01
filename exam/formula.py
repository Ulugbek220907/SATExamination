"""Reads a formula in x, such as "x^2 - 4x + 3" or "3 * 2^x", and gives back a function. Nothing in the text is ever run as code."""

import math
import re

FUNCTIONS = {"sqrt": math.sqrt, "abs": abs, "sin": math.sin, "cos": math.cos, "tan": math.tan, "ln": math.log, "log": math.log10, "exp": math.exp}
NAMES = {"pi": math.pi, "e": math.e}
TOKEN = re.compile(r"\s*(\d+\.?\d*|\.\d+|[a-zA-Z]+|[-+*/^()|])")


class FormulaError(ValueError):
    pass


def _tokens(text):
    text = re.sub(r"^\s*(y|[a-z]\(x\))\s*=", "", text.replace("−", "-").replace("·", "*").replace("π", "pi").replace("²", "^2").replace("³", "^3"))
    out, at = [], 0
    while text[at:].strip():
        found = TOKEN.match(text, at)
        if not found:
            raise FormulaError(f"\"{text[at:].strip()[0]}\" cannot be used in a formula")
        word, at = found[1], found.end()
        if word[0].isalpha() and word not in FUNCTIONS and word not in NAMES and word != "x":
            raise FormulaError(f"\"{word}\" is not known in a formula. Use x, numbers, {', '.join(FUNCTIONS)}, pi and e")
        out.append(word)
    return out


class _Reader:
    def __init__(self, tokens):
        self.left, self.bars = tokens, 0

    def next(self):
        return self.left[0] if self.left else ""

    def take(self, wanted=None):
        if not self.left or (wanted and self.left[0] != wanted):
            raise FormulaError(f"the formula needs {wanted or 'something more'}" + (f" before \"{self.left[0]}\"" if self.left else " at the end"))
        return self.left.pop(0)

    def sum(self):
        total = self.product()
        while self.next() in ("+", "-"):
            total = self.join(self.take(), total, self.product())
        return total

    def product(self):
        total = self.signed()
        while True:
            t = self.next()
            if t in ("*", "/"):
                total = self.join(self.take(), total, self.signed())
            elif t and (t[0].isalnum() or t[0] in ".(" or (t == "|" and not self.bars)):  # 2x, 3(x + 1), 2|x|
                total = self.join("*", total, self.power())
            else:
                return total

    def signed(self):
        if self.next() == "-":
            self.take()
            inner = self.signed()
            return lambda x: -inner(x)
        return self.power()

    def power(self):
        base = self.atom()
        if self.next() != "^":
            return base
        self.take()
        return self.join("^", base, self.signed())

    def atom(self):
        t = self.take()
        if t == "(":
            bars, self.bars = self.bars, 0
            inner = self.sum()
            self.take(")")
            self.bars = bars
            return inner
        if t == "|":
            self.bars += 1
            inner = self.sum()
            self.take("|")
            self.bars -= 1
            return lambda x: abs(inner(x))
        if t == "x":
            return lambda x: x
        if t in FUNCTIONS:
            f, inner = FUNCTIONS[t], self.atom()
            return lambda x: f(inner(x))
        if t in NAMES or t[0].isdigit() or t[0] == ".":
            value = NAMES[t] if t in NAMES else float(t)
            return lambda x: value
        raise FormulaError(f"\"{t}\" is not expected there")

    @staticmethod
    def join(sign, a, b):
        return {"+": lambda x: a(x) + b(x), "-": lambda x: a(x) - b(x), "*": lambda x: a(x) * b(x), "/": lambda x: a(x) / b(x),
                "^": lambda x: a(x) ** b(x)}[sign]


def read(text):
    """A function of x that gives a number, or None where the formula has no value there."""
    if not isinstance(text, str) or not 0 < len(text) <= 120:
        raise FormulaError("a formula is a text of up to 120 letters")
    reader = _Reader(_tokens(text))
    inner = reader.sum()
    if reader.left:
        raise FormulaError(f"\"{reader.left[0]}\" is not expected there")

    def f(x):
        try:
            y = inner(x)
        except (ArithmeticError, ValueError):
            return None
        return float(y) if isinstance(y, (int, float)) and math.isfinite(y) else None
    return f
