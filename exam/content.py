"""
Test files: loading, checking, and the views the browser may see.

A test file (content/<id>.json) holds its modules in order; each module holds its questions. `public_module` is the only
thing sent during a test and never carries an answer. `review` is sent after the last module is finished.
"""

import json
import os
import re
from fractions import Fraction

from . import figures, marking, markup

SECTIONS = {"rw": "Reading and Writing", "math": "Math"}
SKILLS = {  # skill: (section, area, name)
    "words-in-context": ("rw", "Craft and Structure", "Words in context"),
    "text-structure": ("rw", "Craft and Structure", "Text structure and purpose"),
    "cross-text": ("rw", "Craft and Structure", "Links between two texts"),
    "central-ideas": ("rw", "Information and Ideas", "Main idea and details"),
    "evidence-text": ("rw", "Information and Ideas", "Evidence from the text"),
    "evidence-data": ("rw", "Information and Ideas", "Evidence from data"),
    "inference": ("rw", "Information and Ideas", "Inference"),
    "boundaries": ("rw", "Standard English Conventions", "Sentence boundaries"),
    "form-sense": ("rw", "Standard English Conventions", "Grammar and usage"),
    "synthesis": ("rw", "Expression of Ideas", "Combining notes"),
    "transitions": ("rw", "Expression of Ideas", "Transitions"),
    "linear-one": ("math", "Algebra", "Linear equations in one variable"),
    "linear-two": ("math", "Algebra", "Linear equations in two variables"),
    "linear-functions": ("math", "Algebra", "Linear functions"),
    "systems": ("math", "Algebra", "Systems of equations"),
    "inequalities": ("math", "Algebra", "Linear inequalities"),
    "expressions": ("math", "Advanced Math", "Equivalent expressions"),
    "nonlinear-equations": ("math", "Advanced Math", "Nonlinear equations"),
    "nonlinear-functions": ("math", "Advanced Math", "Nonlinear functions"),
    "ratios": ("math", "Problem-Solving and Data Analysis", "Ratios, rates and units"),
    "percentages": ("math", "Problem-Solving and Data Analysis", "Percentages"),
    "one-variable-data": ("math", "Problem-Solving and Data Analysis", "One-variable data"),
    "two-variable-data": ("math", "Problem-Solving and Data Analysis", "Scatterplots and models"),
    "probability": ("math", "Problem-Solving and Data Analysis", "Probability"),
    "sampling": ("math", "Problem-Solving and Data Analysis", "Samples and margin of error"),
    "studies": ("math", "Problem-Solving and Data Analysis", "Judging studies"),
    "area-volume": ("math", "Geometry and Trigonometry", "Area and volume"),
    "lines-angles": ("math", "Geometry and Trigonometry", "Lines, angles and triangles"),
    "right-triangles": ("math", "Geometry and Trigonometry", "Right triangles and trigonometry"),
    "circles": ("math", "Geometry and Trigonometry", "Circles"),
}
LEVELS = ("easy", "medium", "hard")
LETTERS = ("A", "B", "C", "D")

FORMULAS = [
    ("Circle", r"$A = \pi r^2$, $C = 2\pi r$"),
    ("Rectangle", r"$A = lw$"),
    ("Triangle", r"$A = \frac{1}{2}bh$"),
    ("Right triangle with legs a and b", r"$c^2 = a^2 + b^2$"),
    ("Sides of a 30°, 60°, 90° triangle", r"$x$, $x\sqrt{3}$, $2x$"),
    ("Sides of a 45°, 45°, 90° triangle", r"$s$, $s$, $s\sqrt{2}$"),
    ("Box", r"$V = lwh$"),
    ("Cylinder", r"$V = \pi r^2 h$"),
    ("Sphere", r"$V = \frac{4}{3}\pi r^3$"),
    ("Cone", r"$V = \frac{1}{3}\pi r^2 h$"),
    ("Pyramid with a rectangular base", r"$V = \frac{1}{3}lwh$"),
    ("Full circle", r"$360\circ$, or $2\pi$ radians"),
    ("Angles of a triangle", r"add up to $180\circ$"),
]


