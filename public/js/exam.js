/**
 * The exam screen: one question at a time, a clock, marks for review, crossed-out options and the question map.
 *
 * Every change is saved in this browser at once, so a refresh or a lost connection loses nothing. The clock belongs to
 * the server: after a refresh the time left comes from there.
 */
(function () {
  "use strict";
  const api = window.examApi;
  const app = document.getElementById("app");
  const saveKey = (id, n) => `exam:${id}:${n}`;
  let s = null; // the open module: {id, module, answers, marked, crossed, at, deadline, crossing, hidden, review, sending}
  let tick = 0;

  const esc = (t) => String(t).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const store = {
    get(k) { try { return JSON.parse(localStorage.getItem(k)); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* private window: the test still works */ } },
    drop(k) { try { localStorage.removeItem(k); } catch (e) { /* nothing to drop */ } },
  };
  const save = () => store.set(saveKey(s.id, s.module.index), { answers: s.answers, marked: s.marked, crossed: s.crossed, at: s.at });
  const minutes = (sec) => `${Math.round(sec / 60)} minutes`;
  const clock = (sec) => `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, "0")}`;
  const left = () => Math.max(0, Math.ceil((s.deadline - Date.now()) / 1000));

  /** Shows whatever comes next: a module's introduction, its questions, or the results. */
  function show(state) {
    clearInterval(tick);
    if (state.finished) {
      document.body.classList.remove("in-exam");
      return window.siteApp.results(state.id);
    }
    document.body.classList.add("in-exam");
    window.scrollTo(0, 0);
    const m = state.module;
    if (!state.started) return intro(state.id, m);
    const saved = store.get(saveKey(state.id, m.index)) || {};
    s = {
      id: state.id, module: m, deadline: Date.now() + state.left * 1000, answers: saved.answers || {}, marked: saved.marked || {},
      crossed: saved.crossed || {}, at: Math.min(saved.at || 0, m.questions.length - 1), crossing: false, hidden: false, review: false, sending: false,
    };
    frame();
    question();
    tick = setInterval(onTick, 250);
    onTick();
  }

  function intro(id, m) {
    app.innerHTML = `<main class="x-intro"><p>Section ${m.index + 1} of ${m.of}</p><h1>${esc(m.title)}</h1>
      <p class="lead">${m.count} questions, ${minutes(m.seconds)}.</p>
      <p>${m.section === "math" ? "Some questions have four options. For the others you type the answer." : "Each question has its own short text and four options."}
      You can move between questions and change answers until you finish the section. After that it stays closed.</p>
      <button class="btn" data-x="begin">Begin</button><p class="x-error" role="alert"></p></main>`;
    app.querySelector("button").onclick = (e) => run(e.currentTarget, async () => show(await api.begin(id, m.index)));
  }

  async function run(button, job) {
    const error = app.querySelector(".x-error");
    button.disabled = true;
    if (error) error.textContent = "";
    try {
      await job();
    } catch (e) {
      if (error) error.textContent = `${e.message} Please try again.`;
      button.disabled = false;
    }
  }

  function frame() {
    const math = s.module.section === "math";
    app.innerHTML = `<div class="x">
      <header class="x-top"><h1>${esc(s.module.title)}</h1>
        <div class="x-clock"><span class="x-time" role="timer"></span><button class="x-tool" data-x="hide">Hide</button></div>
        <div class="x-tools">${math ? '<button class="x-tool" data-x="formulas">Formulas</button>' : ""}</div></header>
      <main class="x-main" tabindex="-1"></main>
      <footer class="x-foot"><button class="x-where" data-x="map" aria-haspopup="dialog"></button>
        <div><button class="btn line" data-x="back">Back</button><button class="btn" data-x="next">Next</button></div></footer>
      <dialog class="x-dialog"></dialog></div>`;
  }

  function question() {
    const main = app.querySelector(".x-main"), q = s.module.questions[s.at], n = s.module.questions.length;
    const split = s.module.section === "rw";
    app.querySelector('[data-x="back"]').hidden = !s.review && s.at === 0;
    app.querySelector('[data-x="next"]').textContent = s.review ? "Finish section" : "Next";
    app.querySelector(".x-where").textContent = s.review ? "All questions" : `Question ${s.at + 1} of ${n}`;
    app.querySelector(".x-where").hidden = s.review;
    if (s.review) {
      const open = s.module.questions.filter((x) => !s.answers[x.id]).length;
      main.className = "x-main x-check";
      main.innerHTML = `<div class="x-col"><h2>Check your work</h2><p>${open ? `${open} ${open === 1 ? "question has" : "questions have"} no answer. There is no penalty for a guess.` : "Every question has an answer."}
        Tap a number to go back to it.</p>${map()}<p class="x-error" role="alert"></p></div>`;
    } else {
      const crossed = s.crossed[q.id] || [];
      const choice = q.type === "choice";
      main.className = `x-main ${split ? "x-split" : "x-one"}`;
      const text = q.stimulus ? `<section class="x-text" aria-label="${split ? "Text" : "Given information"}">${q.stimulus}</section>` : "";
      const body = choice
        ? `<fieldset class="x-options${s.crossing ? " crossing" : ""}"><legend class="sr-only">Options</legend>${q.options.map((o) => {
            const out = crossed.includes(o.key);
            return `<div class="x-option${out ? " out" : ""}"><label><input type="radio" name="a" value="${o.key}" ${s.answers[q.id] === o.key ? "checked" : ""}>
              <b>${o.key}</b><span>${o.html}</span></label><button class="x-out" data-out="${o.key}" aria-pressed="${out}" aria-label="${out ? "Bring back" : "Cross out"} option ${o.key}">${out ? "Undo" : "✕"}</button></div>`;
          }).join("")}</fieldset>`
        : `<div class="x-typed"><label for="typed">Your answer</label><input id="typed" inputmode="text" autocomplete="off" autocapitalize="off" spellcheck="false" value="${esc(s.answers[q.id] || "")}">
            <p class="x-shown" aria-live="polite"></p><p class="x-help">Type a whole number, a decimal such as 2.5, or a fraction such as 5/2. For 2½ type 2.5 or 5/2.</p></div>`;
      main.innerHTML = `${text}<section class="x-q" aria-label="Question"><div class="x-bar"><strong>${s.at + 1}</strong>
          <button class="x-tool" data-x="mark" aria-pressed="${Boolean(s.marked[q.id])}">${s.marked[q.id] ? "Marked for review" : "Mark for review"}</button>
          ${choice ? `<button class="x-tool" data-x="cross" aria-pressed="${s.crossing}">Cross out options</button>` : ""}</div>
        <div class="x-stem">${q.stem}</div>${body}</section>`;
      if (!choice) shown();
    }
    main.scrollTop = 0;
    main.querySelectorAll(".x-text, .x-q").forEach((el) => { el.scrollTop = 0; });
  }

  function map() {
    return `<ol class="x-map">${s.module.questions.map((q, i) => {
      const done = Boolean(s.answers[q.id]), flag = Boolean(s.marked[q.id]);
      const name = `Question ${i + 1}, ${done ? "answered" : "not answered"}${flag ? ", marked for review" : ""}`;
      return `<li><button data-go="${i}" class="${done ? "done" : ""}${flag ? " flag" : ""}" ${!s.review && i === s.at ? 'aria-current="true"' : ""} aria-label="${name}">${i + 1}</button></li>`;
    }).join("")}</ol><p class="x-key"><i class="done"></i> Answered <i></i> Not answered <i class="flag"></i> Marked</p>`;
  }

  function dialog(title, html) {
    const box = app.querySelector(".x-dialog");
    box.setAttribute("aria-label", title);
    box.innerHTML = `<div class="x-dialog-in"><div class="x-dialog-top"><h2>${title}</h2><button class="x-tool" data-x="close">Close</button></div>${html}</div>`;
    if (!box.open) box.showModal();
  }

  /** A typed answer, shown back the way it will be read. */
  function shown() {
    const v = s.answers[s.module.questions[s.at].id] || "", f = /^(-?)(\d+)\/(\d+)$/.exec(v);
    app.querySelector(".x-shown").innerHTML = !v ? "" : `Read as: ${f
      ? `<math><mrow>${f[1] ? "<mo>−</mo>" : ""}<mfrac><mn>${f[2]}</mn><mn>${f[3]}</mn></mfrac></mrow></math>`
      : `<b>${esc(v.replace("-", "−"))}</b>`}`;
  }
  function clean(text) {
    let v = text.replace(/,/g, ".").replace(/−/g, "-").replace(/[^\d./-]/g, "");
    v = (v.startsWith("-") ? "-" : "") + v.replace(/-/g, "");
    return v.slice(0, v.startsWith("-") ? 6 : 5);
  }

  function onTick() {
    if (!s || s.sending) return;
    const sec = left(), el = app.querySelector(".x-time");
    if (!el) return;
    const last = sec <= 60;
    el.textContent = s.hidden && !last ? "Clock hidden" : clock(sec);
    el.classList.toggle("last", last);
    app.querySelector('[data-x="hide"]').hidden = last;
    if (sec === 0) hand();
  }

  /** Hands the section in. If the connection is gone, the answers stay here and the student can send them again. */
  async function hand() {
    if (s.sending) return;
    s.sending = true;
    const { id, module: m, answers } = s;
    app.querySelector(".x-dialog").close();
    app.querySelector(".x-main").innerHTML = '<div class="x-col"><h2>Saving your answers…</h2><p class="x-error" role="alert"></p></div>';
    app.querySelector(".x-foot").hidden = true;
    try {
      const next = await api.submit(id, m.index, answers);
      store.drop(saveKey(id, m.index));
      show(next);
    } catch (e) {
      clearInterval(tick);
      app.querySelector(".x-main").innerHTML = `<div class="x-col"><h2>Your answers are not sent yet</h2><p>${esc(e.message)} They are saved on this device. Check your connection, then send them again.</p><button class="btn" data-x="again">Send again</button></div>`;
    }
  }

  app.addEventListener("click", (e) => {
    if (!document.body.classList.contains("in-exam") || !s) return;
    const box = e.target.closest(".x-dialog");
    if (box && e.target === box) return box.close();
    const b = e.target.closest("button");
    if (!b) return;
    const q = s.module.questions[s.at], n = s.module.questions.length;
    if (b.dataset.go) {
      s.at = Number(b.dataset.go);
      s.review = false;
      app.querySelector(".x-dialog").close();
      save();
      question();
      return app.querySelector(".x-main").focus({ preventScroll: true });
    }
    if (b.dataset.out) {
      const list = s.crossed[q.id] || [], k = b.dataset.out, out = !list.includes(k);
      s.crossed[q.id] = out ? [...list, k] : list.filter((x) => x !== k);
      if (out && s.answers[q.id] === k) delete s.answers[q.id];
      save();
      question();
      return app.querySelector(`[data-out="${k}"]`).focus();
    }
    const keep = (name) => { question(); app.querySelector(`[data-x="${name}"]`)?.focus(); };
    switch (b.dataset.x) {
      case "next":
        if (s.review) return hand();
        if (s.at + 1 === n) s.review = true; else s.at += 1;
        save();
        question();
        return app.querySelector(".x-main").focus({ preventScroll: true });
      case "back":
        if (s.review) s.review = false; else if (s.at) s.at -= 1;
        save();
        question();
        return app.querySelector(".x-main").focus({ preventScroll: true });
      case "mark": s.marked[q.id] = !s.marked[q.id]; save(); return keep("mark");
      case "cross": s.crossing = !s.crossing; return keep("cross");
      case "hide": s.hidden = !s.hidden; b.textContent = s.hidden ? "Show" : "Hide"; return onTick();
      case "map": return dialog("Questions", map());
      case "formulas": return dialog("Formulas", `<dl class="x-formulas">${s.module.formulas.map((f) => `<div><dt>${esc(f.name)}</dt><dd>${f.html}</dd></div>`).join("")}</dl>`);
      case "close": return app.querySelector(".x-dialog").close();
      case "again": s.sending = false; return hand();
    }
  });
  app.addEventListener("change", (e) => {
    if (e.target.name !== "a" || !s) return;
    const id = s.module.questions[s.at].id, k = e.target.value;
    s.answers[id] = k;
    s.crossed[id] = (s.crossed[id] || []).filter((x) => x !== k); // choosing an option brings it back
    save();
    question();
    app.querySelector(`input[value="${k}"]`).focus();
  });
  app.addEventListener("input", (e) => {
    if (e.target.id !== "typed" || !s) return;
    const id = s.module.questions[s.at].id, v = clean(e.target.value);
    if (v !== e.target.value) e.target.value = v;
    if (v) s.answers[id] = v; else delete s.answers[id];
    save();
    shown();
  });

  /** Leaves the test, for example with the browser's Back button. Answers are saved here already; the clock keeps running. */
  function leave() {
    clearInterval(tick);
    s = null;
    document.body.classList.remove("in-exam");
  }

  window.examScreen = { show, leave, store, esc };
})();
