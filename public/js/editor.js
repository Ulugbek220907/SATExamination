/**
 * The owner writes a test here, question by question, and sees each one as a student will. The server draws it and says what is
 * missing. Every change is kept in this browser at once; "Save draft" keeps it in the database, hidden, and "Publish" puts it on the site.
 */
(function () {
  "use strict";
  const { esc, store } = window.examScreen;
  const SECTIONS = { rw: "Reading and Writing", math: "Math" }, LETTERS = ["A", "B", "C", "D"];
  const INTRO = "While researching a topic, a student has taken the following notes:";
  const KINDS = { graph: "Graph in the xy-plane", table: "Table", bars: "Bar graph", lines: "Line graph", shape: "Shape", drawing: "Your own SVG code" };
  const paragraphs = (t) => t.split(/\n\s*\n/).map((p) => p.trim().replace(/\s*\n\s*/g, " ")).filter(Boolean);
  const lines = (t) => t.split("\n").map((p) => p.trim()).filter(Boolean);
  const fresh = (section, source = "") => ({ id: `${section === "rw" ? "rw" : "m"}-${Math.random().toString(36).slice(2, 8)}`, type: "choice", source, figures: [] });
  /** Code with one line for each part, so that it can be read and changed by hand. */
  const pretty = (v) => `{\n${Object.entries(v).map(([k, x]) => `  ${JSON.stringify(k)}: ${JSON.stringify(x).replace(/,(?=[[{"\d-])/g, ", ").replace(/":(?=\S)/g, '": ')}`).join(",\n")}\n}`;

  window.siteEditor = async function (main, id, { refresh, retitle }) {
    const call = window.adminCall, KEY = `admin:${id}`;
    let test, saved, shelf, kit, at = { m: 0, q: 0 }, timer = 0, asked = 0;
    const bad = new Map(); // question id: what is missing in it
    try {
      kit = await call("tests");
      shelf = kit.tests.find((t) => t.id === id);
      saved = await call(`tests/${id}`);
    } catch (e) {
      main.innerHTML = `<p>${esc(e.message)}</p><p class="act">${e.status === 401 ? '<button class="btn" data-a="signin">Sign in</button>' : '<a class="btn" href="#/admin">Back to Admin</a>'}</p>`;
      return;
    }
    const kinds = [...new Set(kit.figures.map((f) => f.kind))];

    /** From the file to the form: figures become a list of code texts. */
    const unpack = (file) => ({ ...file, modules: (file.modules || []).map((m) => ({ ...m, questions: (m.questions || []).map((q) => {
      const out = { ...q, figures: [] };
      kinds.forEach((k) => {
        if (!(k in q)) return;
        delete out[k];
        const v = q[k], own = k === "drawing" && v && typeof v === "object";
        out.figures.push(own ? { kind: k, svg: [].concat(v.svg || "").join("\n"), alt: v.alt || "" } : { kind: k, code: typeof v === "string" ? v : pretty(v) });
      });
      return out;
    }) })) });

    /** From the form to the file: only what this kind of question needs, and nothing empty. */
    function pack(q) {
      const { figures, ...rest } = q, out = { ...rest };
      if (q.type === "typed") ["options", "answer", "why_wrong"].forEach((k) => delete out[k]);
      else {
        delete out.accept;
        out.options = Object.fromEntries(LETTERS.map((k) => [k, (q.options || {})[k] || ""]));
        out.why_wrong = Object.fromEntries(LETTERS.filter((k) => k !== q.answer && (q.why_wrong || {})[k]).map((k) => [k, q.why_wrong[k]]));
      }
      if ((q.notes || []).length) out.notes_intro = q.notes_intro || INTRO; else delete out.notes_intro;
      figures.forEach((f) => {
        if (f.kind === "drawing" && f.svg !== undefined) { out.drawing = { svg: f.svg, alt: f.alt }; return; }
        try { out[f.kind] = JSON.parse(f.code); } catch (e) { out[f.kind] = f.code || " "; } // a mistake in the code is kept as it was typed
      });
      Object.keys(out).forEach((k) => { if (out[k] === "" || (Array.isArray(out[k]) && !out[k].length)) delete out[k]; });
      return out;
    }
    const file = () => ({ ...test, modules: test.modules.map((m) => ({ ...m, questions: m.questions.map(pack) })) });
    /** The database sorts the parts of an object in its own way, so two files are compared with their parts sorted. */
    const same = (a, b) => { const flat = (v) => JSON.stringify(v, (k, x) => (x && typeof x === "object" && !Array.isArray(x) ? Object.fromEntries(Object.entries(x).sort(([p], [r]) => (p < r ? -1 : 1))) : x)); return flat(a) === flat(b); };

    const kept = store.get(KEY);
    test = unpack(kept || saved);
    if (!test.modules.length) test.modules = [{ section: "rw", seconds: 1920, questions: [] }];
    saved = (() => { const mine = test; test = unpack(saved); const f = file(); test = mine; return f; })();
    const changed = () => !same(file(), saved);

    const mod = () => test.modules[at.m], now = () => mod() && mod().questions[at.q];
    const $ = (q) => main.querySelector(q);

    main.innerHTML = `<div class="ed"><div class="ed-bar"><a href="#/admin">All tests</a><label class="sr-only" for="ed-title">Name of the test</label><input id="ed-title" maxlength="80" value="${esc(test.title || "")}">
        <span class="ed-state" role="status"></span><div><button class="btn line" data-e="draft">Save draft</button><button class="btn" data-e="publish">Publish</button></div></div>
      <div class="ed-out" role="alert"></div>
      <nav class="ed-nav" aria-label="Questions"></nav><form class="ed-form"></form>
      <section class="ed-view" aria-label="How a student sees it"><div class="sheet"></div></section></div>`;
    retitle(esc(test.title || "Edit a test"));
    $(".ed-form").onsubmit = (e) => e.preventDefault();

    // -- the list of questions --------------------------------------------------------------------------------------------

    function nav() {
      $(".ed-nav").innerHTML = test.modules.map((m, i) => `<div><h2>${SECTIONS[m.section] || "Section"}</h2>
          <label class="mins"><input type="number" min="1" max="180" value="${Math.round((m.seconds || 0) / 60)}" data-mins="${i}"> minutes</label>
          <ol>${m.questions.map((q, n) => `<li><button data-go="${i}.${n}" class="${bad.has(q.id) ? (bad.get(q.id).length ? "todo" : "done") : ""}"${i === at.m && n === at.q ? ' aria-current="true"' : ""}
            aria-label="Question ${n + 1}${bad.has(q.id) ? (bad.get(q.id).length ? ", not finished" : ", finished") : ""}">${n + 1}</button></li>`).join("")}<li><button data-add="${i}" aria-label="Add a question">+</button></li></ol>
          ${m.questions.length ? "" : `<button class="ed-link" data-cut="${i}">Remove this section</button>`}</div>`).join("")
        + `<div class="ed-more">${test.modules.length < 9 ? '<button class="ed-link" data-section="rw">Add a Reading and Writing section</button><button class="ed-link" data-section="math">Add a Math section</button>' : ""}</div>`;
    }

    function state(text) {
      $(".ed-state").textContent = text || (changed() ? "Kept in this browser, not saved yet" : shelf.published ? "On the site" : "Saved, hidden");
      $('[data-e="draft"]').hidden = shelf.published;
      $('[data-e="publish"]').textContent = shelf.published ? "Publish changes" : "Publish";
    }

    // -- the form --------------------------------------------------------------------------------------------------------

    const area = (key, label, value, help, rows = 3) => `<div class="f"><label for="f-${key}">${label}</label>${help ? `<p id="h-${key}">${help}</p>` : ""}
      <textarea id="f-${key}" data-f="${key}" rows="${Math.min(16, Math.max(rows, Math.ceil((value || "").length / 62) + 1))}"${help ? ` aria-describedby="h-${key}"` : ""}>${esc(value || "")}</textarea></div>`;
    const pickOne = (key, label, value, list) => `<div class="f"><label for="f-${key}">${label}</label><select id="f-${key}" data-f="${key}"><option value="">Choose</option>${list}</select></div>`;
    const option = (k, name, value) => `<option value="${esc(k)}"${k === value ? " selected" : ""}>${esc(name)}</option>`;

    function form() {
      const q = now(), m = mod();
      if (!q) { $(".ed-form").innerHTML = "<p>Choose a question, or add one with +.</p>"; $(".sheet").innerHTML = ""; return; }
      const areas = new Map();
      kit.skills.filter((s) => s.section === m.section).forEach((s) => areas.set(s.area, (areas.get(s.area) || "") + option(s.key, s.name, q.skill)));
      const notes = m.section === "rw" && (q.skill === "synthesis" || (q.notes || []).length), o = q.options || {}, w = q.why_wrong || {};
      $(".ed-form").innerHTML = `<div class="ed-top"><h2>Question ${at.q + 1}</h2><div>
            <button class="ed-link" data-move="-1"${at.q ? "" : " disabled"}>Move up</button><button class="ed-link" data-move="1"${at.q + 1 < m.questions.length ? "" : " disabled"}>Move down</button><button class="ed-link" data-e="remove">Delete</button></div></div>
        <div class="f-row">${pickOne("skill", "Skill", q.skill, [...areas].map(([name, list]) => `<optgroup label="${esc(name)}">${list}</optgroup>`).join(""))}
          ${pickOne("level", "Level", q.level, kit.levels.map((l) => option(l, l[0].toUpperCase() + l.slice(1), q.level)).join(""))}
          ${m.section === "math" ? `<div class="f"><label for="f-type">Answer</label><select id="f-type" data-f="type">${option("choice", "Four options", q.type)}${option("typed", "Typed in", q.type)}</select></div>` : ""}</div>
        ${m.section === "rw" || (q.passage || []).length ? area("passage", "Text", (q.passage || []).join("\n\n"), notes ? "Leave it empty if the question has notes only." : "25 to 150 words. An empty line starts a new paragraph. ______ is the blank.", 6) : ""}
        ${notes ? area("notes", "Notes", (q.notes || []).join("\n"), "One note on each line.", 5) : ""}
        <div class="figs">${q.figures.map((f, i) => `<fieldset class="fig"><legend>${KINDS[f.kind] || f.kind}</legend>${f.svg !== undefined
          ? `<label for="svg-${i}">SVG code</label><textarea id="svg-${i}" data-fig="${i}.svg" rows="8" spellcheck="false" class="code">${esc(f.svg)}</textarea><label for="alt-${i}">What it shows, in one sentence</label><input id="alt-${i}" data-fig="${i}.alt" value="${esc(f.alt)}">`
          : `<label class="sr-only" for="code-${i}">Code</label><textarea id="code-${i}" data-fig="${i}.code" rows="${Math.min(14, f.code.split("\n").length + 1)}" spellcheck="false" class="code">${esc(f.code)}</textarea>`}
          <button class="ed-link" data-off="${i}">Remove the figure</button></fieldset>`).join("")}
          <div class="f"><label for="f-figure">Graph, table or drawing</label><p id="h-figure">It starts from an example. Change the numbers, and the picture changes. <a href="/api/admin/guide" download>All it can have is in the guide</a>.</p><select id="f-figure" aria-describedby="h-figure"><option value="">Add one</option>
            ${kit.figures.map((f, i) => (q.figures.some((x) => x.kind === f.kind) ? "" : `<option value="${i}">${esc(f.name)}</option>`)).join("")}</select></div></div>
        ${area("stem", "Question", q.stem, m.section === "math" ? "Maths goes between dollar signs: $x^2$, $\\frac{1}{2}$, $\\sqrt{3}$, $x \\le 5$. For money write \\$5." : "", 3)}
        ${q.type === "typed" ? `<div class="f"><label for="f-accept">Right answer</label><p id="h-accept">Such as 15/2. Equal values, such as 7.5, are accepted too. Put a comma between two different answers.</p><input id="f-accept" data-f="accept" aria-describedby="h-accept" value="${esc((q.accept || []).join(", "))}"></div>`
          : `<fieldset class="opts"><legend>Options. Mark the right one.</legend>${LETTERS.map((k) => `<div class="opt"><label><input type="radio" name="right" value="${k}"${q.answer === k ? " checked" : ""}><span class="sr-only">The right answer is</span><b>${k}</b></label>
              <div><input data-f="options.${k}" aria-label="Option ${k}" placeholder="Option ${k}" value="${esc(o[k] || "")}"><input data-f="why_wrong.${k}" class="whynot" aria-label="Why ${k} is wrong" placeholder="Why it is wrong" value="${esc(w[k] || "")}"${q.answer === k ? " hidden" : ""}></div></div>`).join("")}</fieldset>`}
        ${area("explanation", "Why the answer is right", (q.explanation || []).join("\n\n"), "", 3)}
        <div class="f"><label for="f-source">Source</label><p id="h-source">Written by us, or the author and title of a text in the public domain. Students do not see it.</p><input id="f-source" data-f="source" aria-describedby="h-source" value="${esc(q.source || "")}"></div>`;
    }

    // -- how it looks ------------------------------------------------------------------------------------------------------

    async function view() {
      const q = now(), mine = ++asked, n = at.q + 1;
      if (!q) return;
      let r;
      try {
        r = await call("preview", JSON.stringify({ section: mod().section, question: pack(q) }));
      } catch (e) {
        if (mine === asked) $(".sheet").innerHTML = `<p class="x-error">${esc(e.message)}</p>`;
        return;
      }
      if (mine !== asked || !main.isConnected) return;
      const broken = q.figures.filter((f) => f.code !== undefined).map((f) => { try { JSON.parse(f.code); return ""; } catch (e) { return `${f.kind}: the code has a mistake. ${e.message}`; } }).filter(Boolean);
      const problems = broken.length ? [...broken, ...r.problems.filter((p) => !/must be written as|shape is not right/.test(p))] : r.problems;
      bad.set(q.id, problems);
      nav();
      $(".sheet").innerHTML = `${problems.length ? `<div class="left"><h3>Left to do</h3><ul>${problems.map((p) => `<li>${esc(say(p))}</li>`).join("")}</ul></div>` : ""}
        ${r.stimulus ? `<div class="x-text">${r.stimulus}</div>` : ""}<div class="x-bar"><strong>${n}</strong></div><div class="x-stem">${r.stem}</div>
        ${r.options.length ? `<ul class="r-options">${r.options.map((o) => `<li class="${o.key === r.answer ? "key" : ""}"><b>${o.key}</b><div><p>${o.html}</p>${o.why && o.key !== r.answer ? `<p class="why">${o.why}</p>` : ""}</div></li>`).join("")}</ul>` : ""}
        ${r.accept ? `<p>Right answer: <b>${esc(r.accept)}</b></p>` : ""}${r.explanation.length ? `<div class="r-why"><h3>Why</h3>${r.explanation.map((p) => `<p>${p}</p>`).join("")}</div>` : ""}`;
    }

    /** The server's words, with the names the form uses. */
    const WORDS = { "skill is missing": "Choose the skill.", "level is missing": "Choose the level.", "stem is missing": "Write the question.", "explanation is missing": "Say why the answer is right.", "source is missing": "Name the source.",
      "answer must be A, B, C or D": "Mark the right option.", "two options are the same": "Two options are the same, or empty.", "why_wrong must explain every wrong option and only those": "Say why each wrong option is wrong.",
      "accept must list answers a student can type": "Write the right answer as a number, a decimal or a fraction." };
    const say = (p) => WORDS[p] || p[0].toUpperCase() + p.slice(1).replace(/\.?$/, ".");

    /** After a change: kept here at once, drawn when the typing stops. */
    function touched() {
      if (changed()) store.set(KEY, file()); else store.drop(KEY);
      state();
      clearTimeout(timer);
      timer = setTimeout(view, 350);
    }

    function open(m, q) {
      at = { m, q };
      form();
      nav();
      view();
    }

    /** All of the test is checked, and kept if `save` says so. */
    async function send(save) {
      const out = $(".ed-out"), buttons = main.querySelectorAll(".ed-bar button"), body = file();
      out.innerHTML = "";
      buttons.forEach((b) => { b.disabled = true; });
      if (save) state(save === "publish" ? "Publishing…" : "Saving…");
      try {
        const r = await call(`file${save ? `?save=${save}` : ""}`, JSON.stringify(body));
        const where = new Map();
        test.modules.forEach((m, i) => m.questions.forEach((q, n) => { bad.set(q.id, []); where.set(q.id, [i, n]); }));
        const rest = [];
        r.problems.forEach((p) => { const cut = p.indexOf(": "), key = p.slice(0, cut); if (where.has(key)) bad.get(key).push(p.slice(cut + 2)); else rest.push(p); });
        if (r.more) test.modules.forEach((m) => m.questions.forEach((q) => { if (!bad.get(q.id).length) bad.delete(q.id); })); // not all were named
        if (r.saved) {
          saved = body;
          if (!changed()) store.drop(KEY);
          shelf = (await call("tests")).tests.find((t) => t.id === id) || shelf;
          if (save === "publish") { await refresh(); out.innerHTML = '<p class="fine">It is on the site. <a href="#/">See the home page</a></p>'; }
        } else if (save === "publish") {
          const first = [...where].filter(([key]) => (bad.get(key) || []).length);
          out.innerHTML = r.copy ? `<p>Students have already taken this test, so its questions cannot be added, removed or moved. You can correct their text and answers, or make a new test from this one.</p><button class="btn line" data-e="copy">Make a copy</button>`
            : `<p>It is not published yet. ${first.length ? `${first.length} ${first.length === 1 ? "question is" : "questions are"} not finished: ${first.slice(0, 12).map(([, [i, n]]) => `<button class="ed-link" data-go="${i}.${n}">${SECTIONS[test.modules[i].section]} ${n + 1}</button>`).join(" ")}` : ""} ${rest.map((p) => esc(say(p))).join(" ")}</p>`;
        }
      } catch (e) {
        out.innerHTML = `<p class="x-error">${esc(e.message)}</p>`;
      }
      buttons.forEach((b) => { b.disabled = false; });
      if (!main.isConnected) return;
      nav();
      state();
    }

    async function copy() {
      const taken = (await call("tests")).tests.map((t) => t.id);
      let n = 2;
      while (taken.includes(`${id.slice(0, 50)}-${n}`)) n += 1;
      const next = { ...file(), id: `${id.slice(0, 50)}-${n}`, title: `${(test.title || "").slice(0, 70)}, copy` };
      const r = await call("file?save=draft", JSON.stringify(next));
      if (!r.saved) throw new Error(r.problems[0]);
      store.drop(KEY);
      location.hash = `#/admin/edit/${next.id}`;
    }

    main.oninput = (e) => {
      const el = e.target, q = now(), v = el.value;
      if (el.id === "ed-title") test.title = v.trim();
      else if (el.dataset.mins) mod() && (test.modules[el.dataset.mins].seconds = Math.round(Number(v) * 60) || 0);
      else if (el.dataset.fig) { const [i, key] = el.dataset.fig.split("."); q.figures[i][key] = v; } else if (el.name === "right") {
        q.answer = v;
        main.querySelectorAll(".whynot").forEach((x) => { x.hidden = x.dataset.f === `why_wrong.${v}`; });
      } else if (el.dataset.f) {
        const [key, letter] = el.dataset.f.split(".");
        if (letter) q[key] = { ...q[key], [letter]: v.trim() };
        else q[key] = key === "passage" || key === "explanation" ? paragraphs(v) : key === "notes" ? lines(v) : key === "accept" ? v.split(",").map((x) => x.trim()).filter(Boolean) : v.trim();
        if (key === "skill" || key === "type") { form(); main.querySelector(`#f-${key}`).focus(); }
      } else if (el.id === "f-figure" && v) {
        const f = kit.figures[v];
        q.figures.push(f.kind === "drawing" ? { kind: f.kind, ...f.code } : { kind: f.kind, code: pretty(f.code) });
        form();
        main.querySelector(".fig:last-of-type textarea").focus();
      } else return;
      touched();
    };

    main.onclick = async (e) => {
      const b = e.target.closest("button");
      if (!b) return;
      const d = b.dataset, list = mod() ? mod().questions : [];
      if (d.go) { const [m, q] = d.go.split(".").map(Number); open(m, q); } else if (d.add) {
        const m = test.modules[d.add], before = m.questions[m.questions.length - 1];
        m.questions.push(fresh(m.section, before ? before.source : "")); // the source is usually the same as in the question before
        open(Number(d.add), m.questions.length - 1);
        touched();
        $("#f-skill").focus({ preventScroll: true });
      } else if (d.cut) { test.modules.splice(d.cut, 1); open(0, 0); touched(); } else if (d.section) {
        test.modules.push({ section: d.section, seconds: d.section === "rw" ? 1920 : 2100, questions: [fresh(d.section)] });
        open(test.modules.length - 1, 0);
        touched();
      } else if (d.move) {
        const to = at.q + Number(d.move);
        [list[at.q], list[to]] = [list[to], list[at.q]];
        open(at.m, to);
        touched();
      } else if (d.off) { now().figures.splice(d.off, 1); form(); touched(); } else if (d.e === "remove") {
        if (b.textContent === "Delete") { b.textContent = "Delete for good?"; return; }
        list.splice(at.q, 1);
        open(at.m, Math.max(0, at.q - 1));
        touched();
      } else if (d.e === "draft" || d.e === "publish") send(d.e === "draft" ? "draft" : "publish");
      else if (d.e === "copy") copy().catch((err) => { $(".ed-out").innerHTML = `<p class="x-error">${esc(err.message)}</p>`; });
      else if (d.e === "undo") { store.drop(KEY); window.dispatchEvent(new Event("hashchange")); }
    };

    open(0, 0);
    await send(""); // marks the questions that are finished
    if (kept && changed()) $(".ed-out").innerHTML = '<p>These are your changes from last time. They are only in this browser until you save them. <button class="ed-link" data-e="undo">Drop them</button></p>';
  };
})();