def load(folder):
    tests = {}
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if name.endswith(".json"):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                test = json.load(f)
            problems = check(test)
            if problems:
                raise ValueError(f"{name}: " + "; ".join(problems[:5]))
            tests[test["id"]] = test
    return tests


# -- views -----------------------------------------------------------------------------------------------------------

def _table(t):
    head = "".join(f'<th scope="col">{markup.inline(c)}</th>' for c in t["head"])
    rows = "".join("<tr>" + f'<th scope="row">{markup.inline(r[0])}</th>' + "".join(f"<td>{markup.inline(c)}</td>" for c in r[1:]) + "</tr>"
                   for r in t["rows"])
    return (f'<div class="table-box"><table><caption>{markup.inline(t["caption"])}</caption>'
            f"<thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>")


def _stimulus(q):
    out = ""
    if q.get("table"):
        if not isinstance(q["table"], dict):
            raise markup.MarkupError("table: it must be written as { ... }")
        out += _table(q["table"])
    for name in figures.FIGURES:
        if q.get(name):
            out += figures.draw(name, q[name])
    out += "".join(f"<p>{markup.inline(p)}</p>" for p in q.get("passage", []))
    if q.get("notes"):
        out += f'<p>{markup.inline(q["notes_intro"])}</p><ul>' + "".join(f"<li>{markup.inline(n)}</li>" for n in q["notes"]) + "</ul>"
    return out


def summary(test):
    return {"id": test["id"], "title": test["title"], "questions": sum(len(m["questions"]) for m in test["modules"]),
            "minutes": round(sum(m["seconds"] for m in test["modules"]) / 60),
            "sections": [{"name": SECTIONS[m["section"]], "questions": len(m["questions"])} for m in test["modules"]]}


def public_question(q):
    return {
        "id": q["id"], "type": q["type"],
        "stimulus": _stimulus(q),
        "stem": markup.inline(q["stem"]),
        "options": [{"key": k, "html": markup.inline(q["options"][k])} for k in LETTERS] if q["type"] == "choice" else [],
    }


def public_module(test, index):
    m = test["modules"][index]
    return {
        "index": index, "of": len(test["modules"]), "section": m["section"], "title": SECTIONS[m["section"]],
        "seconds": m["seconds"], "questions": [public_question(q) for q in m["questions"]],
        "formulas": [{"name": n, "html": markup.inline(f)} for n, f in FORMULAS] if m["section"] == "math" else [],
    }


def score(test, answers):
    """(right, total) for the whole test."""
    questions = [q for m in test["modules"] for q in m["questions"]]
    return sum(marking.correct(q, answers.get(q["id"]) or "") for q in questions), len(questions)


def review(test, answers):
    """Everything the results page shows. `answers` maps question id to what the student gave."""
    items = []
    for m in test["modules"]:
        for n, q in enumerate(m["questions"], 1):
            _, area, name = SKILLS[q["skill"]]
            given = answers.get(q["id"]) or ""
            items.append({
                **public_question(q), "number": n, "section": SECTIONS[m["section"]], "area": area, "skill": name,
                "level": q["level"], "given": given, "correct": marking.correct(q, given),
                "answer": q["answer"] if q["type"] == "choice" else " or ".join(q["accept"]),
                "explanation": [markup.inline(p) for p in q["explanation"]],
                "why_wrong": [{"key": k, "html": markup.inline(q["why_wrong"][k])} for k in LETTERS if k in q.get("why_wrong", {})],
            })
    return {"title": test["title"], "total": len(items), "right": sum(i["correct"] for i in items), "items": items}


# -- checks ----------------------------------------------------------------------------------------------------------

def _words(q):
    """Length the way the exam counts it: a word is 6 characters."""
    text = " ".join(q.get("passage", []) + q.get("notes", []))
    return round(len(text) / 6)


