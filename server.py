#!/usr/bin/env python3
"""
Practice test server (Tornado). Serves public/ and a small JSON API:

  GET  /api/health                         for the host
  GET  /api/config                         site name and the tests on offer
  GET  /api/attempts                       this browser's tests, for the Progress page
  POST /api/attempts {test}                start a test; no question is sent yet
  GET  /api/attempts/<id>                  where the student is: the open module, or finished
  POST /api/attempts/<id>/modules/<n>/begin  start the clock of module n and get its questions, without answers
  POST /api/attempts/<id>/modules/<n>      hand in module n; answers with what comes next
  GET  /api/attempts/<id>/results          answers and explanations, only after the last module

The server decides the order: a module that was handed in cannot be opened or changed again, and no correct answer leaves
the server before the end.
"""

import asyncio
import collections
import json
import logging
import mimetypes
import os
import re
import time
import uuid

import tornado.web

from exam import content, store

mimetypes.add_type("font/woff2", ".woff2")
log = logging.getLogger("exam")
ROOT = os.path.dirname(os.path.abspath(__file__))
SITE_NAME = os.environ.get("SITE_NAME", "SATuration")
UUID = r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})"
MAX_BODY = 64 * 1024
STARTS_PER_HOUR = int(os.environ.get("STARTS_PER_HOUR", 60))
REFRESH = 300  # seconds between looks at the tests in the database
VISITOR, YEAR = "visitor", 365  # the cookie that ties a browser to its attempts, and its days
TRUST_PROXY = os.environ.get("TRUST_PROXY", "0") == "1"
HEADERS = {
    "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()", "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin", "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                               "font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
}
if os.environ.get("NOINDEX") == "1":
    HEADERS["X-Robots-Tag"] = "noindex, nofollow"


class Limiter:
    """At most `limit` events an hour for one visitor. Kept in memory: enough for one small server."""

    def __init__(self, limit):
        self.limit, self.seen = limit, collections.defaultdict(collections.deque)

    def allow(self, key):
        now = time.time()
        if len(self.seen) > 10000:
            self.seen = collections.defaultdict(collections.deque, {k: v for k, v in self.seen.items() if v and v[-1] > now - 3600})
        times = self.seen[key]
        while times and times[0] < now - 3600:
            times.popleft()
        if len(times) >= self.limit:
            return False
        times.append(now)
        return True


class Api(tornado.web.RequestHandler):
    def set_default_headers(self):
        for k, v in HEADERS.items():
            self.set_header(k, v)
        self.set_header("Cache-Control", "no-store")

    def prepare(self):
        if self.request.method == "POST":
            # A form on another site cannot send JSON, so this also stops cross-site requests.
            if self.request.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
                raise tornado.web.HTTPError(415, "Expected application/json")
            if self.request.headers.get("Sec-Fetch-Site") == "cross-site":
                raise tornado.web.HTTPError(403, "Cross-site request blocked")

    @property
    def tests(self):
        return self.settings["tests"]

    @property
    def store(self):
        return self.settings["store"]

    async def ask(self, method, *args):
        """One question to the database, off the main thread so that nobody else waits for it."""
        return await asyncio.get_running_loop().run_in_executor(None, getattr(self.store, method), *args)

    def body(self):
        try:
            data = json.loads(self.request.body or b"{}")
        except ValueError:
            raise tornado.web.HTTPError(400, "Invalid JSON")
        if not isinstance(data, dict):
            raise tornado.web.HTTPError(400, "Expected an object")
        return data

    def visitor(self):
        if TRUST_PROXY:
            parts = [p.strip() for p in self.request.headers.get("X-Forwarded-For", "").split(",") if p.strip()]
            if parts:
                return parts[-1]
        return self.request.remote_ip

    def browser(self):
        """The random number this browser was given with its first test, or None."""
        value = self.get_cookie(VISITOR, "")
        return value if re.fullmatch(UUID, value) else None

    async def attempt(self, attempt_id):
        found = await self.ask("get", attempt_id)
        if not found or found["test_id"] not in self.tests:
            raise tornado.web.HTTPError(404, "This attempt was not found.")
        return found, self.tests[found["test_id"]]

    def state(self, attempt, test):
        """The open module, or finished. Its questions are sent only once its clock is running."""
        if attempt["finished"]:
            return {"id": attempt["id"], "finished": True}
        module = content.public_module(test, attempt["module"])
        if not attempt["module_started"]:
            count = len(module.pop("questions"))
            return {"id": attempt["id"], "finished": False, "started": False, "module": {**module, "count": count}}
        left = module["seconds"] - (time.time() - attempt["module_started"])
        return {"id": attempt["id"], "finished": False, "started": True, "module": module, "left": max(0, round(left))}

    def write_error(self, status_code, **kwargs):
        exc = (kwargs.get("exc_info") or (None, None, None))[1]
        message = exc.log_message if isinstance(exc, tornado.web.HTTPError) and exc.log_message else self._reason
        self.finish({"error": message if status_code < 500 else "Something went wrong on our side."})


class Health(Api):
    def get(self):
        self.finish({"ok": True})


class Config(Api):
    def get(self):
        self.finish({"name": SITE_NAME, "tests": [content.summary(t) for t in self.tests.values()]})


