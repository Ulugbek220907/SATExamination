#!/usr/bin/env python3
"""All automated tests. Uses its own small test, so it runs without the real questions."""

import asyncio
import base64
import hashlib
import http.server
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.parse

import tornado.testing

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import server  # noqa: E402
from exam import content, figures, formula, marking, markup, signin, store  # noqa: E402

TEXT = "This passage exists only for the automated tests. It is long enough to pass the length check, because it goes on for a while " \
       "and says nothing at all about anything, which is all that is asked of it."


def choice(qid, skill, **more):
    return {"id": qid, "type": "choice", "skill": skill, "level": "easy", "stem": "Pick two.", "options": {"A": "one", "B": "two", "C": "three", "D": "four"},
            "answer": "B", "explanation": ["SECRET-WHY"], "why_wrong": {k: "SECRET-WRONG" for k in "ACD"}, "source": "SECRET-SOURCE", **more}


def fixture():
    return {"id": "t", "title": "T", "modules": [
        {"section": "rw", "seconds": 120, "questions": [choice("r1", "inference", passage=[TEXT]), choice("r2", "boundaries", passage=[TEXT])]},
        {"section": "math", "seconds": 120, "questions": [
            {"id": "m1", "type": "typed", "skill": "systems", "level": "hard", "stem": "$k$?", "accept": ["15/2"], "explanation": ["SECRET-WHY"], "source": "s"}]},
    ]}


class Marking(unittest.TestCase):
    def test_equal_values(self):
        for entry in ("7.5", "15/2", "30/4", "7.50", " 7.5 "):
            self.assertTrue(marking.typed_correct(entry, ["15/2"]), entry)
        for entry in ("", "7", "-7.5", "75", "15/0", "7.5.0", "1e1", "abc", "15/2/1", "7.5000"):
            self.assertFalse(marking.typed_correct(entry, ["15/2"]), entry)

    def test_long_decimals(self):
        for entry in ("2/3", ".6666", ".6667", "0.666", "0.667"):
            self.assertTrue(marking.typed_correct(entry, ["2/3"]), entry)
        for entry in (".66", "0.67", ".67", "0.665", "-.666", "0.668"):
            self.assertFalse(marking.typed_correct(entry, ["2/3"]), entry)
        for entry in ("-.333", "-0.333", "-1/3"):
            self.assertEqual(marking.typed_correct(entry, ["-1/3"]), entry != "-.333", entry)
        self.assertTrue(marking.typed_correct("4", ["4"]) and marking.typed_correct("4.", ["4"]))


class Markup(unittest.TestCase):
    def test_no_html_gets_in(self):
        for text in ("<script>x</script>", "$<img>$", '*"<b>*'):
            out = markup.inline(text)
            self.assertNotRegex(out, r"<(script|img|b)\b")

    def test_underline_and_bars(self):
        self.assertEqual(markup.inline("a [[b <i>]] c"), "a <u>b &lt;i&gt;</u> c")
        svg = figures.bars({"caption": "<b>", "x": "Time", "y": "%", "max": 60, "step": 20, "items": [["1 <h>", 30]], "alt": '"x"'})
        self.assertEqual((svg.count("<rect"), svg.count("<b>"), svg.count("<h>")), (1, 0, 0))
        self.assertIn('height="115"', svg)  # half of the axis

    def test_maths(self):
        self.assertIn("<mfrac><mrow><mn>1</mn></mrow><mrow><mn>2</mn></mrow></mfrac>", markup.inline(r"$\frac{1}{2}$"))
        self.assertIn("<mi>sin</mi>", markup.inline(r"$\sin A$"))
        self.assertIn("<msup><mi>x</mi><mn>2</mn></msup>", markup.inline("$x^2$"))
        for bad in ("$x", r"$\frac{1$", r"$\nope$", "$^2$"):
            with self.assertRaises(markup.MarkupError):
                markup.inline(bad)


