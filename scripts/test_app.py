#!/usr/bin/env python3
"""All automated tests. Uses its own small test, so it runs without the real questions."""

import asyncio
import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.parse

import tornado.testing

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import server  # noqa: E402
from exam import content, marking, markup, store  # noqa: E402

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
        svg = markup.bars({"caption": "<b>", "x": "Time", "y": "%", "max": 60, "step": 20, "items": [["1 <h>", 30]], "alt": '"x"'})
        self.assertEqual((svg.count("<rect"), svg.count("<b>"), svg.count("<h>")), (1, 0, 0))
        self.assertIn('height="115.0"', svg)  # half of the axis

    def test_maths(self):
        self.assertIn("<mfrac><mrow><mn>1</mn></mrow><mrow><mn>2</mn></mrow></mfrac>", markup.inline(r"$\frac{1}{2}$"))
        self.assertIn("<mi>sin</mi>", markup.inline(r"$\sin A$"))
        self.assertIn("<msup><mi>x</mi><mn>2</mn></msup>", markup.inline("$x^2$"))
        for bad in ("$x", r"$\frac{1$", r"$\nope$", "$^2$"):
            with self.assertRaises(markup.MarkupError):
                markup.inline(bad)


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
        self.answers += [(200, [{"body": fixture()}, {"body": broken}])]
        app = server.make_app(db=self.db)
        with self.assertLogs("exam"):
            asyncio.run(server.read_tests(app))
        self.assertEqual(list(app.settings["tests"]), ["t"])


class Server(tornado.testing.AsyncHTTPTestCase):
    def get_app(self):
        self.db = store.SqliteStore(":memory:")
        return server.make_app({"t": fixture()}, self.db)

    def call(self, path, data=None, **headers):
        if data is None:
            r = self.fetch(path, headers=headers)
        else:
            r = self.fetch(path, method="POST", body=json.dumps(data), headers={"Content-Type": "application/json", **headers})
        return r.code, json.loads(r.body), r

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
        self.assertIn("trademark registered by the College Board", self.fetch("/js/app.js").body.decode())
        self.assertEqual(self.fetch("/img/suzani.svg").headers["Content-Type"], "image/svg+xml")

    def test_no_ornament_in_the_exam(self):
        """The exam screen stays plain."""
        for path in ("/css/exam.css", "/js/exam.js"):
            self.assertNotRegex(self.fetch(path).body.decode(), r"\.svg|--display|class=.band")


if __name__ == "__main__":
    unittest.main(verbosity=1)
