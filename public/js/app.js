/** The pages around the test: home, tests and results, and signing in. The address after # says which one is open. */
(function () {
  "use strict";
  const api = window.examApi, { store, esc, show, leave } = window.examScreen;
  const app = document.getElementById("app");
  const CURRENT = "exam:current", CURRENT_TEST = "exam:test"; // the open attempt, and which test it is
  const PETALS = ["#c4272d", "#2b5ba3", "#7b1b2d", "#1f6d4e"];
  let config = { name: "", tests: [], google: null, user: null };
  let turn = 0; // the page being drawn; a slow answer for an earlier page is dropped

  const top = () => { if (window.siteScroll) window.siteScroll.scrollTo(0, { immediate: true, force: true }); window.scrollTo(0, 0); };
  const about = (t) => `${t.questions} questions, ${t.minutes} minutes`;
  const go = (hash) => { if (location.hash === hash) route(); else location.hash = hash; };

  /** An embroidered flower: a petal for each question (more than one if there are only a few), the right ones coloured. */
  function flower(right, of, colour = PETALS[0]) {
    const each = of < 5 ? Math.ceil(5 / of) : 1;
    right *= each;
    of *= each;
    const w = Math.min(17, 44 * Math.tan(Math.PI / of)), d = `M0-12C${w}-22 ${w}-38 0-47C${-w}-38 ${-w}-22 0-12Z`;
    let petals = "";
    for (let i = 0; i < of; i++) petals += `<path d="${d}" transform="rotate(${(360 / of) * i})" ${i < right ? `fill="${colour}"` : 'class="empty"'}/>`;
    return `<svg class="flower" viewBox="-50 -50 100 100" aria-hidden="true">${petals}<circle r="9" fill="#efb431"/><circle r="4" fill="${colour}"/></svg>`;
  }

  const LINKS = [["tests", "Tests"]];
  const BELT = '<div class="belt" aria-hidden="true"></div>';
  const head = (here) => `${BELT}<header class="top"><a class="brand" href="#/">${esc(config.name)}</a>
    <div class="top-in"><nav aria-label="Pages">${LINKS.map(([k, name]) => `<a href="#/${k}"${k === here ? ' aria-current="page"' : ""}>${name}</a>`).join("")}</nav>${account()}</div></header>`;
  /** The right end of the top line: who is signed in, or the way in. */
  const account = () => (config.user ? `<details class="me"><summary><span>${esc(config.user.name.split(" ")[0])}</span></summary><div><p><b>${esc(config.user.name)}</b><br>${esc(config.user.email)}</p>${config.user.admin ? '<a class="btn line" href="#/admin">Admin</a>' : ""}<button class="btn line" data-a="signout">Sign out</button></div></details>`
    : config.google ? '<button class="enter" data-a="signin">Sign in</button>' : "");
  /** The name stands on the horizon, and the caravan, a picture with its sky cut out, passes in front of it. */
  const foot = () => `<footer class="foot"><div class="vine" aria-hidden="true"></div><div class="foot-in"><nav aria-label="Pages, again">${LINKS.map(([k, name]) => `<a href="#/${k}">${name}</a>`).join("")}</nav>
      <p class="foot-note">SAT® is a trademark registered by the College Board, which is not affiliated with, and does not endorse, this site. © ${new Date().getFullYear()}</p></div>
      <div class="scene" aria-hidden="true"><p class="word">${esc(config.name)}</p><div class="caravan"></div></div></footer>`;

  function page(here, title, body) {
    document.body.classList.remove("in-exam");
    app.innerHTML = `<div class="page inner">${head(here)}<main><div class="title"><h1>${title}</h1><div class="moon" aria-hidden="true"></div></div><div class="band" aria-hidden="true"></div>
      <div class="wrap body">${body}</div></main>${foot()}</div>`;
    top();
    return app.querySelector(".body");
  }
  const retitle = (html) => { app.querySelector("h1").innerHTML = html; };
  const sorry = (main, e) => { retitle("This page did not load"); main.innerHTML = `<p>${esc(e.message)}</p><p><button class="btn" data-a="again">Try again</button></p>`; };

  // -- home ------------------------------------------------------------------------------------------------------------

  const sorted = () => [...config.tests].sort((a, b) => b.questions - a.questions);

  /** The branch in a light breeze: a film laid over the same picture. It comes after the page, and not to slow or data-saving connections. */
  function sway(box) {
    const net = navigator.connection || {};
    if (matchMedia("(prefers-reduced-motion: reduce)").matches || net.saveData || /2g|3g/.test(net.effectiveType || "")) return;
    const film = document.createElement("video");
    film.muted = film.loop = film.playsInline = true;
    film.src = "img/pomegranate.mp4";
    const watch = () => new IntersectionObserver((seen) => {
      if (!seen[seen.length - 1].isIntersecting) { film.pause(); return; }
      if (!film.isConnected) box.append(film);
      film.play().catch(() => { /* the picture stays */ });
    }, { threshold: .05 }).observe(box);
    if (document.readyState === "complete") watch(); else addEventListener("load", watch, { once: true });
  }

  /** Before signing in: what the site is, laid out as TestDay's first page, and one question to try at once. */
  function welcome() {
    document.body.classList.remove("in-exam");
    const tests = sorted(), count = tests.reduce((n, t) => n + t.questions, 0), per = new Map(), q = config.taste;
    tests.forEach((t) => t.sections.forEach((x) => per.set(x.name, (per.get(x.name) || 0) + x.questions)));
    const how = { "Reading and Writing": "A short text and one question about it", Math: "Graphs, formulas and typed answers" };
    app.innerHTML = `<div class="page home guest">${head("")}<main class="panel hero"><div class="lattice" aria-hidden="true"></div>
      <p class="lead">${tests.length ? `${tests.length} timed ${tests.length === 1 ? "test" : "tests"} for the digital SAT® exam, ${count} questions. Every answer is explained.` : "Practice for the digital SAT® exam. The first test is on its way."}</p>
      <div class="rows"><h1>Practice like it’s exam day</h1>
        <p class="act">${store.get(CURRENT) ? '<button class="btn big" data-a="resume">Continue your test</button>' : '<button class="btn big" data-a="signin">Sign in and start</button>'}${q ? '<button class="btn line big" data-a="try">Try one question</button>' : ""}</p>
        <ul>${[...per].map(([name, n]) => `<li><h2>${esc(name)}</h2><p><b>${n} questions</b><span>${how[name] || ""}</span></p></li>`).join("")}</ul></div>
      <div class="branch" aria-hidden="true"></div></main>
      ${q ? `<section class="panel try" aria-labelledby="try"><div class="try-in"><div class="try-say"><h2 id="try">Try one question</h2><p>You do not need an account for this one.</p></div>
        <div class="sheet"><div class="x-text">${q.stimulus}</div><div class="try-q"><p class="x-stem">${q.stem}</p>
          <div class="picks">${q.options.map((o) => `<button data-pick="${o.key}"><b>${o.key}</b><span>${o.html}</span></button>`).join("")}</div><div class="told" role="status"></div></div></div></div></section>` : ""}${foot()}</div>`;
    sway(app.querySelector(".branch"));
    top();
  }

  /** The visitor's answer: marked at once, with the reason, as on the results page. */
  function picked(key) {
    const q = config.taste, right = key === q.answer, mine = q.options.find((o) => o.key === key);
    app.querySelectorAll("[data-pick]").forEach((b) => {
      b.className = b.dataset.pick === q.answer ? "key" : b.dataset.pick === key ? "mine" : "";
      b.disabled = true;
    });
    app.querySelector(".told").innerHTML = `<p><strong>${right ? "Correct." : `The answer is ${q.answer}.`}</strong> ${right ? "" : mine.why}</p>${q.explanation.map((p) => `<p>${p}</p>`).join("")}
      <p class="act"><button class="btn" data-a="signin">Sign in for the full tests</button></p>`;
  }

  function home() {
    if (config.google && !config.user) return welcome();
    document.body.classList.remove("in-exam");
    const tests = sorted(), open = store.get(CURRENT), openTest = store.get(CURRENT_TEST), known = tests.some((t) => t.id === openTest);
    const count = tests.reduce((n, t) => n + t.questions, 0);
    const row = (t, i) => {
      const [name] = t.title.split(/[,:]/), here = open && t.id === openTest, main = open ? here : i === 0;
      return `<li><h2>${esc(name)}</h2><p>${t.sections.map((x) => `<b>${x.questions} ${esc(x.name)}</b>`).join(", ")}<span>${about(t)}</span>${last(t)}</p>
        <button class="btn${main ? "" : " line"}" data-a="${here ? "resume" : "start"}" data-test="${esc(t.id)}" aria-label="${here ? "Continue" : "Start"} ${esc(name)}">${here ? "Continue" : "Start"}</button></li>`;
    };
    app.innerHTML = `<div class="page home">${head("")}<main class="panel hero"><div class="lattice" aria-hidden="true"></div>
      <h1 class="lead">${tests.length ? `${tests.length} timed ${tests.length === 1 ? "test" : "tests"} for the digital SAT® exam, ${count} questions. Every answer is explained.` : "Practice for the digital SAT® exam. The first test is on its way."}</h1>
      <div class="rows"><p class="x-error" role="alert"></p><ul>
        ${open && !known ? '<li><h2>Your open test</h2><p>The clock is still running.</p><button class="btn" data-a="resume">Continue</button></li>' : ""}${tests.map(row).join("")}</ul>
        ${config.user ? "" : '<p class="note">Your results stay in this browser.</p>'}</div>
      <div class="branch" aria-hidden="true"></div></main>${foot()}</div>`;
    sway(app.querySelector(".branch"));
    top();
    lastResults();
  }

  // -- the last result of each test --------------------------------------------------------------------------------------

  const last = (t) => `<a class="last" data-last="${esc(t.id)}" hidden></a>`;

  /** They come after the page, because the database is far away. If they do not come, the page is complete without them. */
  async function lastResults() {
    const mine = turn;
    let items;
    try {
      items = (await api.history()).items; // newest first
    } catch (e) {
      return;
    }
    if (mine !== turn) return;
    app.querySelectorAll("[data-last]").forEach((a) => {
      const done = items.find((i) => i.finished && i.test === a.dataset.last);
      if (!done) return;
      a.href = `#/results/${done.id}`;
      a.textContent = `Last result: ${done.right} of ${done.total}`;
      a.hidden = false;
    });
  }

  // -- tests -----------------------------------------------------------------------------------------------------------

  function tests() {
    const list = sorted(), open = store.get(CURRENT);
    page("tests", "Tests", `${open ? '<p class="act"><button class="btn" data-a="resume">Continue your test</button><span>You have a test open.</span></p>' : ""}
      <p class="x-error" role="alert"></p>
      ${list.length ? `<ul class="list">${list.map((t, i) => `<li>${flower(12, 12, PETALS[i % PETALS.length])}<div><h2>${esc(t.title)}</h2><p>${about(t)}</p>${last(t)}</div>
        <button class="btn${open ? " line" : ""}" data-a="start" data-test="${esc(t.id)}" aria-label="Start ${esc(t.title)}">Start</button></li>`).join("")}</ul>` : "<p>The first test is on its way.</p>"}`);
    lastResults();
  }

  // -- results ---------------------------------------------------------------------------------------------------------

  async function results(id) {
    const mine = ++turn, main = page("tests", "Results", "<p>Loading your results…</p>");
    let r;
    try {
      r = await api.results(id);
    } catch (e) {
      if (mine !== turn) return;
      if (e.status === 403) { retitle("This test is not finished yet"); main.innerHTML = '<p class="act"><a class="btn" href="#/tests">Go to the tests</a></p>'; }
      else if (e.status === 404) { retitle("This result is not in your account"); main.innerHTML = '<p class="act"><a class="btn" href="#/tests">Go to the tests</a></p>'; }
      else if (e.status === 401) { retitle("Sign in to see this result"); main.innerHTML = '<p class="act"><button class="btn" data-a="signin">Sign in</button></p>'; }
      else sorry(main, e);
      return;
    }
    if (store.get(CURRENT) === id) { store.drop(CURRENT); store.drop(CURRENT_TEST); }
    if (mine !== turn) return;
    const areas = new Map();
    r.items.forEach((q) => { const a = areas.get(q.area) || { section: q.section, right: 0, of: 0 }; a.of += 1; a.right += q.correct ? 1 : 0; areas.set(q.area, a); });
    retitle(`${r.right} of ${r.total} correct`);
    main.innerHTML = `<div class="results">
      <p class="lead">This is not a full test, so there is no score estimate. Use it to see which areas need work.</p>
      <h2>By area</h2><p>The more you get right, the more petals have colour.</p>
      <ul class="garden areas">${[...areas].map(([name, a]) => `<li>${flower(a.right, a.of, a.section === "Math" ? PETALS[1] : PETALS[0])}<strong>${a.right} of ${a.of}</strong><span>${esc(name)}</span></li>`).join("")}</ul>
      <h2>Your answers</h2><div class="answers">${r.items.map(item).join("")}</div>
      <p class="act"><a class="btn" href="#/tests">Choose another test</a></p></div>`;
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

  // -- signing in --------------------------------------------------------------------------------------------------------

  /** Google's own script. It is asked for only when someone is about to sign in, so other visitors send Google nothing. */
  let gsi = null, onGoogle = null;
  function google() {
    gsi = gsi || new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = "https://accounts.google.com/gsi/client";
      script.onerror = reject;
      script.onload = () => {
        const id = window.google.accounts.id;
        id.initialize({ client_id: config.google, ux_mode: "popup", auto_select: false, callback: (answer) => { if (onGoogle) onGoogle(answer.credential); } });
        resolve(id);
      };
      document.head.append(script);
    });
    gsi.catch(() => { gsi = null; }); // a failed load can be tried again
    return gsi;
  }

  /** Google refuses to sign anyone in inside another app's built-in browser, and links here are often opened from Telegram or Instagram. */
  const insideAnApp = () => {
    const ua = navigator.userAgent;
    return Boolean(window.TelegramWebview || window.TelegramWebviewProxy) || /; wv\)|Telegram|Instagram|FBAN|FBAV/.test(ua) || (/iPhone|iPad|iPod/.test(ua) && !/Safari\//.test(ua));
  };

  /** Asks the student to sign in. Resolves true when they have, false when they close the window. */
  function signIn(why) {
    if (config.user) return Promise.resolve(true);
    app.querySelectorAll(".ask").forEach((x) => x.remove());
    app.insertAdjacentHTML("beforeend", `<dialog class="x-dialog ask narrow" aria-labelledby="ask"><div class="x-dialog-in">
      <div class="x-dialog-top"><h2 id="ask">${why || "Sign in"}</h2><button class="x-tool" data-a="close">Close</button></div>
      <p>${insideAnApp() ? `Google does not allow sign-in inside other apps. Open <b>${esc(location.host)}</b> in Chrome or Safari.` : "Use your Gmail account. If you are new here, this makes your account."}</p>
      <div class="google"></div><p class="x-error" role="alert"></p>
      <p class="keep">We keep your name, your email address and your test results.</p></div></dialog>`);
    const box = app.querySelector(".ask"), slot = box.querySelector(".google"), error = box.querySelector(".x-error");
    box.showModal();
    google().then((id) => id.renderButton(slot, { type: "standard", theme: "filled_blue", size: "large", shape: "pill", text: "continue_with", locale: "en", width: Math.min(400, slot.clientWidth) }))
      .catch(() => { error.textContent = "Google sign-in did not load. Check your connection and try again."; });
    return new Promise((resolve) => {
      onGoogle = async (credential) => {
        error.textContent = "";
        slot.classList.add("busy");
        try {
          config.user = (await api.signIn(credential)).user;
          app.querySelectorAll(".enter").forEach((x) => { x.outerHTML = account(); });
          box.close();
        } catch (e) {
          error.textContent = e.message;
        }
        slot.classList.remove("busy");
      };
      box.addEventListener("close", () => { onGoogle = null; box.remove(); resolve(Boolean(config.user)); }, { once: true });
    });
  }

  /** Does something that needs an account, and asks for one first if it has to. False: the student closed the window. */
  async function signedIn(job, why) {
    if (config.google && !config.user && !(await signIn(why))) return false;
    try {
      await job();
    } catch (e) {
      if (e.status !== 401 || !config.google) throw e;
      config.user = null; // signed out in another tab
      if (!(await signIn(why))) return false;
      await job();
    }
    return true;
  }

  /** The owner's page, in a file of its own that students never load. */
  async function admin(part, id) {
    const mine = turn, main = page("", part === "edit" ? "Edit a test" : "Admin", "<p>Loading…</p>");
    if (part === "edit") app.querySelector(".page").classList.add("editing");
    const need = (src) => new Promise((resolve, reject) => {
      if (document.querySelector(`script[src="${src}"]`)) return resolve();
      const script = document.createElement("script");
      script.src = src;
      script.onload = resolve;
      script.onerror = () => { script.remove(); reject(new Error("There is no connection.")); };
      return document.head.append(script);
    });
    try {
      await need("js/admin.js");
      if (part === "edit") await need("js/editor.js");
    } catch (e) {
      return sorry(main, e);
    }
    if (mine !== turn) return undefined;
    const tools = { refresh: async () => { config = await api.config(); }, retitle };
    return part === "edit" ? window.siteEditor(main, id, tools) : window.siteAdmin(main, tools);
  }

  // -- moving about ----------------------------------------------------------------------------------------------------

  /** Puts a test on the screen and in the address, so that a refresh comes back to it and Back leaves it. */
  function open(state, test) {
    store.set(CURRENT, state.id);
    if (test) store.set(CURRENT_TEST, test);
    if (location.hash !== "#/test") history.pushState(null, "", "#/test");
    show(state);
  }

  async function resume() {
    const id = store.get(CURRENT);
    if (!id) return go("#/");
    try {
      open(await api.state(id));
    } catch (e) {
      if (e.status !== 404) throw e;
      store.drop(CURRENT);
      store.drop(CURRENT_TEST);
      go("#/");
    }
  }

  /** Only one test is open at a time, so one that has begun is not left behind without asking. True: the student has to choose. */
  async function stopForOpen(test) {
    const id = store.get(CURRENT);
    if (!id) return false;
    let state;
    try {
      state = await api.state(id);
    } catch (e) {
      if (e.status !== 404) throw e;
      return false;
    }
    if (state.finished || (!state.started && !state.module.index)) return false; // over, or not begun: nothing to lose
    const name = (key) => { const t = config.tests.find((x) => x.id === key); return t && esc(t.title.split(/[,:]/)[0]); };
    const old = name(store.get(CURRENT_TEST)) || "your test", next = name(test) || "this test", again = old === next;
    app.querySelectorAll(".ask").forEach((x) => x.remove());
    app.insertAdjacentHTML("beforeend", `<dialog class="x-dialog ask" aria-labelledby="ask"><div class="x-dialog-in">
      <div class="x-dialog-top"><h2 id="ask">You have a test open</h2><button class="x-tool" data-a="close">Close</button></div>
      <p>${again ? `If you start ${next} again, you cannot go back to the one you began.` : `If you start ${next} now, you cannot go back to ${old}.`}</p>
      <p class="act"><button class="btn" data-a="resume">Continue ${old}</button><button class="btn line" data-a="start-new" data-test="${esc(test)}">Start ${next}${again ? " again" : ""}</button></p></div></dialog>`);
    app.querySelector(".ask").showModal();
    return true;
  }

  function route() {
    const [, name, id, more] = location.hash.split("/");
    if (name === "test") return signedIn(resume, "Sign in to continue").then((ok) => { if (!ok) go("#/"); }).catch((e) => sorry(page("", "", ""), e));
    leave();
    turn += 1;
    if (name === "tests") return tests();
    if (name === "admin") return admin(id, more);
    if (name === "results" && id) return results(id);
    return home();
  }

  app.addEventListener("click", async (e) => {
    const pick = e.target.closest("[data-pick]");
    if (pick) return picked(pick.dataset.pick);
    const b = e.target.closest("[data-a]");
    if (!b) return;
    if (b.dataset.a === "try") {
      const y = app.querySelector(".try").getBoundingClientRect().top + window.scrollY;
      if (window.siteScroll) window.siteScroll.scrollTo(y); else window.scrollTo(0, y);
      app.querySelector("[data-pick]").focus({ preventScroll: true });
      return;
    }
    if (b.dataset.a === "again") return route();
    const ask = b.closest(".ask");
    if (ask) ask.close();
    if (b.dataset.a === "close") return;
    const error = app.querySelector(".x-error");
    b.disabled = true;
    try {
      const what = b.dataset.a, test = b.dataset.test, start = async () => open(await api.start(test), test);
      if (what === "start") await signedIn(async () => { if (!(await stopForOpen(test))) await start(); }, "Sign in to start");
      if (what === "start-new") await signedIn(start, "Sign in to start");
      if (what === "resume") await signedIn(resume, "Sign in to continue");
      if (what === "signin" && (await signIn())) route();
      if (what === "signout") { await api.signOut(); config.user = null; config = await api.config(); route(); }
      b.disabled = false; // still on the page if the question above was asked
    } catch (err) {
      b.disabled = false;
      if (error) error.textContent = err.message;
    }
  });
  document.addEventListener("click", (e) => app.querySelectorAll(".me[open]").forEach((m) => { if (!m.contains(e.target)) m.open = false; }));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") app.querySelectorAll(".me[open]").forEach((m) => { m.open = false; m.firstElementChild.focus(); }); });
  window.addEventListener("hashchange", route);
  window.addEventListener("popstate", () => { if (location.hash === "#/test" && !document.body.classList.contains("in-exam")) route(); });

  window.siteApp = { results: (id) => { history.replaceState(null, "", `#/results/${id}`); route(); } };
  (async function boot() {
    try {
      config = await api.config();
      document.title = config.name;
    } catch (e) {
      app.innerHTML = `<main class="wrap plain"><h1>The site did not load</h1><p>${esc(e.message)}</p><button class="btn">Try again</button></main>`;
      app.querySelector("button").onclick = () => location.reload();
      return;
    }
    route();
  })();
})();
