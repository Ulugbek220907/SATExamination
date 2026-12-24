"""Marking. A typed answer is compared by value, not by text, so 7.5, 15/2 and 30/4 are the same answer."""

import re
from fractions import Fraction

# At most 5 characters, or 6 with a minus sign: digits, one decimal point or one slash.
ENTRY = re.compile(r"-?(?:\d+/\d+|\d+\.?\d*|\.\d+)")
MAX_CHARS = 5


def parse(text):
    """The value of a typed answer, or None if it cannot be read as a number."""
    text = str(text).strip().replace("−", "-")
    if not ENTRY.fullmatch(text) or len(text.lstrip("-")) > MAX_CHARS:
        return None
    if "/" in text:
        top, bottom = text.split("/")
        return Fraction(int(top), int(bottom)) if int(bottom) else None
    return Fraction(text if text[-1] != "." else text[:-1])


def typed_correct(entry, accepted):
    value = parse(entry)
    if value is None:
        return False
    text = str(entry).strip().replace("−", "-")
    for key in accepted:
        exact = Fraction(key)
        if value == exact:
            return True
        # A decimal that does not fit may be rounded or cut, but only when it fills the whole field.
        if "." in text and len(text.lstrip("-")) == MAX_CHARS:
            scale = 10 ** len(text.split(".")[1])
            size, wanted = abs(exact) * scale, abs(value) * scale
            if (value < 0) == (exact < 0) and wanted in (int(size), int(size + Fraction(1, 2))):
                return True
    return False


def correct(question, answer):
    if answer in (None, ""):
        return False
    if question["type"] == "typed":
        return typed_correct(answer, question["accept"])
    return answer == question["answer"]
