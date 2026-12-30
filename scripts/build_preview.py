#!/usr/bin/env python3
"""
Makes preview/index.html: the whole site with one test in a single file, for the owner to try before anything is hosted.

THE FILE HOLDS THE ANSWERS. It is for the owner only; the real site never sends them during a test.
"""

import base64
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from exam import content  # noqa: E402

API = """
(function () {
  "use strict";
  // Stands in for the server: the same answers as server.py, from the data below.
  const D = JSON.parse(document.getElementById("data").textContent), KEY = "preview:attempts";
  let all = {};
  try { all = JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { /* nothing saved */ }
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(all)); } catch (e) { /* works without it */ } };
  const get = (id) => { if (!all[id]) throw Object.assign(new Error("This attempt was not found."), { status: 404 }); return all[id]; };
  const state = (id) => {
    const a = get(id);
    if (a.module >= D.modules.length) return { id, finished: true };
    const { questions, ...m } = D.modules[a.module];
    if (!a.begun) return { id, finished: false, started: false, module: { ...m, count: questions.length } };
    return { id, finished: false, started: true, module: { ...m, questions }, left: Math.max(0, Math.round(m.seconds - (Date.now() - a.begun) / 1000)) };
  };
  const value = (t) => { const [a, b] = t.replace("-", "").split("/"); return (t[0] === "-" ? -1 : 1) * (b === undefined ? Number(a || NaN) : Number(a || NaN) / Number(b || NaN)); };
  const marked = (id) => D.review.items.map((q) => {
    const given = get(id).answers[q.id] || "";
    const correct = q.type === "choice" ? given === q.answer : Boolean(given) && q.answer.split(" or ").some((k) => Math.abs(value(k) - value(given)) < 1e-9);
    return { ...q, given, correct };
  });
  window.examApi = {
    config: async () => D.config,
    history: async () => ({ items: Object.keys(all).reverse().map((id) => ({ id, test: D.config.tests[0].id, title: D.config.tests[0].title, created: all[id].at, finished: all[id].end || null,
      right: all[id].end ? marked(id).filter((q) => q.correct).length : null, total: D.review.items.length })) }),
    start: async () => { const id = "p" + Date.now(); all[id] = { module: 0, begun: 0, answers: {}, at: Date.now() / 1000 }; save(); return state(id); },
    state: async (id) => state(id),
    begin: async (id, n) => { const a = get(id); if (a.module === n && !a.begun) { a.begun = Date.now(); save(); } return state(id); },
    submit: async (id, n, answers) => { const a = get(id); if (a.module === n && a.begun) { Object.assign(a.answers, answers); a.module += 1; a.begun = 0; if (a.module === D.modules.length) a.end = Date.now() / 1000; save(); } return state(id); },
    results: async (id) => {
      const items = marked(id);
      return { ...D.review, items, right: items.filter((q) => q.correct).length };
    },
  };
})();
"""


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


def main():
    test = content.load(os.path.join(ROOT, "content"))[sys.argv[1] if len(sys.argv) > 1 else "sample"]
    data = {
        "config": {"name": os.environ.get("SITE_NAME", "SATuration"), "tests": [content.summary(test)]},
        "modules": [content.public_module(test, i) for i in range(len(test["modules"]))],
        "review": content.review(test, {}),
    }

    def font(m):
        with open(os.path.join(ROOT, "public", "fonts", m[1]), "rb") as f:
            return f'url("data:font/woff2;base64,{base64.b64encode(f.read()).decode()}")'

    def image(m):
        kind = "webp" if m[1].endswith(".webp") else "svg+xml"
        with open(os.path.join(ROOT, "public", "img", m[1]), "rb") as f:
            return f'url("data:image/{kind};base64,{base64.b64encode(f.read()).decode()}")'

    css = re.sub(r'url\("\.\./fonts/([^"]+)"\)', font, read("public", "css", "site.css")) + read("public", "css", "exam.css")
    css = re.sub(r'url\("\.\./img/([^"]+)"\)', image, css)
    scripts = [read("public", "js", "vendor", "lenis.min.js"), read("public", "js", "smooth.js"), API, read("public", "js", "exam.js"), read("public", "js", "app.js")]
    with open(os.path.join(ROOT, "public", "img", "pomegranate.mp4"), "rb") as f:
        film = f"data:video/mp4;base64,{base64.b64encode(f.read()).decode()}"
    assert "img/pomegranate.mp4" in scripts[-1]
    scripts[-1] = scripts[-1].replace("img/pomegranate.mp4", film)
    page = read("public", "index.html")
    page = re.sub(r'<link rel="stylesheet"[^>]*>\n', "", page)
    page = re.sub(r'<script src=[^>]*></script>\n', "", page)
    page = page.replace("</title>", '</title>\n<meta name="claude:search" content="A practice exam for the digital SAT, in the colours of Uzbek embroidery: two timed '
                        'sections, with a question map, marks for review, typed math answers and an explanation of every answer at the end.">', 1)
    page = page.replace("</head>", f"<style>{css}</style>\n</head>")
    body = f'<script type="application/json" id="data">{json.dumps(data, ensure_ascii=False).replace("<", chr(92) + "u003c")}</script>\n'
    body += "\n".join(f"<script>{s}</script>" for s in scripts)
    page = page.replace("</body>", body + "\n</body>")
    os.makedirs(os.path.join(ROOT, "preview"), exist_ok=True)
    out = os.path.join(ROOT, "preview", "index.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"{out}: {len(page) // 1024} KB")


if __name__ == "__main__":
    main()
