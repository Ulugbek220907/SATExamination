#!/usr/bin/env python3
"""
Practice test server (Tornado). Serves public/ and a small JSON API:

  GET  /api/health                         for the host
  GET  /api/config                         site name, the tests on offer, and who is signed in
  POST /api/signin {credential}            sign in with what Google's button gave the page
  POST /api/signout
  GET  /api/attempts                       this student's tests and their results
  POST /api/attempts {test}                start a test; no question is sent yet
  GET  /api/attempts/<id>                  where the student is: the open module, or finished
  POST /api/attempts/<id>/modules/<n>/begin  start the clock of module n and get its questions, without answers
  POST /api/attempts/<id>/modules/<n>      hand in module n; answers with what comes next
  GET  /api/attempts/<id>/results          answers and explanations, only after the last module
  /api/admin/...                           tests: list, write, upload, hide, download; only for the addresses in ADMIN_EMAILS

The server decides the order: a module that was handed in cannot be opened or changed again, and no correct answer leaves
the server before the end. With GOOGLE_CLIENT_ID set, a test needs an account; without it, a browser's random number is enough.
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

from exam import content, figures, signin, store

mimetypes.add_type("font/woff2", ".woff2")
log = logging.getLogger("exam")
ROOT = os.path.dirname(os.path.abspath(__file__))
SITE_NAME = os.environ.get("SITE_NAME", "SATuration")
UUID = r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})"
MAX_BODY = 64 * 1024
MAX_TEST = 3 * 1024 * 1024  # an uploaded test file
STARTS_PER_HOUR = int(os.environ.get("STARTS_PER_HOUR", 60))
REFRESH = 300  # seconds between looks at the tests in the database
VISITOR, SESSION, YEAR = "visitor", "session", 365  # cookies: a browser's random number, who is signed in, and their days
SIGN_INS_PER_HOUR = 300  # from one address: a whole school may share it
TRUST_PROXY = os.environ.get("TRUST_PROXY", "0") == "1"
TASTE = content.taste()  # the question a visitor may try before signing in
GSI = "https://accounts.google.com/gsi/"  # what Google's button loads from


def headers(google):
    """What every answer carries. The page may load only its own files, and Google's button when there is sign-in."""
    script, style, talk, frame = (GSI + "client", GSI + "style", GSI, f"frame-src {GSI}; ") if google else ("", "", "", "")
    found = {
        "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        "Cross-Origin-Opener-Policy": "same-origin-allow-popups" if google else "same-origin",  # Google's window answers the page
        "Cross-Origin-Resource-Policy": "same-origin", "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
        "Content-Security-Policy": f"default-src 'self'; script-src 'self' {script}; style-src 'self' 'unsafe-inline' {style}; img-src 'self' data:; "
                                   f"font-src 'self'; connect-src 'self' {talk}; {frame}frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
    }
    if os.environ.get("NOINDEX") == "1":
        found["X-Robots-Tag"] = "noindex, nofollow"
    return found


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
        for k, v in self.settings["headers"].items():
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

    def user(self):
        """Who is signed in, {id, name, email}, or None. The cookie is signed, so it cannot be made up or changed."""
        raw = self.get_signed_cookie(SESSION, max_age_days=YEAR) if self.settings["google"] else None
        return json.loads(raw) if raw else None

    def who(self):
        """Whose tests these are. An account's number is known only to the server and its owner's own cookie."""
        user = self.user()
        return user["id"] if user else self.browser()

    def is_admin(self):
        user = self.user()
        return bool(user) and user["email"] in self.settings["admins"]

    def keep(self, name, value, sign=False):
        (self.set_signed_cookie if sign else self.set_cookie)(name, value, expires_days=YEAR, httponly=True, samesite="Lax", secure=TRUST_PROXY)

    async def attempt(self, attempt_id):
        found = await self.ask("get", attempt_id)
        if not found or found["test_id"] not in self.tests:
            raise tornado.web.HTTPError(404, "This attempt was not found.")
        if found["visitor"] and found["visitor"] != self.who():
            if self.settings["google"] and not self.user():
                raise tornado.web.HTTPError(401, "Sign in to open this test.")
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
        user, google = self.user(), self.settings["google"]
        self.finish({"name": SITE_NAME, "google": google.client if google else None,
                     "tests": [content.summary(t) for k, t in self.tests.items() if k not in self.settings["hidden"]],
                     "taste": TASTE if google and not user else None,
                     "user": {"name": user["name"], "email": user["email"], "admin": self.is_admin()} if user else None})


