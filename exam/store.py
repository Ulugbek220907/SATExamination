"""
Where attempts are kept. SQLite on this computer for now; the same tables in Supabase are in supabase/schema.sql.
"""

import json
import os
import sqlite3
import threading
import time
import uuid


class SqliteStore:
    def __init__(self, path):
        if path != ":memory:":
            os.makedirs(os.path.dirname(path), exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute("create table if not exists attempts (id text primary key, test_id text not null, module integer not null,"
                         " answers text not null, module_started real, created real not null, finished real)")
        self._db.commit()

    def create(self, test_id):
        now = time.time()
        attempt = {"id": str(uuid.uuid4()), "test_id": test_id, "module": 0, "answers": {}, "module_started": None, "finished": None}
        with self._lock:
            self._db.execute("insert into attempts values (?,?,?,?,?,?,?)", (attempt["id"], test_id, 0, "{}", None, now, None))
            self._db.commit()
        return attempt

    def get(self, attempt_id):
        with self._lock:
            row = self._db.execute("select id, test_id, module, answers, module_started, finished from attempts where id=?",
                                   (attempt_id,)).fetchone()
        if not row:
            return None
        return {"id": row[0], "test_id": row[1], "module": row[2], "answers": json.loads(row[3]), "module_started": row[4], "finished": row[5]}

    def begin_module(self, attempt):
        """Start the clock of the open module. A second call changes nothing, so a refresh cannot win time."""
        with self._lock:
            self._db.execute("update attempts set module_started=? where id=? and module=? and module_started is null and finished is null",
                             (time.time(), attempt["id"], attempt["module"]))
            self._db.commit()

    def close_module(self, attempt, answers, last):
        """
        Save a finished module and move on. Returns False if that module was closed already (a second tab, a double
        tap): the update names the module it expects, so it can only succeed once.
        """
        now = time.time()
        with self._lock:
            done = self._db.execute(
                "update attempts set answers=?, module=module+1, module_started=null, finished=? where id=? and module=? and module_started is not null"
                " and finished is null",
                (json.dumps({**attempt["answers"], **answers}), now if last else None, attempt["id"], attempt["module"])).rowcount
            self._db.commit()
        return done == 1
