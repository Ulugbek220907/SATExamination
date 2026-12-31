"""
Where attempts are kept: Supabase when SUPABASE_URL and SUPABASE_SECRET_KEY are set, SQLite on this computer otherwise.
Both have the same methods. The Supabase tables are in supabase/schema.sql, and there the tests come from the database too.
"""

import datetime
import http.client
import json
import logging
import os
import queue
import sqlite3
import threading
import time
import urllib.parse
import uuid

log = logging.getLogger("exam.store")
HISTORY = 50  # attempts looked at for a student's last results


class StoreError(Exception):
    """The database did not answer, or refused."""


def _attempt(attempt_id, test_id, visitor):
    """`visitor` is whose attempt it is: an account, or a browser's random number where there is no sign-in."""
    return {"id": attempt_id, "test_id": test_id, "visitor": visitor, "module": 0, "answers": {}, "module_started": None, "finished": None}


class SqliteStore:
    COLUMNS = {"visitor": "text", "correct": "integer", "total": "integer"}  # added after the first version

    def __init__(self, path):
        if path != ":memory:":
            os.makedirs(os.path.dirname(path), exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute("create table if not exists attempts (id text primary key, test_id text not null, module integer not null,"
                         " answers text not null, module_started real, created real not null, finished real)")
        self._db.execute("create table if not exists users (id text primary key, google_sub text not null unique, email text not null,"
                         " name text not null, created real not null, last_seen real not null)")
        have = {row[1] for row in self._db.execute("pragma table_info(attempts)")}
        for name, kind in self.COLUMNS.items():
            if name not in have:
                self._db.execute(f"alter table attempts add column {name} {kind}")
        self._db.commit()

    def user(self, sub, email, name):
        """The account of a Google user, made at the first sign-in."""
        now = time.time()
        with self._lock:
            self._db.execute("insert into users (id, google_sub, email, name, created, last_seen) values (?,?,?,?,?,?) on conflict (google_sub)"
                             " do update set email=excluded.email, name=excluded.name, last_seen=excluded.last_seen", (str(uuid.uuid4()), sub, email, name, now, now))
            self._db.commit()
            row = self._db.execute("select id, email, name from users where google_sub=?", (sub,)).fetchone()
        return dict(zip(("id", "email", "name"), row))

    def adopt(self, browser, user_id):
        """Gives an account the tests this browser did before anyone signed in."""
        with self._lock:
            self._db.execute("update attempts set visitor=? where visitor=?", (user_id, browser))
            self._db.commit()

    def create(self, test_id, visitor=None):
        attempt = _attempt(str(uuid.uuid4()), test_id, visitor)
        with self._lock:
            self._db.execute("insert into attempts (id, test_id, visitor, module, answers, created) values (?,?,?,0,'{}',?)",
                             (attempt["id"], test_id, visitor, time.time()))
            self._db.commit()
        return attempt

    def get(self, attempt_id):
        with self._lock:
            row = self._db.execute("select id, test_id, module, answers, module_started, finished, visitor from attempts where id=?",
                                   (attempt_id,)).fetchone()
        if not row:
            return None
        return {"id": row[0], "test_id": row[1], "module": row[2], "answers": json.loads(row[3]), "module_started": row[4],
                "finished": row[5], "visitor": row[6]}

    def history(self, visitor):
        with self._lock:
            rows = self._db.execute("select id, test_id, created, finished, correct, total from attempts where visitor=?"
                                    " order by created desc limit ?", (visitor, HISTORY)).fetchall()
        return [dict(zip(("id", "test", "created", "finished", "right", "total"), r)) for r in rows]

    def begin_module(self, attempt):
        """Start the clock of the open module and return the attempt. A second call changes nothing, so a refresh cannot win time."""
        with self._lock:
            done = self._db.execute("update attempts set module_started=? where id=? and module=? and module_started is null and finished is null",
                             (time.time(), attempt["id"], attempt["module"])).rowcount
            self._db.commit()
        return self.get(attempt["id"]) if done else None

    def close_module(self, attempt, answers, result=None):
        """
        Save a finished module and move on; `result` (right, total) closes the whole test. Returns the attempt, or None if
        that module was closed already (a second tab, a double tap): the update names the module it expects, so it can only
        succeed once.
        """
        right, total = result or (None, None)
        with self._lock:
            done = self._db.execute(
                "update attempts set answers=?, module=module+1, module_started=null, finished=?, correct=?, total=?"
                " where id=? and module=? and module_started is not null and finished is null",
                (json.dumps({**attempt["answers"], **answers}), time.time() if result else None, right, total, attempt["id"], attempt["module"])).rowcount
            self._db.commit()
        return self.get(attempt["id"]) if done else None


def _iso(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).isoformat()


def _seconds(text):
    return datetime.datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp() if text else None


class SupabaseStore:
    """The same over Supabase's REST API. The key is the project's secret key; it stays on the server."""

    COLUMNS = "id,test_id,visitor,module,answers,module_started,finished"

    def __init__(self, url, key, timeout=12):
        self.url = urllib.parse.urlsplit(url.rstrip("/"))
        self.timeout = timeout
        self.idle = queue.LifoQueue()  # open connections: the database is far away, and a new one costs three trips
        self.headers = {"apikey": key, "Content-Type": "application/json", "Accept": "application/json"}
        if not key.startswith("sb_"):  # the older keys are tokens and go in both headers
            self.headers["Authorization"] = f"Bearer {key}"

    def _connection(self):
        try:
            return self.idle.get_nowait()
        except queue.Empty:
            kind = http.client.HTTPSConnection if self.url.scheme == "https" else http.client.HTTPConnection
            return kind(self.url.netloc, timeout=self.timeout)

    def _call(self, method, table, query, body=None, prefer=None):
        """
        Asked again if the connection was closed meanwhile or the database stumbled. That is safe: an update names the state it
        expects, and an insert brings its own id and is ignored if it is there already.
        """
        path = f"/rest/v1/{table}?{urllib.parse.urlencode(query)}"
        headers = {**self.headers, **({"Prefer": prefer} if prefer else {})}
        data = None if body is None else json.dumps(body).encode()
        trouble = None
        for _ in range(3):
            connection = self._connection()
            try:
                connection.request(method, path, data, headers)
                answer = connection.getresponse()
                raw = answer.read()
            except (OSError, http.client.HTTPException) as e:
                connection.close()
                trouble = repr(e)
                continue
            self.idle.put(connection)
            if answer.status < 300:
                return json.loads(raw) if raw else []
            trouble = f"{answer.status} {raw[:300].decode('utf-8', 'replace')}"
            if answer.status < 500:
                break
        log.error("Supabase, %s %s: %s", method, table, trouble)
        raise StoreError(f"{method} {table}")

    @staticmethod
    def _row(rows):
        if not rows:
            return None
        return {**rows[0], "module_started": _seconds(rows[0]["module_started"]), "finished": _seconds(rows[0]["finished"])}

    def tests(self):
        """Every test, hidden ones too: [{id, body, published, updated_at}]."""
        return self._call("GET", "tests", {"select": "id,body,published,updated_at", "order": "id"})

    def save_test(self, test, published):
        self._call("POST", "tests", {"on_conflict": "id"}, {"id": test["id"], "body": test, "published": published, "updated_at": _iso(time.time())},
                   "return=minimal,resolution=merge-duplicates")

    def publish(self, test_id, published):
        self._call("PATCH", "tests", {"id": f"eq.{test_id}"}, {"published": published}, "return=minimal")

    def attempted(self, test_id):
        """Whether any student has started this test."""
        return bool(self._call("GET", "attempts", {"select": "id", "test_id": f"eq.{test_id}", "limit": 1}))

    def user(self, sub, email, name):
        return self._call("POST", "users", {"on_conflict": "google_sub", "select": "id,email,name"},
                          {"google_sub": sub, "email": email, "name": name, "last_seen": _iso(time.time())},
                          "return=representation,resolution=merge-duplicates")[0]

    def adopt(self, browser, user_id):
        self._call("PATCH", "attempts", {"visitor": f"eq.{browser}"}, {"visitor": user_id}, "return=minimal")

    def create(self, test_id, visitor=None):
        attempt = _attempt(str(uuid.uuid4()), test_id, visitor)
        self._call("POST", "attempts", {}, {"id": attempt["id"], "test_id": test_id, "visitor": visitor, "created": _iso(time.time())},
                   "return=minimal,resolution=ignore-duplicates")
        return attempt

    def get(self, attempt_id):
        return self._row(self._call("GET", "attempts", {"select": self.COLUMNS, "id": f"eq.{attempt_id}"}))

    def history(self, visitor):
        rows = self._call("GET", "attempts", {"select": "id,test:test_id,created,finished,right:correct,total", "visitor": f"eq.{visitor}",
                                              "order": "created.desc", "limit": HISTORY})
        return [{**r, "created": _seconds(r["created"]), "finished": _seconds(r["finished"])} for r in rows]

    def _advance(self, attempt, started, change):
        """Changes the attempt only if it is still in the module, and with the clock, that the server saw."""
        return self._row(self._call("PATCH", "attempts", {"id": f"eq.{attempt['id']}", "module": f"eq.{attempt['module']}", "module_started": started,
                                                          "finished": "is.null", "select": self.COLUMNS}, change, "return=representation"))

    def begin_module(self, attempt):
        return self._advance(attempt, "is.null", {"module_started": _iso(time.time())})

    def close_module(self, attempt, answers, result=None):
        change = {"answers": {**attempt["answers"], **answers}, "module": attempt["module"] + 1, "module_started": None}
        if result:
            change.update(finished=_iso(time.time()), correct=result[0], total=result[1])
        return self._advance(attempt, "not.is.null", change)


def from_environment(path):
    url, key = (os.environ.get(k, "").strip() for k in ("SUPABASE_URL", "SUPABASE_SECRET_KEY"))
    if url and key:
        return SupabaseStore(url, key)
    if url or key:
        log.warning("Supabase needs both SUPABASE_URL and SUPABASE_SECRET_KEY. Until then attempts are kept on this machine only.")
    return SqliteStore(path)