class SignIn(Api):
    async def post(self):
        google = self.settings["google"]
        if not google:
            raise tornado.web.HTTPError(404, "There is no sign-in on this site.")
        if not self.settings["sign_ins"].allow(self.visitor()):
            raise tornado.web.HTTPError(429, "Too many sign-ins from here. Please try again in an hour.")
        credential = self.body().get("credential")
        try:
            person = await asyncio.get_running_loop().run_in_executor(None, google.verify, credential)
        except signin.SignInError as e:
            self.set_status(e.status)
            return self.finish({"error": str(e)})
        user = await self.ask("user", person["sub"], person["email"], person["name"])
        browser = self.browser()
        if browser:
            await self.ask("adopt", browser, user["id"])
            self.clear_cookie(VISITOR)
        self.keep(SESSION, json.dumps(user), sign=True)
        self.finish({"user": {"name": user["name"], "email": user["email"], "admin": user["email"] in self.settings["admins"]}})


class SignOut(Api):
    def post(self):
        self.clear_cookie(SESSION)
        self.finish({"user": None})


class Attempts(Api):
    async def get(self):
        who = self.who()
        rows = await self.ask("history", who) if who else []
        self.finish({"items": [{**r, "title": self.tests[r["test"]]["title"]} for r in rows if r["test"] in self.tests]})

    async def post(self):
        test = self.tests.get(str(self.body().get("test")))
        if not test or (test["id"] in self.settings["hidden"] and not self.is_admin()):  # an admin may try a hidden test
            raise tornado.web.HTTPError(404, "This test was not found.")
        user = self.user()
        if self.settings["google"] and not user:
            raise tornado.web.HTTPError(401, "Sign in to start a test.")
        if not self.settings["limiter"].allow(user["id"] if user else self.visitor()):
            raise tornado.web.HTTPError(429, "Too many tests were started from here. Please try again in an hour.")
        who = self.who() or str(uuid.uuid4())
        attempt = await self.ask("create", test["id"], who)
        if not user:
            self.keep(VISITOR, who)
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


class Admin(Api):
    """What only the owner may do. Whoever is asking is checked before anything is read."""

    def prepare(self):
        super().prepare()
        if not self.user():
            raise tornado.web.HTTPError(401, "Sign in to open this page.")
        if not self.is_admin():
            raise tornado.web.HTTPError(403, "This page is for the site's owner.")
        if not hasattr(self.store, "save_test"):
            raise tornado.web.HTTPError(409, "Tests can be added only when the site is connected to Supabase.")


class AdminTests(Admin):
    async def get(self):
        await read_tests(self.application)
        self.finish({"tests": self.settings["shelf"], "levels": content.LEVELS, "figures": figures.STARTERS,
                     "skills": [{"key": k, "section": s, "area": a, "name": n} for k, (s, a, n) in content.SKILLS.items()]})


@tornado.web.stream_request_body
class Upload(Admin):
    """Takes a body larger than students may send, and only after it is known who is asking."""

    def prepare(self):
        self.parts = []
        super().prepare()
        self.request.connection.set_max_body_size(MAX_TEST)

    def data_received(self, chunk):
        self.parts.append(chunk)