def read(raw):
    """(test, problems) from the bytes of an uploaded file. Whatever is in it, the answer is a list of problems and not a crash."""
    try:
        test = json.loads(raw.decode("utf-8-sig"))
    except UnicodeDecodeError:
        return None, ["This is not a text file. Save it as JSON in UTF-8."]
    except json.JSONDecodeError as e:
        return None, [f"This is not valid JSON. Line {e.lineno}, column {e.colno}: {e.msg}."]
    except RecursionError:
        return None, ["This is not a test file."]
    problems = check(test)
    if not problems:
        try:  # draw all of it once, as a student would see it
            summary(test)
            for i in range(len(test["modules"])):
                public_module(test, i)
            review(test, {})
        except Exception as e:
            problems = [f"The test cannot be drawn ({type(e).__name__}: {e})."]
    return test, problems


def preview(q, section):
    """One question while it is being written: as much of it as can be drawn, and what is missing. For the admin page only."""
    try:
        problems = _check_question(q, section)
    except Exception as e:  # half a question may have any shape
        problems = [f"its shape is not right ({type(e).__name__}: {e})"]

    def drawn(make):
        try:
            return make()
        except Exception as e:
            if isinstance(e, markup.MarkupError) and not any(str(e) in p for p in problems):
                problems.append(f"cannot be drawn: {e}")
            return ""

    line = lambda text: drawn(lambda: markup.inline(text))  # noqa: E731
    options, why = (q.get(k) if isinstance(q.get(k), dict) else {} for k in ("options", "why_wrong"))
    accept, explanation = (q.get(k) if isinstance(q.get(k), list) else [] for k in ("accept", "explanation"))
    return {"problems": problems, "stimulus": drawn(lambda: _stimulus(q)), "stem": line(q.get("stem") or ""), "type": q.get("type"), "answer": q.get("answer"),
            "options": [{"key": k, "html": line(options.get(k) or ""), "why": line(why.get(k) or "")} for k in LETTERS] if q.get("type") == "choice" else [],
            "accept": " or ".join(str(a) for a in accept), "explanation": [line(p) for p in explanation]}


def taste():
    """The one question a visitor may try without an account. It is ours and it is in git, so its answer may be sent along."""
    with open(os.path.join(os.path.dirname(__file__), "taste.json"), encoding="utf-8") as f:
        q = json.load(f)
    problems = _check_question(q, "math")
    if problems:
        raise ValueError("taste.json: " + "; ".join(problems))
    return preview(q, "math")


def guide():
    """How to write a test file, for a person or for an AI that helps the owner. Made from the code, so that it is never out of date."""
    with open(os.path.join(os.path.dirname(__file__), "example.json"), encoding="utf-8") as f:
        example = f.read()
    skills = "\n".join(f"- `{k}` ({s}): {name}" for k, (s, _, name) in SKILLS.items())
    kinds = "\n".join(f'{s["name"]}:\n```json\n"{s["kind"]}": {json.dumps(s["code"], ensure_ascii=False)}\n```' for s in figures.STARTERS)
    with open(os.path.join(os.path.dirname(__file__), "guide.md"), encoding="utf-8") as f:
        return f.read().replace("{{SKILLS}}", skills).replace("{{FIGURES}}", kinds).replace("{{EXAMPLE}}", example.strip())


def test_id(test):
    """The id of a test that may be unfinished, or None."""
    found = test.get("id") if isinstance(test, dict) else None
    return found if isinstance(found, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,60}", found) else None


def question_ids(test):
    return [[q["id"] for q in m["questions"]] for m in test["modules"]]