class Attempts(Api):
    async def get(self):
        browser = self.browser()
        rows = await self.ask("history", browser) if browser else []
        self.finish({"items": [{**r, "title": self.tests[r["test"]]["title"]} for r in rows if r["test"] in self.tests]})

    async def post(self):
        test = self.tests.get(str(self.body().get("test")))
        if not test:
            raise tornado.web.HTTPError(404, "This test was not found.")
        if not self.settings["limiter"].allow(self.visitor()):
            raise tornado.web.HTTPError(429, "Too many tests were started from here. Please try again in an hour.")
        browser = self.browser() or str(uuid.uuid4())
        attempt = await self.ask("create", test["id"], browser)
        self.set_cookie(VISITOR, browser, expires_days=YEAR, httponly=True, samesite="Lax", secure=TRUST_PROXY)
        self.finish(self.state(attempt, test))


class Attempt(Api):
    async def get(self, attempt_id):
        self.finish(self.state(*await self.attempt(attempt_id)))


class Begin(Api):
    async def post(self, attempt_id, number):
        attempt, test = await self.attempt(attempt_id)
        if not attempt["finished"] and not attempt["module_started"] and int(number) == attempt["module"]:
            attempt = await self.ask("begin_module", attempt) or (await self.attempt(attempt_id))[0]
        self.finish(self.state(attempt, test))


class Module(Api):
    async def post(self, attempt_id, number):
        attempt, test = await self.attempt(attempt_id)
        if attempt["finished"] or int(number) != attempt["module"] or not attempt["module_started"]:
            return self.finish(self.state(attempt, test))  # handed in before, or not begun: say where the student is now
        given = self.body().get("answers")
        if not isinstance(given, dict):
            raise tornado.web.HTTPError(400, "Expected answers")
        questions = test["modules"][attempt["module"]]["questions"]
        answers = {q["id"]: given[q["id"]].strip()[:8] for q in questions if isinstance(given.get(q["id"]), str)}
        last = attempt["module"] + 1 == len(test["modules"])
        score = content.score(test, {**attempt["answers"], **answers}) if last else None
        attempt = await self.ask("close_module", attempt, answers, score) or (await self.attempt(attempt_id))[0]
        self.finish(self.state(attempt, test))


class Results(Api):
    async def get(self, attempt_id):
        attempt, test = await self.attempt(attempt_id)
        if not attempt["finished"]:
            raise tornado.web.HTTPError(403, "Finish the test to see the answers.")
        self.finish(content.review(test, attempt["answers"]))


class NotFound(Api):
    def prepare(self):
        raise tornado.web.HTTPError(404, "Not found")


class Files(tornado.web.StaticFileHandler):
    def set_extra_headers(self, path):
        for k, v in HEADERS.items():
            self.set_header(k, v)
        self.set_header("Cache-Control", "public, max-age=31536000" if path.startswith("fonts") else "no-cache")


def make_app(tests=None, db=None):
    db = db or store.from_environment(os.environ.get("DB_PATH") or os.path.join(ROOT, "data", "local.sqlite3"))
    if tests is None:  # with Supabase the tests come from there: see keep_tests
        tests = {} if hasattr(db, "tests") else content.load(os.environ.get("CONTENT_DIR") or os.path.join(ROOT, "content"))
    return tornado.web.Application([
        (r"/api/health", Health), (r"/api/config", Config), (r"/api/attempts", Attempts),
        (rf"/api/attempts/{UUID}", Attempt), (rf"/api/attempts/{UUID}/modules/(\d)", Module),
        (rf"/api/attempts/{UUID}/modules/(\d)/begin", Begin), (rf"/api/attempts/{UUID}/results", Results),
        (r"/api/.*", NotFound),
        (r"/(.*)", Files, {"path": os.path.join(ROOT, "public"), "default_filename": "index.html"}),
    ], tests=tests, store=db, limiter=Limiter(STARTS_PER_HOUR), compress_response=True)


async def read_tests(app):
    """Takes the published tests from the database. A test with a mistake is left out and named in the log."""
    found = {}
    for test in await asyncio.get_running_loop().run_in_executor(None, app.settings["store"].tests):
        problems = content.check(test)
        if problems:
            log.error("Test %s is not shown: %s", test.get("id"), "; ".join(problems[:5]))
        else:
            found[test["id"]] = test
    if set(found) != set(app.settings["tests"]):
        log.info("Tests from the database: %s", ", ".join(found) or "none")
    app.settings["tests"] = found


async def keep_tests(app):
    """Looks again from time to time, sooner while there is nothing to show. If the database is away, the tests stay."""
    while True:
        try:
            await read_tests(app)
        except Exception:
            log.exception("The tests could not be read from the database")
        await asyncio.sleep(REFRESH if app.settings["tests"] else 20)


async def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    app = make_app()
    from_database = hasattr(app.settings["store"], "tests")
    reader = asyncio.create_task(keep_tests(app)) if from_database else None  # noqa: F841 (kept so that it is not collected)
    port = int(os.environ.get("PORT", 8080))
    app.listen(port, max_body_size=MAX_BODY)
    log.info("%s is on port %s, attempts are kept in %s", SITE_NAME, port, "Supabase" if from_database else "SQLite")
    await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(main())