class AdminPreview(Upload):
    """One question, {section, question}, drawn while the owner writes it. Nothing is kept."""

    async def post(self):
        try:
            data = json.loads(b"".join(self.parts))
            section, question = data["section"], data["question"]
        except (ValueError, KeyError, TypeError, RecursionError):
            raise tornado.web.HTTPError(400, "Expected a question")
        if section not in list(content.SECTIONS) or not isinstance(question, dict):
            raise tornado.web.HTTPError(400, "Expected a question")
        self.finish(await asyncio.get_running_loop().run_in_executor(None, content.preview, question, section))


class AdminFile(Upload):
    """A test. It is checked always, and kept if the address says ?save=publish, ?save=hide or, when it is not finished yet, ?save=draft."""

    async def post(self):
        test, problems = await asyncio.get_running_loop().run_in_executor(None, content.read, b"".join(self.parts))
        save = self.get_query_argument("save", "")
        old = self.tests.get(content.test_id(test))
        if save == "draft":
            return await self.draft(test, problems)
        if problems:
            return self.finish({"problems": problems[:40], "more": max(0, len(problems) - 40)})
        if await self.in_use(old, test):
            return self.finish({"problems": [f"Students have already taken a test with the id \"{test['id']}\", and its questions are different. "
                                             "Give this file another id, then hide the old test."], "more": 0, "copy": True})
        if save in ("publish", "hide"):
            await self.ask("save_test", test, save == "publish")
            await read_tests(self.application)
            log.info("Test %s was saved from the admin page (%s)", test["id"], save)
        self.finish({"problems": [], "test": content.summary(test), "replaces": old["title"] if old else None, "saved": save in ("publish", "hide")})

    async def in_use(self, old, test):
        """Whether students have answers to questions that this version no longer has."""
        return bool(old) and content.question_ids(old) != content.question_ids(test) and await self.ask("attempted", old["id"])

    async def draft(self, test, problems):
        """An unfinished test is kept hidden, unless it would take away one that students can see or have taken."""
        key = content.test_id(test)
        if not key:
            return self.finish({"problems": problems[:40], "more": 0, "saved": False})
        old = self.tests.get(key)
        if old and key not in self.settings["hidden"]:
            raise tornado.web.HTTPError(409, "This test is on the site, so it has no draft. Publish the changes, or hide the test first.")
        if old and (await self.ask("attempted", key) if problems else await self.in_use(old, test)):
            raise tornado.web.HTTPError(409, "Students have taken this test, so an unfinished version cannot replace it. Make a copy instead.")
        await self.ask("save_test", test, False)
        await read_tests(self.application)
        self.finish({"problems": problems[:40], "more": max(0, len(problems) - 40), "saved": True})


class AdminTest(Admin):
    def get(self, test_id):
        """The file itself, answers included, to keep or to correct. Unfinished ones too."""
        if test_id not in self.settings["files"]:
            raise tornado.web.HTTPError(404, "This test was not found.")
        self.set_header("Content-Type", "application/json; charset=utf-8")
        self.set_header("Content-Disposition", f'attachment; filename="{test_id}.json"')
        self.finish(json.dumps(self.settings["files"][test_id], ensure_ascii=False, indent=2))

    async def post(self, test_id):
        published = self.body().get("published")
        if test_id not in self.tests or not isinstance(published, bool):
            raise tornado.web.HTTPError(404, "This test was not found.")
        await self.ask("publish", test_id, published)
        await read_tests(self.application)
        self.finish({"tests": self.settings["shelf"]})


class Guide(Admin):
    def get(self):
        self.set_header("Content-Type", "text/markdown; charset=utf-8")
        self.set_header("Content-Disposition", 'attachment; filename="test-file-guide.md"')
        self.finish(content.guide())


class Example(Admin):
    def get(self):
        self.set_header("Content-Type", "application/json; charset=utf-8")
        self.set_header("Content-Disposition", 'attachment; filename="example-test.json"')
        with open(os.path.join(ROOT, "exam", "example.json"), "rb") as f:
            self.finish(f.read())


class NotFound(Api):
    def prepare(self):
        raise tornado.web.HTTPError(404, "Not found")