class Figures(unittest.TestCase):
    """Pictures are drawn from code, and nothing but a picture comes out."""

    def test_formulas(self):
        cases = {"x^2 - 4x + 3": (5, 8), "-x^2": (3, -9), "y = 3 * 2^x": (3, 24), "2(x+1)(x-1)": (3, 16), "|x - 5|": (2, 3), "2|x|x": (-2, -8), "sqrt(x)/2": (16, 2),
                 "f(x) = 1/2x": (6, 3), "2^-x": (1, .5), "x²": (3, 9), "sin(pi/2) + x": (0, 1), "||x| - 3|": (1, 2), "2^3^x": (2, 512)}
        for text, (x, y) in cases.items():
            self.assertAlmostEqual(formula.read(text)(x), y, msg=text)
        for text in ("1/x", "ln(x)", "x^-1", "9^9^9^9^9"):
            self.assertIsNone(formula.read(text)(0), text)
        for text in ("", "x +", "(x", "x)", "|x", "y", "import os", "__import__('os')", "x = 2", "2 3 @", "x" * 200, 7, None):
            with self.assertRaises(formula.FormulaError, msg=text):
                formula.read(text)

    def test_every_starter_is_drawn(self):
        for s in figures.STARTERS:
            q = {"id": "q", "type": "typed", "skill": "systems", "level": "easy", "stem": "?", "accept": ["1"], "explanation": ["e"], "source": "s", s["kind"]: s["code"]}
            out = content.preview(q, "math")
            self.assertEqual(out["problems"], [], s["name"])
            self.assertRegex(out["stimulus"], "<svg|<table")
            self.assertLess(len(json.dumps(s["code"])), 400)  # a picture of the same would be a hundred times larger

    def test_the_curve_is_where_it_should_be(self):
        """The points are at the right numbers, and the curve goes up to the edge of the plane and not past it."""
        svg = figures.graph({"x": [-5, 5], "y": [-4, 6], "curves": ["x^2 - 3"], "points": [[0, -3]], "alt": "a"})
        self.assertIn('cx="166" cy="286"', svg)  # 5 and 9 squares of 30 from the edge of 16
        path = re.search(r'class="g-curve" d="M([^"]+)"', svg)[1]
        points = [tuple(map(float, p.split())) for p in path.split("L")]
        self.assertTrue(all(abs((286 - y) / 30 - ((x - 166) / 30) ** 2) < .02 for x, y in points))
        self.assertEqual((points[0][1], points[-1][1]), (16, 16))
        self.assertEqual(figures.graph({"x": [-5, 5], "y": [-4, 4], "curves": ["1/x"], "alt": "a"}).count("M"), 2 + 11 + 9 + 2)  # two branches, never joined

    def test_mistakes_are_named(self):
        graph = {"x": [-5, 5], "y": [-5, 5], "alt": "a"}
        for kind, fig, message in (
                ("graph", {**graph, "alt": ""}, "alt is missing"), ("graph", {**graph, "curves": ["x +"]}, "something more"), ("graph", {**graph, "curves": ["x + 90"]}, "outside"),
                ("graph", {**graph, "points": [[9, 9]]}, "outside"), ("graph", {**graph, "x": [0, 1e9], "step": [1, 1]}, "larger step"), ("graph", {**graph, "x": [5, -5]}, "smaller number"),
                ("graph", {**graph, "x": [-1e308, 1e308]}, "graph: "), ("graph", "x^2", "written as"), ("bars", {"caption": "c"}, "x is missing"),
                ("bars", {"caption": "c", "x": "x", "y": "y", "max": 5, "step": 1, "items": [["a", 9]], "alt": "a"}, "outside the axis"),
                ("lines", {"caption": "c", "x": "x", "y": "y", "max": 5, "step": 1, "labels": ["a", "b"], "series": [{"values": [1]}], "alt": "a"}, "2 labels but 1"),
                ("shape", {"points": {"A": [0, 0], "B": [1, 1]}, "lines": ["AZ"], "alt": "a"}, "AZ"), ("shape", {"points": {"A": [0, 0], "B": [1, 0], "C": [1, 1]}, "right": ["BAC"], "alt": "a"}, "not a right angle"),
                ("drawing", {"svg": "<svg viewBox='0 0 9 9'><g></svg>", "alt": "a"}, "mistake in line 1"), ("drawing", {"svg": "<svg></svg>", "alt": "a"}, "viewBox")):
            with self.assertRaisesRegex(figures.FigureError, message, msg=(kind, fig)):
                figures.draw(kind, fig)

    def test_a_drawing_is_only_a_drawing(self):
        draw = lambda inside: figures.draw("drawing", {"svg": f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9" onload="x()">{inside}</svg>', "alt": '"><script>'})  # noqa: E731
        for inside in ("<script>x()</script>", "<style>*{}</style>", "<foreignObject><p>x</p></foreignObject>", '<image href="https://e.com/a.png"/>', '<a href="https://e.com">x</a>',
                       "<animate/>", '<use href="#a"/>', '<h:script xmlns:h="http://www.w3.org/1999/xhtml">x()</h:script>', '<rect fill="url(https://e.com/a)"/>', '<rect style="fill:url(//e.com/a)"/>',
                       '<rect id="a b"/>', "<g>" * 40 + "</g>" * 40):
            with self.assertRaises(figures.FigureError, msg=inside):
                draw(inside)
        with self.assertRaises(figures.FigureError):
            figures.draw("drawing", {"svg": '<!DOCTYPE svg [<!ENTITY a "aaaa">]><svg viewBox="0 0 9 9"><text>&a;</text></svg>', "alt": "a"})
        out = draw('<defs><marker id="m"/></defs><!-- note --><line x1="0" onclick="x()" class="top" style="stroke:red;position:fixed" marker-end="url(#m)" data-x="1"/><text>1 &lt; 2&nbsp;&amp; &#60;b&#62;</text><title>t</title>')
        self.assertNotRegex(out, r"onclick|onload|class=.top|position|data-x|<script|<b>|<title|note")
        self.assertIn('stroke="red"', out)
        self.assertIn("1 &lt; 2\xa0&amp; &lt;b&gt;", out)
        name = re.search(r'marker id="(d\w+-m)"', out)[1]
        self.assertIn(f"url(#{name})", out)
        self.assertNotIn(name, draw('<defs><marker id="m"/></defs>'))  # two drawings on one page do not share names

    def test_the_question_for_visitors(self):
        q = content.taste()
        with open(os.path.join(ROOT, "exam", "taste.json"), encoding="utf-8") as f:
            raw = json.load(f)
        cost = formula.read(raw["graph"]["curves"][0])
        self.assertTrue(all(cost(x) == y for x, y in raw["graph"]["points"]))
        rise = {cost(x + 1) - cost(x) for x in range(5)}
        self.assertEqual([k for k, v in raw["options"].items() if {float(v.split()[0])} == rise], [q["answer"]])

    def test_the_guide_is_whole(self):
        text = content.guide()
        self.assertNotIn("{{", text)
        for word in [*content.SKILLS, *figures.FIGURES]:
            self.assertIn(f"`{word}`", text.replace('"', "`"), word)
        self.assertEqual(markup.inline(r"\$5 and $x$").count("$"), 1)


class Content(unittest.TestCase):
    def test_good_and_bad_files(self):
        self.assertEqual(content.check(fixture()), [])
        cases = [
            (lambda t: t["modules"][0]["questions"][0].update(answer="E"), "answer must be"),
            (lambda t: t["modules"][0]["questions"][0]["why_wrong"].pop("A"), "why_wrong"),
            (lambda t: t["modules"][0]["questions"][0]["options"].update(A="two"), "the same"),
            (lambda t: t["modules"][0]["questions"][0].update(passage=["Short."]), "words long"),
            (lambda t: t["modules"][0]["questions"][1].update(id="r1"), "used twice"),
            (lambda t: t["modules"][1]["questions"][0].update(accept=["7.50001"]), "accept"),
            (lambda t: t["modules"][1]["questions"][0].update(skill="inference"), "does not belong"),
            (lambda t: t["modules"][0]["questions"][0].update(source=""), "source is missing"),
        ]
        for change, message in cases:
            t = fixture()
            change(t)
            self.assertIn(message, "; ".join(content.check(t)))

    def test_any_file_gets_an_answer(self):
        """Whatever is uploaded, the owner sees what is wrong with it."""
        with open(os.path.join(ROOT, "exam", "example.json"), "rb") as f:
            example = f.read()
        self.assertEqual(content.read(example)[1], [])
        whole = json.loads(example)  # with a figure of every kind
        whole["modules"][1]["questions"] += [{"id": f"f{i}", "type": "typed", "skill": "systems", "level": "easy", "stem": "?", "accept": ["1"], "explanation": ["e"], "source": "s", s["kind"]: s["code"]}
                                             for i, s in enumerate(figures.STARTERS)]
        self.assertEqual(content.check(whole), [])
        self.assertEqual(content.read(b"\xef\xbb\xbf" + example)[1], [])  # as Windows Notepad saves it
        self.assertIn("Line 2", content.read(b'{"id": "x",\n oops}')[1][0])
        for raw in (b"", b"\xff\xfe\x00", b"[]", b"null", b"7", b"[" * 100000, b'{"modules": 5}', b'{"modules": [5]}', b'{"modules": [{"section": [], "questions": {}}]}'):
            self.assertTrue(content.read(raw)[1], raw[:20])
        rng = random.Random(3)
        for turn in range(800):  # one value of a sound file replaced with something of another kind
            t = json.loads(json.dumps(whole))
            if turn % 2:
                t["modules"][1]["questions"] = [rng.choice(t["modules"][1]["questions"][3:])]
                t["modules"].pop(0)
            place = t
            while True:
                keys = list(place) if isinstance(place, dict) else list(range(len(place)))
                key = rng.choice(keys)
                if not isinstance(place[key], (dict, list)) or not place[key] or rng.random() < .15:
                    break
                place = place[key]
            place[key] = rng.choice([None, 5, "", "<b>", [], [1], {}, {"a": 1}, True, "$x", -1])
            test, problems = content.read(json.dumps(t).encode())
            self.assertIsInstance(problems, list)
            if not problems:
                content.review(test, {})
            for m in t["modules"] if isinstance(t, dict) and isinstance(t.get("modules"), list) else []:
                for q in m["questions"] if isinstance(m, dict) and isinstance(m.get("questions"), list) else []:
                    if isinstance(q, dict):
                        self.assertIsInstance(content.preview(q, "math")["problems"], list)

    def test_folder_from_the_host(self):
        """On Render the tests are secret files, in a folder of their own."""
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(content.load(folder), {})
            with open(os.path.join(folder, "t.json"), "w", encoding="utf-8") as f:
                json.dump(fixture(), f)
            self.assertEqual(list(content.load(folder)), ["t"])
        self.assertEqual(content.load(folder), {})

    def test_questions_are_not_in_git(self):
        """The repository is public. Remove this test only when the owner has made it private."""
        listed = subprocess.run(["git", "ls-files", "content", "preview"], cwd=ROOT, capture_output=True, text=True).stdout.split()
        self.assertEqual([f for f in listed if f != "content/.gitkeep"], [])


class Tables(unittest.TestCase):
    """The Supabase store against a stand-in for its REST API. scripts/rehearse_supabase.sh does it with a real database."""

    def setUp(self):
        asked, answers = self.asked, self.answers = [], []

        class Rest(http.server.BaseHTTPRequestHandler):
            def answer(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                asked.append((self.command, urllib.parse.unquote(self.path), dict(self.headers), json.loads(body) if body else None))
                code, rows = answers.pop(0)
                data = json.dumps(rows).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            protocol_version = "HTTP/1.1"
            do_GET = do_POST = do_PATCH = answer

            def log_message(self, *args):
                pass

        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Rest)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.db = store.SupabaseStore(f"http://127.0.0.1:{self.http.server_port}", "sb_secret_test")

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        while not self.db.idle.empty():
            self.db.idle.get().close()

    def test_a_module_closes_once(self):
        attempt = {"id": "a", "module": 1, "answers": {"r1": "B"}}
        self.answers += [(200, [{"id": "a", "module_started": None, "finished": "2026-12-26T17:00:00+00:00"}]), (200, [])]
        self.assertGreater(self.db.close_module(attempt, {"m1": "7"}, (2, 3))["finished"], 1.7e9)
        self.assertIsNone(self.db.close_module(attempt, {"m1": "8"}, (2, 3)))
        method, path, headers, body = self.asked[0]
        self.assertEqual((method, body["answers"], body["module"], body["correct"], body["total"]), ("PATCH", {"r1": "B", "m1": "7"}, 2, 2, 3))
        for part in ("id=eq.a", "module=eq.1", "module_started=not.is.null", "finished=is.null"):
            self.assertIn(part, path)
        self.assertEqual((headers.get("Apikey") or headers.get("apikey"), headers.get("Authorization")), ("sb_secret_test", None))

    def test_trouble(self):
        self.answers += [(503, {}), (200, [])]
        self.assertIsNone(self.db.get("a"))  # a second try helps
        self.answers += [(503, {}), (201, [])]
        self.db.create("t")  # sent twice with the same id, and the database is told to ignore the second
        first, second = self.asked[-2:]
        self.assertEqual(first[3]["id"], second[3]["id"])
        self.assertIn("resolution=ignore-duplicates", second[2]["Prefer"])
        self.answers += [(401, {}), *[(503, {})] * 3]
        for tries in (1, 3):  # a refusal is final; a stumble is not, up to a point
            before = len(self.asked)
            with self.assertLogs("exam.store"), self.assertRaises(store.StoreError):
                self.db.get("a")
            self.assertEqual(len(self.asked) - before, tries)

    def test_connections_are_kept(self):
        self.answers += [(200, [])] * 3
        for _ in range(3):
            self.db.get("a")
        self.assertLessEqual(self.db.idle.qsize(), 1)
        self.db.idle.get().sock.close()  # the other side hung up while it was idle
        self.answers += [(200, [])]
        self.assertIsNone(self.db.get("a"))

    def test_only_sound_tests_are_shown(self):
        broken = {**fixture(), "id": "broken", "modules": []}
        row = {"published": True, "updated_at": "2026-12-31T00:00:00+00:00"}
        self.answers += [(200, [{**row, "id": "t", "body": fixture()}, {**row, "id": "broken", "body": broken}, {**row, "id": "old", "body": {**fixture(), "id": "old"}, "published": False}])]
        app = server.make_app(db=self.db)
        with self.assertLogs("exam"):
            asyncio.run(server.read_tests(app))
        self.assertEqual((list(app.settings["tests"]), app.settings["hidden"]), (["t", "old"], {"old"}))
        self.assertEqual([bool(r["problems"]) for r in app.settings["shelf"]], [False, True, False])


def prime(bits, rng):
    while True:
        p = rng.getrandbits(bits) | (3 << bits - 2) | 1
        if p % 65537 != 1 and all(pow(a, p - 1, p) == 1 for a in (2, 3, 5, 7)):
            return p


class FakeGoogle:
    """Google's side of signing in, with a key made here."""

    CLIENT = "123-abc.apps.googleusercontent.com"

    def __init__(self):
        rng = random.Random(7)
        p, q = prime(512, rng), prime(512, rng)
        self.n, self.d, self.fetched = p * q, pow(65537, -1, (p - 1) * (q - 1)), 0

    def keys(self):
        self.fetched += 1
        return {"k1": (self.n, 65537)}

    def token(self, header=None, **claims):
        e = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()  # noqa: E731
        claims = {"iss": "https://accounts.google.com", "aud": self.CLIENT, "sub": "1", "email": "Aziz@gmail.com", "email_verified": True,
                  "name": "Aziz  Karimov", "exp": time.time() + 600, **claims}
        message = e(json.dumps(header or {"alg": "RS256", "kid": "k1"}).encode()) + "." + e(json.dumps(claims).encode())
        tail = signin.SHA256_PREFIX + hashlib.sha256(message.encode()).digest()
        padded = b"\x00\x01" + b"\xff" * (128 - len(tail) - 3) + b"\x00" + tail
        return message + "." + e(pow(int.from_bytes(padded, "big"), self.d, self.n).to_bytes(128, "big"))


GOOGLE = FakeGoogle()


class Token(unittest.TestCase):
    def setUp(self):
        GOOGLE.fetched = 0
        self.google = signin.Google(GOOGLE.CLIENT, GOOGLE.keys)

    def test_good(self):
        for _ in range(3):
            self.assertEqual(self.google.verify(GOOGLE.token()), {"sub": "1", "email": "aziz@gmail.com", "name": "Aziz Karimov"})
        self.assertEqual(self.google.verify(GOOGLE.token(name=None))["name"], "Aziz")
        self.assertEqual(GOOGLE.fetched, 1)

    def test_refused(self):
        good = GOOGLE.token()
        head, body, signature = good.split(".")
        other = GOOGLE.token(sub="2").split(".")[1]
        bad = [None, 5, "", "a.b.c", good[:-4] + "AAAA", f"{head}.{other}.{signature}", f"{head}.{body}.", "x" * 9000,
               GOOGLE.token({"alg": "none", "kid": "k1"}), GOOGLE.token({"alg": "HS256", "kid": "k1"}), GOOGLE.token({"alg": "RS256", "kid": "k2"}), GOOGLE.token({"alg": "RS256"}),
               GOOGLE.token(aud="another-site"), GOOGLE.token(iss="https://evil.example"), GOOGLE.token(exp=time.time() - 90), GOOGLE.token(exp=None),
               GOOGLE.token(sub=""), GOOGLE.token(email_verified=False), GOOGLE.token(email=None)]
        for token in bad:
            with self.assertRaises(signin.SignInError, msg=str(token)[:60]):
                self.google.verify(token)
        self.assertEqual(GOOGLE.fetched, 1)  # a made-up key name does not send us to Google each time

    def test_google_is_away(self):
        def away():
            raise OSError("away")
        with self.assertLogs("exam.signin"), self.assertRaises(signin.SignInError) as e:
            signin.Google(GOOGLE.CLIENT, away).verify(GOOGLE.token())
        self.assertEqual(e.exception.status, 503)
        self.google.verify(GOOGLE.token())
        self.google._fetch, self.google._at = away, time.time() - signin.KEEP - 1
        with self.assertLogs("exam.signin"):
            self.assertEqual(self.google.verify(GOOGLE.token())["sub"], "1")  # the key we have still works

    def test_a_pasted_secret_is_not_shown(self):
        old = os.environ.get("GOOGLE_CLIENT_ID")
        try:
            os.environ["GOOGLE_CLIENT_ID"] = "something-secret"
            with self.assertLogs("exam.signin") as logs:
                self.assertIsNone(signin.from_environment())
            self.assertNotIn("something-secret", "".join(logs.output))
            os.environ["GOOGLE_CLIENT_ID"] = f" {GOOGLE.CLIENT} "
            self.assertEqual(signin.from_environment().client, GOOGLE.CLIENT)
        finally:
            os.environ.pop("GOOGLE_CLIENT_ID") if old is None else os.environ.update(GOOGLE_CLIENT_ID=old)


class Site(tornado.testing.AsyncHTTPTestCase):
    """The server with one browser, which keeps its cookies."""

    google = None
    admins = ()

    def get_app(self):
        self.db, self.jar = store.SqliteStore(":memory:"), {}
        return server.make_app({"t": fixture()}, self.db, self.google and signin.Google(self.google.CLIENT, self.google.keys), self.admins)

    def call(self, path, data=None, **headers):
        if self.jar and "Cookie" not in headers:
            headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in self.jar.items())
        if data is None:
            r = self.fetch(path, headers=headers)
        else:
            r = self.fetch(path, method="POST", body=json.dumps(data), headers={"Content-Type": "application/json", **headers})
        for line in r.headers.get_list("Set-Cookie"):
            name, value = line.split(";")[0].split("=", 1)
            self.jar[name] = value.strip('"')
            if not self.jar[name]:
                del self.jar[name]
        return r.code, json.loads(r.body), r


class Accounts(Site):
    google = GOOGLE

    def sign_in(self, **claims):
        return self.call("/api/signin", {"credential": GOOGLE.token(**claims)})

    def finish_a_test(self):
        s = self.call("/api/attempts", {"test": "t"})[1]
        base = f"/api/attempts/{s['id']}"
        for number, answers in ((0, {"r1": "B", "r2": "A"}), (1, {"m1": "7.5"})):
            self.call(f"{base}/modules/{number}/begin", {})
            self.call(f"{base}/modules/{number}", {"answers": answers})
        return base

    def test_in_and_out(self):
        _, c, r = self.call("/api/config")
        self.assertEqual((c["google"], c["user"]), (GOOGLE.CLIENT, None))
        self.assertIn("https://accounts.google.com/gsi/client", r.headers["Content-Security-Policy"])
        self.assertEqual(self.call("/api/attempts", {"test": "t"})[0], 401)
        self.assertEqual(self.call("/api/signin", {"credential": "a.b.c"})[0], 400)
        code, body, r = self.sign_in()
        self.assertEqual((code, body), (200, {"user": {"name": "Aziz Karimov", "email": "aziz@gmail.com", "admin": False}}))  # and no account number
        self.assertIn("HttpOnly", r.headers["Set-Cookie"])
        self.assertEqual(self.call("/api/config")[1]["user"], body["user"])
        self.assertEqual(self.call("/api/attempts", {"test": "t"})[0], 200)
        self.assertNotIn("visitor", self.jar)
        self.call("/api/signout", {})
        self.assertEqual((self.jar, self.call("/api/config")[1]["user"]), ({}, None))

    def test_results_follow_the_account(self):
        self.sign_in()
        base = self.finish_a_test()
        self.jar = {}  # another device
        self.assertEqual((self.call(base + "/results")[0], self.call("/api/attempts")[1]), (401, {"items": []}))
        self.sign_in(email="new@gmail.com")  # the same Google account, renamed
        self.assertEqual((self.call(base + "/results")[1]["right"], len(self.call("/api/attempts")[1]["items"])), (2, 1))
        self.assertEqual(self.db._db.execute("select count(*), max(email) from users").fetchone(), (1, "new@gmail.com"))

    def test_nobody_else_sees_them(self):
        self.sign_in()
        base = self.finish_a_test()
        self.jar = {}
        self.sign_in(sub="2", email="b@gmail.com")
        for answer in (self.call(base), self.call(base + "/results"), self.call(base + "/modules/0/begin", {})):
            self.assertEqual(answer[0], 404)
        self.assertEqual(self.call("/api/attempts")[1], {"items": []})
        forged = self.jar["session"][:-3] + "abc"
        self.assertIsNone(self.call("/api/config", Cookie=f"session={forged}")[1]["user"])

    def test_tests_from_before_the_account_are_kept(self):
        google, self._app.settings["google"] = self._app.settings["google"], None
        base = self.finish_a_test()
        self._app.settings["google"] = google
        self.sign_in()
        self.assertNotIn("visitor", self.jar)
        self.assertEqual((self.call(base + "/results")[0], len(self.call("/api/attempts")[1]["items"])), (200, 1))


class Shelf(store.SqliteStore):
    """Tests in memory, with the methods that the Supabase store has."""

    def __init__(self):
        super().__init__(":memory:")
        self.rows = {}

    def tests(self):
        return [self.rows[k] for k in sorted(self.rows)]

    def save_test(self, test, published):
        self.rows[test["id"]] = {"id": test["id"], "body": test, "published": published, "updated_at": "2026-12-31T00:00:00+00:00"}

    def publish(self, test_id, published):
        self.rows[test_id]["published"] = published

    def attempted(self, test_id):
        return bool(self._db.execute("select 1 from attempts where test_id=?", (test_id,)).fetchone())


class AdminPage(Accounts):
    admins = ("owner@gmail.com",)

    def get_app(self):
        app = super().get_app()
        self.db = app.settings["store"] = Shelf()
        self.db.save_test(fixture(), True)
        return app

    def owner(self):
        self.jar = {}
        self.sign_in(sub="9", email="Owner@gmail.com")

    def on_the_site(self):
        return [t["id"] for t in self.call("/api/config")[1]["tests"]]

    def test_only_the_owner(self):
        paths = [("/api/admin/tests", None), ("/api/admin/file?save=publish", {**fixture(), "id": "new"}), ("/api/admin/tests/t", None),
                 ("/api/admin/tests/t", {"published": False}), ("/api/admin/example", None), ("/api/admin/guide", None), ("/api/admin/preview", {"section": "rw", "question": {}}),
                 ("/api/admin/file?save=draft", {**fixture(), "id": "new"})]
        self.assertEqual([self.call(*p)[0] for p in paths], [401] * 8)
        self.sign_in()
        for path in paths:
            code, _, r = self.call(*path)
            self.assertEqual(code, 403)
            self.assertNotIn(b"SECRET", r.body)
        self.assertEqual(list(self.db.rows), ["t"])
        self.assertTrue(self.db.rows["t"]["published"])
        self.owner()
        self.assertTrue(self.call("/api/config")[1]["user"]["admin"])
        self.assertEqual(self.call("/api/admin/file", fixture(), **{"Sec-Fetch-Site": "cross-site"})[0], 403)
        self._app.settings["admins"].clear()  # taken off the list: at once, without signing out
        self.assertEqual(self.call("/api/admin/tests")[0], 403)

    def test_add_hide_show(self):
        self.owner()
        new = {**fixture(), "id": "new", "title": "New"}
        answer = self.call("/api/admin/file", new)[1]
        self.assertEqual((answer["problems"], answer["test"]["title"], answer["replaces"], answer["saved"], self.on_the_site()), ([], "New", None, False, ["t"]))
        self.assertTrue(self.call("/api/admin/file?save=hide", new)[1]["saved"])
        self.assertEqual(self.on_the_site(), ["t"])
        self.assertEqual(self.call("/api/attempts", {"test": "new"})[0], 200)  # the owner may try it
        self.jar = {}
        self.sign_in()
        self.assertEqual(self.call("/api/attempts", {"test": "new"})[0], 404)
        self.owner()
        self.call("/api/admin/tests/new", {"published": True})
        self.assertEqual(self.on_the_site(), ["new", "t"])
        self.assertEqual(self.call("/api/admin/tests/new")[1], new)
        self.assertEqual(self.call("/api/admin/tests/none", {"published": True})[0], 404)
        broken = {**new, "modules": []}
        self.assertIn("modules is missing", self.call("/api/admin/file?save=publish", broken)[1]["problems"])
        self.assertEqual(self.db.rows["new"]["body"], new)
        big = self.fetch("/api/admin/file", method="POST", body=b"x" * (server.MAX_TEST + 1), headers={"Content-Type": "application/json", "Cookie": f"session={self.jar['session']}"})
        self.assertNotEqual(big.code, 200)

    def test_write_it_on_the_site(self):
        """A draft may be unfinished. It is kept, students do not see it, and it cannot push out a test they have."""
        self.owner()
        draft = {"id": "d", "title": "Draft", "modules": [{"section": "math", "seconds": 60, "questions": [{"id": "m1", "type": "choice"}]}]}
        answer = self.call("/api/admin/file?save=draft", draft)[1]
        self.assertTrue(answer["saved"] and "m1: stem is missing" in answer["problems"])
        self.assertEqual((self.on_the_site(), self.call("/api/admin/tests/d")[1]), (["t"], draft))
        row = next(t for t in self.call("/api/admin/tests")[1]["tests"] if t["id"] == "d")
        self.assertEqual((row["title"], row["published"], "test" in row, row["left"]), ("Draft", False, False, 5))
        self.assertEqual([self.call("/api/attempts", {"test": "d"})[0], self.call("/api/admin/tests/d", {"published": True})[0]], [404, 404])
        self.assertFalse(self.call("/api/admin/file?save=publish", draft)[1].get("saved"))
        self.assertFalse(self.call("/api/admin/file?save=draft", {**draft, "id": "../x"})[1]["saved"])
        self.assertEqual(self.call("/api/admin/file?save=draft", {**draft, "id": "t"})[0], 409)  # it is on the site
        self.assertEqual(self.call("/api/attempts", {"test": "t"})[0], 200)
        self.call("/api/admin/tests/t", {"published": False})
        self.assertEqual(self.call("/api/admin/file?save=draft", {**draft, "id": "t"})[0], 409)  # it was taken
        self.assertEqual(self.db.rows["t"]["body"], fixture())
        half = self.call("/api/admin/preview", {"section": "math", "question": {"type": "choice", "stem": "$x^2$ <b>", "options": {"A": "$x"}, "graph": {"x": 5}}})[1]
        self.assertIn("<msup>", half["stem"])
        self.assertNotIn("<b>", half["stem"])
        self.assertTrue(half["problems"])
        for body in ({"section": "x", "question": {}}, {"section": "rw", "question": []}, {"section": [], "question": {}}, {}):
            self.assertEqual(self.call("/api/admin/preview", body)[0], 400)

    def test_a_visitor_sees_one_question(self):
        taste = self.call("/api/config")[1]["taste"]
        self.assertEqual((taste["answer"], len(taste["options"]), "<svg" in taste["stimulus"]), ("A", 4, True))
        self.sign_in()
        self.assertIsNone(self.call("/api/config")[1]["taste"])

    def test_a_test_in_use(self):
        self.sign_in()
        base = self.finish_a_test()
        self.owner()
        changed = fixture()
        changed["modules"][0]["questions"].pop()
        self.assertIn("another id", self.call("/api/admin/file?save=publish", changed)[1]["problems"][0])
        corrected = fixture()
        corrected["modules"][0]["questions"][1]["answer"], corrected["modules"][0]["questions"][1]["why_wrong"] = "A", {k: "no" for k in "BCD"}
        self.assertEqual(self.call("/api/admin/file?save=publish", corrected)[1]["replaces"], "T")
        self.call("/api/admin/tests/t", {"published": False})
        self.jar = {}
        self.sign_in()
        self.assertEqual((self.on_the_site(), self.call(base + "/results")[1]["right"]), ([], 3))  # hidden, but its results stay


class Server(Site):
    def test_whole_test(self):
        _, s, _ = self.call("/api/attempts", {"test": "t"})
        base = f"/api/attempts/{s['id']}"
        self.assertEqual((s["started"], s["module"]["count"], "questions" in s["module"]), (False, 2, False))
        self.assertEqual(self.call(base + "/results")[0], 403)
        # Nothing can be handed in, or begun, out of turn.
        self.assertFalse(self.call(base + "/modules/0", {"answers": {"r1": "B"}})[1]["started"])
        self.assertEqual(self.call(base + "/modules/1/begin", {})[1]["module"]["index"], 0)
        code, s, r = self.call(base + "/modules/0/begin", {})
        self.assertTrue(s["started"] and 118 <= s["left"] <= 120)
        self.assertNotIn(b"SECRET", r.body)
        for word in ("answer", "accept", "explanation", "why_wrong", "source", "level", "skill"):
            self.assertNotIn(word, s["module"]["questions"][0])
        # Beginning again does not give the time back.
        self.db._db.execute("update attempts set module_started = module_started - 50")
        self.assertLessEqual(self.call(base + "/modules/0/begin", {})[1]["left"], 70)
        self.assertLessEqual(self.call(base)[1]["left"], 70)
        # Handing in moves on; the closed module cannot be changed, and unknown ids are dropped.
        s = self.call(base + "/modules/0", {"answers": {"r1": "B", "r2": "A", "m1": "7.5", "x": "B"}})[1]
        self.assertEqual((s["module"]["index"], s["started"]), (1, False))
        self.call(base + "/modules/0", {"answers": {"r2": "B"}})
        self.assertEqual(self.db.get(s["id"])["answers"], {"r1": "B", "r2": "A"})
        self.call(base + "/modules/1/begin", {})
        self.assertTrue(self.call(base + "/modules/1", {"answers": {"m1": "30/4"}})[1]["finished"])
        code, res, _ = self.call(base + "/results")
        self.assertEqual((code, res["right"], res["total"]), (200, 2, 3))
        self.assertEqual([i["correct"] for i in res["items"]], [True, False, True])

    def test_one_close_only(self):
        a = self.db.create("t")
        self.db.begin_module(a)
        a = self.db.get(a["id"])
        self.assertTrue(self.db.close_module(a, {"r1": "B"}))
        self.assertFalse(self.db.close_module(a, {"r1": "A"}))

    def test_history_is_for_this_browser_only(self):
        self.assertEqual(self.call("/api/attempts")[1], {"items": []})
        _, s, r = self.call("/api/attempts", {"test": "t"})
        cookie = r.headers["Set-Cookie"]
        self.assertIn("HttpOnly", cookie)
        mine = {"Cookie": cookie.split(";")[0]}
        base = f"/api/attempts/{s['id']}/modules/"
        for number, answers in ((0, {"r1": "B", "r2": "A"}), (1, {"m1": "7.5"})):
            self.call(f"{base}{number}/begin", {})
            self.call(f"{base}{number}", {"answers": answers})
        self.assertEqual(self.call("/api/attempts", {"test": "t"}, **mine)[2].headers["Set-Cookie"].split(";")[0], mine["Cookie"])
        self.assertEqual(self.call(f"/api/attempts/{s['id']}", Cookie="a=b")[0], 404)
        items = self.call("/api/attempts", **mine)[1]["items"]
        self.assertEqual([(i["title"], i["right"], i["total"], bool(i["finished"])) for i in items], [("T", None, None, False), ("T", 2, 3, True)])
        for other in ("visitor=00000000-0000-0000-0000-000000000000", "visitor=x' or 1=1"):
            self.assertEqual(self.call("/api/attempts", **{"Cookie": other})[1], {"items": []})

    def test_bad_requests(self):
        self.assertEqual(self.call("/api/attempts", {"test": "no"})[0], 404)
        self.assertEqual(self.call("/api/attempts/00000000-0000-0000-0000-000000000000")[0], 404)
        self.assertEqual(self.call("/api/nothing")[0], 404)
        self.assertEqual(self.fetch("/api/attempts", method="POST", body="test=t").code, 415)
        self.assertEqual(self.call("/api/attempts", {"test": "t"}, **{"Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(self.fetch("/../server.py").code // 100, 4)

    def test_limit(self):
        self._app.settings["limiter"] = server.Limiter(2)
        self.assertEqual([self.call("/api/attempts", {"test": "t"})[0] for _ in range(3)], [200, 200, 429])

    def test_page_and_headers(self):
        r = self.fetch("/")
        self.assertEqual(r.code, 200)
        self.assertIn("default-src 'self'", r.headers["Content-Security-Policy"])
        self.assertNotIn("google", r.headers["Content-Security-Policy"])
        self.assertEqual((self.call("/api/config")[1]["google"], self.call("/api/signin", {"credential": "x"})[0]), (None, 404))
        self.assertIn("trademark registered by the College Board", self.fetch("/js/app.js").body.decode())
        self.assertEqual(self.fetch("/img/suzani.svg").headers["Content-Type"], "image/svg+xml")

    def test_no_ornament_in_the_exam(self):
        """The exam screen stays plain."""
        for path in ("/css/exam.css", "/js/exam.js"):
            self.assertNotRegex(self.fetch(path).body.decode(), r"\.svg|--display|class=.band")


if __name__ == "__main__":
    unittest.main(verbosity=1)
