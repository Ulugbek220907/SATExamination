#!/usr/bin/env python3
"""
Makes preview/supabase-setup.sql: the tables and every test in content/, as one file for the owner to paste into Supabase's
SQL Editor. Safe to run again: a test that is there already is replaced.

THE FILE HOLDS THE ANSWERS. It is for the owner only and is not in git.
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from exam import content  # noqa: E402


def main():
    with open(os.path.join(ROOT, "supabase", "schema.sql"), encoding="utf-8") as f:
        out = [f.read()]
    tests = content.load(os.path.join(ROOT, "content"))
    for test in tests.values():
        body = json.dumps(test, ensure_ascii=False, separators=(",", ":"))
        assert "$body$" not in body
        out.append(f"insert into public.tests (id, published, body) values ('{test['id']}', true, $body${body}$body$::jsonb)\n"
                   "on conflict (id) do update set published = true, body = excluded.body, updated_at = now();")
    out.append("select id, published, jsonb_array_length(body->'modules') as modules from public.tests order by id;")
    os.makedirs(os.path.join(ROOT, "preview"), exist_ok=True)
    path = os.path.join(ROOT, "preview", "supabase-setup.sql")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    print(f"{path}: {len(tests)} tests, {os.path.getsize(path) // 1024} KB")


if __name__ == "__main__":
    main()
