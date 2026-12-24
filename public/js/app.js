/** The pages around the test: home and results. */
(function () {
  "use strict";
  const api = window.examApi, { store, esc, show } = window.examScreen;
  const app = document.getElementById("app");
  const CURRENT = "exam:current";
  let config = { name: "", tests: [] };

  const top = () => { if (window.siteScroll) window.siteScroll.scrollTo(0, { immediate: true, force: true }); window.scrollTo(0, 0); };
  const head = () => `<header class="top"><button class="brand" data-a="home">${esc(config.name)}</button></header>`;
  const foot = () => `<footer class="foot"><p>SAT® is a trademark registered by the College Board, which is not affiliated with, and does not endorse, this site.</p>
    <p>All questions here are our own. None of them comes from an official test.</p><p class="word" aria-hidden="true">${esc(config.name)}</p></footer>`;

  /** The page's one picture: the score scale, its colour filling up to 1200. */
  function scale() {
    let bars = "";
    for (let v = 400; v <= 1600; v += 50) {
      const p = (v - 400) / 800;
      bars += `<i class="${v > 1200 ? "past" : ""}${v === 1200 ? " goal" : ""}" style="--p:${Math.min(100, Math.round(p * 100))}%;--h:${Math.round(22 + 78 * ((v - 400) / 1200))}%;--d:${Math.round(p * 700)}ms"></i>`;
    }
    return `<div class="scale" role="img" aria-label="The score scale from 400 to 1600, filled up to 1200"><div class="bars">${bars}</div>
      <div class="marks" aria-hidden="true"><span>400</span><b>1200</b><span>1600</span></div></div>`;
  }

  /** One main button for the longest test; the others are quiet links below it. */
  function offer(tests, open) {
    if (open) return '<p class="act"><button class="btn big" data-a="resume">Continue your test</button></p>';
    const about = (t) => `${t.questions} questions, ${t.minutes} minutes`;
    return `<p class="act"><button class="btn big" data-a="start" data-test="${esc(tests[0].id)}">Start the test</button><span>${about(tests[0])}. No sign-up.</span></p>
      ${tests.slice(1).map((t) => `<p class="other"><button data-a="start" data-test="${esc(t.id)}">Or a short one: ${about(t)}</button></p>`).join("")}`;
  }

  async function home() {
    document.body.classList.remove("in-exam");
    const tests = [...config.tests].sort((a, b) => b.questions - a.questions), test = tests[0], open = store.get(CURRENT);
    app.innerHTML = `<div class="page">${head()}<main>
      <section class="panel hero"><div class="hero-in"><div><h1>Reach 1200.</h1>
        <p class="lead">Practice for the digital SAT® exam. Every answer is explained.</p>
        ${test ? offer(tests, open) : "<p>The first test is on its way.</p>"}
        <p class="x-error" role="alert"></p></div>${scale()}</div></section>
      <section class="panel"><div class="wrap two"><h2>What the real exam asks of you</h2><dl class="rows">
        <div><dt>Reading and Writing</dt><dd>54 questions<br>64 minutes</dd></div><div><dt>Math</dt><dd>44 questions<br>70 minutes</dd></div>
        <div><dt>Two modules in each section</dt><dd>The first one decides how hard the second will be</dd></div><div><dt>Score</dt><dd>400 to 1600</dd></div></dl></div></section>
      <section class="panel"><div class="wrap two"><h2>Learn from every answer</h2><div class="demo"><p class="q">If 3<em>x</em> + 6 = 21, what is the value of <em>x</em> + 2?</p>
        <p><b>7</b> is correct. Divide both sides by 3 and you have it: <em>x</em> + 2 = 7.</p>
        <p><b>5</b> is the value of <em>x</em>. The question asks for <em>x</em> + 2, so read the last line twice.</p></div></div></section>
      </main>${foot()}</div>`;
    top();
  }

  async function results(id) {
    document.body.classList.remove("in-exam");
    store.drop(CURRENT);
    app.innerHTML = `<div class="page">${head()}<main class="wrap results"><p>Loading your results…</p></main></div>`;
    top();
    let r;
    try {
      r = await api.results(id);
    } catch (e) {
      app.querySelector("main").innerHTML = `<h1>Your answers are saved</h1><p>${esc(e.message)}</p><button class="btn" data-a="reload">Show results</button>`;
      app.querySelector('[data-a="reload"]').onclick = () => results(id);
      return;
    }
    const areas = new Map();
    r.items.forEach((q) => { const a = areas.get(q.area) || { section: q.section, right: 0, of: 0 }; a.of += 1; a.right += q.correct ? 1 : 0; areas.set(q.area, a); });
    app.querySelector("main").innerHTML = `<h1><span class="big-n">${r.right}</span> of ${r.total} correct</h1>
      <p class="lead">This is not a full test, so there is no score estimate. Use it to see which areas need work.</p>
      <h2>By area</h2><ul class="areas">${[...areas].map(([name, a]) => `<li><span>${esc(name)}</span><span class="dots" aria-hidden="true">${"<i class=on></i>".repeat(a.right)}${"<i></i>".repeat(a.of - a.right)}</span><b>${a.right} of ${a.of}</b></li>`).join("")}</ul>
      <h2>Your answers</h2><div class="answers">${r.items.map(item).join("")}</div>
      <p><button class="btn" data-a="home">Back to the start</button></p>`;
    app.querySelector(".page").insertAdjacentHTML("beforeend", foot());
  }

  function item(q) {
    const state = q.correct ? "right" : q.given ? "wrong" : "none";
    const word = { right: "Correct", wrong: "Wrong", none: "No answer" }[state];
    const why = new Map(q.why_wrong.map((w) => [w.key, w.html]));
    const options = q.options.length
      ? `<ul class="r-options">${q.options.map((o) => `<li class="${o.key === q.answer ? "key" : o.key === q.given ? "mine" : ""}"><b>${o.key}</b><div><p>${o.html}</p>
          ${o.key === q.answer ? "<p class=tag>Correct answer</p>" : `${o.key === q.given ? "<p class=tag>Your answer</p>" : ""}<p class="why">${why.get(o.key) || ""}</p>`}</div></li>`).join("")}</ul>`
      : `<p class="r-typed">Correct answer: <b>${esc(q.answer)}</b>. ${q.given ? `You typed: <b>${esc(q.given)}</b>.` : "You typed nothing."}</p>`;
    return `<details class="r ${state}"><summary><span class="n">${q.section === "Math" ? "Math" : "Reading"} ${q.number}</span><span class="s">${esc(q.skill)}</span><span class="v">${word}</span></summary>
      <div class="r-in">${q.stimulus ? `<div class="r-text">${q.stimulus}</div>` : ""}<div class="r-stem">${q.stem}</div>
      <div class="r-why"><h3>Why</h3>${q.explanation.map((p) => `<p>${p}</p>`).join("")}</div>${options}<p class="level">${esc(q.area)}, ${q.level}</p></div></details>`;
  }

  app.addEventListener("click", async (e) => {
    const b = e.target.closest("[data-a]");
    if (!b) return;
    const error = app.querySelector(".x-error");
    try {
      if (b.dataset.a === "home") return home();
      if (b.dataset.a === "start") {
        b.disabled = true;
        const state = await api.start(b.dataset.test);
        store.set(CURRENT, state.id);
        show(state);
      }
      if (b.dataset.a === "resume") {
        b.disabled = true;
        show(await api.state(store.get(CURRENT)));
      }
    } catch (err) {
      if (err.status === 404) { store.drop(CURRENT); await home(); return; }
      b.disabled = false;
      if (error) error.textContent = err.message;
    }
  });

  window.siteApp = { results, home };
  (async function boot() {
    try {
      config = await api.config();
      document.title = config.name;
      const open = store.get(CURRENT);
      if (open) {
        const state = await api.state(open).catch((e) => { if (e.status === 404) store.drop(CURRENT); return null; });
        if (state && (state.started || state.finished)) return show(state); // a refresh in the middle of a section goes straight back
      }
    } catch (e) {
      app.innerHTML = `<main class="wrap plain"><h1>The site did not load</h1><p>${esc(e.message)}</p><button class="btn">Try again</button></main>`;
      app.querySelector("button").onclick = () => location.reload();
      return;
    }
    home();
  })();
})();