class Files(tornado.web.StaticFileHandler):
    def set_extra_headers(self, path):
        for k, v in self.settings["headers"].items():
            self.set_header(k, v)
        self.set_header("Cache-Control", "public, max-age=31536000" if path.startswith("fonts") else "no-cache")


def make_app(tests=None, db=None, google=None, admins=()):
    db = db or store.from_environment(os.environ.get("DB_PATH") or os.path.join(ROOT, "data", "local.sqlite3"))
    if tests is None:  # with Supabase the tests come from there: see keep_tests
        tests = {} if hasattr(db, "tests") else content.load(os.environ.get("CONTENT_DIR") or os.path.join(ROOT, "content"))
    return tornado.web.Application([
        (r"/api/health", Health), (r"/api/config", Config), (r"/api/signin", SignIn), (r"/api/signout", SignOut),
        (r"/api/attempts", Attempts),
        (rf"/api/attempts/{UUID}", Attempt), (rf"/api/attempts/{UUID}/modules/(\d)", Module),
        (rf"/api/attempts/{UUID}/modules/(\d)/begin", Begin), (rf"/api/attempts/{UUID}/results", Results),
        (r"/api/admin/tests", AdminTests), (r"/api/admin/file", AdminFile), (r"/api/admin/example", Example),
        (r"/api/admin/guide", Guide), (r"/api/admin/preview", AdminPreview),
        (r"/api/admin/tests/([a-z0-9][a-z0-9-]{0,60})", AdminTest),
        (r"/api/.*", NotFound),
        (r"/(.*)", Files, {"path": os.path.join(ROOT, "public"), "default_filename": "index.html"}),
    ], tests=tests, hidden=set(), shelf=[], files={}, reading=asyncio.Lock(), admins=set(admins), store=db, limiter=Limiter(STARTS_PER_HOUR), sign_ins=Limiter(SIGN_INS_PER_HOUR), google=google,
        headers=headers(bool(google)), cookie_secret=signin.cookie_secret(), compress_response=True)


async def read_tests(app):
    """Takes the tests from the database. One with a mistake is left out and named in the log. Hidden ones stay for those who have taken them."""
    async with app.settings["reading"]:  # one at a time, so that an older answer cannot replace a newer one
        rows = await asyncio.get_running_loop().run_in_executor(None, app.settings["store"].tests)
        found, hidden, shelf, files = {}, set(), [], {}
        for row in rows:
            problems = content.check(row["body"])
            files[row["id"]] = row["body"]
            title = row["body"].get("title") if isinstance(row["body"], dict) else ""
            shelf.append({"id": row["id"], "published": row["published"], "updated": row["updated_at"], "problems": problems[:5], "left": len(problems),
                          "title": title if isinstance(title, str) and title else row["id"], **({} if problems else {"test": content.summary(row["body"])})})
            if problems:
                if row["published"]:  # an unfinished draft is nothing to worry about
                    log.error("Test %s is not shown: %s", row["id"], "; ".join(problems[:5]))
                continue
            found[row["id"]] = row["body"]
            if not row["published"]:
                hidden.add(row["id"])
        if set(found) != set(app.settings["tests"]):
            log.info("Tests from the database: %s", ", ".join(found) or "none")
        app.settings.update(tests=found, hidden=hidden, shelf=shelf, files=files)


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
    app = make_app(google=signin.from_environment(), admins=signin.admins())
    from_database = hasattr(app.settings["store"], "tests")
    if from_database:  # so that a visitor who wakes the server does not see a site without tests
        try:
            await asyncio.wait_for(read_tests(app), 15)
        except Exception:
            log.exception("The tests are not here yet")
    reader = asyncio.create_task(keep_tests(app)) if from_database else None  # noqa: F841 (kept so that it is not collected)
    port = int(os.environ.get("PORT", 8080))
    app.listen(port, max_body_size=MAX_BODY)
    log.info("%s is on port %s, attempts are kept in %s", SITE_NAME, port, "Supabase" if from_database else "SQLite")
    await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(main())
