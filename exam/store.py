"""
Where attempts are kept: Supabase when SUPABASE_URL and SUPABASE_SECRET_KEY are set, SQLite on this computer otherwise.
Both have the same methods. The Supabase tables are in supabase/schema.sql, and there the tests come from the database too.
"""

import datetime
import json
import logging
import os
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

log = logging.getLogger("exam.store")
HISTORY = 50  # attempts on the Progress page


class StoreError(Exception):
    """The database did not answer, or refused."""


def _attempt(attempt_id, test_id):
    return {"id": attempt_id, "test_id": test_id, "module": 0, "answers": {}, "module_started": None, "finished": None}


class SqliteStore:
    COLUMNS = {"visitor": "text", "correct": "integer", "total": "integer"}  # added after the first version

    def __init__(self, path):
        if path != ":memory:":
            os.makedirs(os.path.dirname(path), exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute("create table if not exists attempts (id text primary key, test_id text not null, module integer not null,"
                         " answers text not null, module_started real, created real not null, finished real)")
        have = {row[1] for row in self._db.execute("pragma table_info(attempts)")}
        for name, kind in self.COLUMNS.items():
            if name not in have:
                self._db.execute(f"alter table attempts add column {name} {kind}")
        self._db.commit()

    def create(self, test_id, visitor=None):
        attempt = _attempt(str(uuid.uuid4()), test_id)
        with self._lock:
            self._db.execute("insert into attempts (id, test_id, visitor, module, answers, created) values (?,?,?,0,'{}',?)",
                             (attempt["id"], test_id, visitor, time.time()))
            self._db.commit()
        return attempt

    def get(self, attempt_id):
        with self._lock:
            row = self._db.execute("select id, test_id, module, answers, module_started, finished from attempts where id=?",
                                   (attempt_id,)).fetchone()
        if not row:
            return None
        return {"id": row[0], "test_id": row[1], "module": row[2], "answers": json.loads(row[3]), "module_started": row[4], "finished": row[5]}

    def history(self, visitor):
        with self._lock:
            rows = self._db.execute("select id, test_id, created, finished, correct, total from attempts where visitor=?"
                                    " order by created desc limit ?", (visitor, HISTORY)).fetchall()
        return [dict(zip(("id", "test", "created", "finished", "right", "total"), r)) for r in rows]

    def begin_module(self, attempt):
        """Start the clock of the open module. A second call changes nothing, so a refresh cannot win time."""
        with self._lock:
            self._db.execute("update attempts set module_started=? where id=? and module=? and module_started is null and finished is null",
                             (time.time(), attempt["id"], attempt["module"]))
            self._db.commit()

    def close_module(self, attempt, answers, result=None):
        """
        Save a finished module and move on; `result` (right, total) closes the whole test. Returns False if that module was
        closed already (a second tab, a double tap): the update names the module it expects, so it can only succeed once.
        """
        right, total = result or (None, None)
        with self._lock:
            done = self._db.execute(
                "update attempts set answers=?, module=module+1, module_started=null, finished=?, correct=?, total=?"
                " where id=? and module=? and module_started is not null and finished is null",
                (json.dumps({**attempt["answers"], **answers}), time.time() if result else None, right, total, attempt["id"], attempt["module"])).rowcount
            self._db.commit()
        return done == 1


def _iso(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).isoformat()


def _seconds(text):
    return datetime.datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp() if text else None


class SupabaseStore:
    """The same over Supabase's REST API. The key is the project's secret key; it stays on the server."""

    def __init__(self, url, key, timeout=12):
        self.base = url.rstrip("/") + "/rest/v1/"
        self.timeout = timeout
        self.headers = {"apikey": key, "Content-Type": "application/json", "Accept": "application/json"}
        if not key.startswith("sb_"):  # the older keys are tokens and go in both headers
            self.headers["Authorization"] = f"Bearer {key}"

    def _call(self, method, table, query, body=None, prefer=None):
        headers = {**self.headers, **({"Prefer": prefer} if prefer else {})}
        request = urllib.request.Request(self.base + table + "?" + urllib.parse.urlencode(query), method=method, headers=headers,
                                         data=None if body is None else json.dumps(body).encode())
        # Asking twice is safe for everything but an insert: each update names the state it expects.
        for last in ([True] if method == "POST" else [False, True]):
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as answer:
                    raw = answer.read()
                    return json.loads(raw) if raw else []
            except urllib.error.HTTPError as e:
                if last or e.code < 500:
                    log.error("Supabase refused %s %s: %s %s", method, table, e.code, e.read()[:300].decode("utf-8", "replace"))
                    raise StoreError(f"{method} {table}: {e.code}") from e
            except (OSError, ValueError) as e:
                if last:
                    log.error("Supabase did not answer %s %s: %s", method, table, e)
                    raise StoreError(f"{method} {table}") from e

    def tests(self):
        return [row["body"] for row in self._call("GET", "tests", {"select": "body", "published": "is.true", "order": "id"})]

    def create(self, test_id, visitor=None):
        attempt = _attempt(str(uuid.uuid4()), test_id)
        self._call("POST", "attempts", {}, {"id": attempt["id"], "test_id": test_id, "visitor": visitor, "created": _iso(time.time())}, "return=minimal")
        return attempt

    def get(self, attempt_id):
        rows = self._call("GET", "attempts", {"select": "id,test_id,module,answers,module_started,finished", "id": f"eq.{attempt_id}"})
        if not rows:
            return None
        return {**rows[0], "module_started": _seconds(rows[0]["module_started"]), "finished": _seconds(rows[0]["finished"])}

    def history(self, visitor):
        rows = self._call("GET", "attempts", {"select": "id,test:test_id,created,finished,right:correct,total", "visitor": f"eq.{visitor}",
                                              "order": "created.desc", "limit": HISTORY})
        return [{**r, "created": _seconds(r["created"]), "finished": _seconds(r["finished"])} for r in rows]

    def begin_module(self, attempt):
        self._call("PATCH", "attempts", {"id": f"eq.{attempt['id']}", "module": f"eq.{attempt['module']}", "module_started": "is.null", "finished": "is.null"},
                   {"module_started": _iso(time.time())}, "return=minimal")

    def close_module(self, attempt, answers, result=None):
        change = {"answers": {**attempt["answers"], **answers}, "module": attempt["module"] + 1, "module_started": None}
        if result:
            change.update(finished=_iso(time.time()), correct=result[0], total=result[1])
        rows = self._call("PATCH", "attempts", {"id": f"eq.{attempt['id']}", "module": f"eq.{attempt['module']}", "module_started": "not.is.null",
                                                "finished": "is.null", "select": "id"}, change, "return=representation")
        return len(rows) == 1


def from_environment(path):
    url, key = (os.environ.get(k, "").strip() for k in ("SUPABASE_URL", "SUPABASE_SECRET_KEY"))
    if url and key:
        return SupabaseStore(url, key)
    if url or key:
        log.warning("Supabase needs both SUPABASE_URL and SUPABASE_SECRET_KEY. Until then attempts are kept on this machine only.")
    return SqliteStore(path)