def check(test):
    """Every problem in a test file, as plain sentences. An empty list means it may be used."""
    if not isinstance(test, dict):
        return ["the file must hold one test: { \"id\": ..., \"title\": ..., \"modules\": [...] }"]
    modules = test.get("modules") or []
    if not isinstance(modules, list) or not all(isinstance(m, dict) and isinstance(m.get("questions") or [], list) for m in modules):
        return ["modules must be a list, and each module needs a list of questions"]
    bad = []
    ids = set()
    for key in ("id", "title", "modules"):
        if not test.get(key):
            bad.append(f"{key} is missing")
    if not isinstance(test.get("title") or "", str) or len(test.get("title") or "") > 80:
        bad.append("title must be a text of up to 80 letters")
    if len(modules) > 9:
        bad.append("a test can have up to 9 modules")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,60}", str(test.get("id", ""))):
        bad.append("id must be lower-case letters, digits and hyphens")
    for m in modules:
        if m.get("section") not in list(SECTIONS):  # a list, because the value may be anything
            bad.append(f"unknown section {m.get('section')}")
            continue
        if not isinstance(m.get("seconds"), int) or m["seconds"] < 60:
            bad.append(f"{m['section']}: seconds must be a whole number of 60 or more")
        for q in m.get("questions") or []:
            if not isinstance(q, dict) or not isinstance(q.get("id"), str) or not 0 < len(q["id"]) <= 40:
                bad.append(f"{m['section']}: every question needs an id, a short text such as \"rw-01\"")
                continue
            try:
                bad += [f"{q['id']}: {p}" for p in _check_question(q, m["section"])]
            except Exception as e:  # a list where a text should be, and the like
                bad.append(f"{q['id']}: its shape is not right ({type(e).__name__}: {e})")
            if q.get("id") in ids:
                bad.append(f"{q['id']}: the id is used twice")
            ids.add(q.get("id"))
        if not m.get("questions"):
            bad.append(f"{m['section']}: no questions")
    return bad


def _check_question(q, section):
    bad = []
    for key in ("id", "type", "skill", "level", "stem", "explanation", "source"):
        if not q.get(key):
            bad.append(f"{key} is missing")
    if bad:
        return bad
    for key in ("passage", "notes", "explanation"):
        if not isinstance(q.get(key, []), list) or not all(isinstance(p, str) for p in q.get(key, [])):
            return [f"{key} must be a list of texts"]
    if q["skill"] not in SKILLS:
        return [f"unknown skill {q['skill']}"]
    if SKILLS[q["skill"]][0] != section:
        bad.append(f"skill {q['skill']} does not belong to {section}")
    if q["level"] not in LEVELS:
        bad.append(f"unknown level {q['level']}")
    if q["type"] == "choice":
        options = q.get("options") or {}
        if tuple(options) != LETTERS:
            return bad + ["options must be A, B, C, D in order"]
        if len(set(options.values())) != 4:
            bad.append("two options are the same")
        if q.get("answer") not in LETTERS:
            return bad + ["answer must be A, B, C or D"]
        if set(q.get("why_wrong") or {}) != set(LETTERS) - {q["answer"]}:
            bad.append("why_wrong must explain every wrong option and only those")
    elif q["type"] == "typed":
        if section != "math":
            bad.append("typed answers are for math only")
        try:
            values = {Fraction(a) for a in q.get("accept") or []}
        except ValueError:
            values = set()
        if not values or not all(marking.typed_correct(a, [a]) for a in q["accept"]):
            bad.append("accept must list answers a student can type")
    else:
        bad.append(f"unknown type {q['type']}")
    if section == "rw" and not 25 <= _words(q) <= 150:
        bad.append(f"the text is {_words(q)} words long; it must be 25 to 150")
    t = q.get("table")
    if isinstance(t, dict) and any(len(r) != len(t["head"]) for r in t["rows"]):
        bad.append("a table row has the wrong number of cells")
    try:
        public_question(q)
        for text in list(q["explanation"]) + list((q.get("why_wrong") or {}).values()):
            markup.inline(text)
    except (markup.MarkupError, KeyError) as e:
        bad.append(f"cannot be drawn: {e}")
    return bad
