#!/usr/bin/env python3
"""Checks every test in content/. Prints what is wrong and exits with an error if anything is."""

import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from exam import content  # noqa: E402

files = sorted(glob.glob(os.path.join(ROOT, "content", "*.json")))
failed = 0
for path in files:
    with open(path, encoding="utf-8") as f:
        problems = content.check(json.load(f))
    print(f"{os.path.basename(path)}: {'ok' if not problems else str(len(problems)) + ' problems'}")
    for p in problems:
        print("  -", p)
    failed += len(problems)
print(f"{len(files)} files checked" if files else "No tests in content/ (questions are kept out of git for now)")
sys.exit(1 if failed else 0)
