/** The owner's page: add a test from a JSON file, hide it, show it, keep a copy. The server checks who is asking and what is in the file. */
(function () {
  "use strict";
  const { esc } = window.examScreen;
  const names = (t) => t.sections.map((x) => `${x.questions} ${esc(x.name)}`).join(", ");
  const day = (text) => new Date(text).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });

  async function call(path, body) {
    let answer;
    try {
      answer = await fetch("/api/admin/" + path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body });
    } catch (e) {
      throw new Error("There is no connection.");
    }
    const data = await answer.json().catch(() => ({}));
    if (!answer.ok) throw Object.assign(new Error(data.error || "Something went wrong."), { status: answer.status });
    return data;
  }

  window.siteAdmin = async function (main, { refresh }) {
    let file = null, skills = [];
    try {
      const all = await call("tests");
      skills = all.skills;
      frame();
      list(all.tests);
    } catch (e) {
      main.innerHTML = `<p>${esc(e.message)}</p><p class="act">${e.status === 401 ? '<button class="btn" data-a="signin">Sign in</button>' : '<a class="btn" href="#/">Go to the home page</a>'}</p>`;
      return;
    }

    function frame() {
      main.innerHTML = `<section class="add"><h2>Add a test</h2>
          <p>Choose a JSON file. It is checked first, and nothing changes on the site until you publish it.</p>
          <p class="act"><label class="btn pick">Choose a file<input type="file" accept=".json,application/json"></label><a href="/api/admin/example" download>Download an example</a></p>
          <div class="outcome" role="status"></div></section>
        <h2>Tests</h2><p class="x-error" role="alert"></p><ul class="list shelf"></ul>
        <details class="skills"><summary>Skill names for the file</summary><table><thead><tr><th scope="col">In the file</th><th scope="col">On the results page</th></tr></thead>
          <tbody>${skills.map((s) => `<tr><td><code>${esc(s.key)}</code></td><td>${esc(s.name)} (${s.section === "Math" ? "math" : "rw"})</td></tr>`).join("")}</tbody></table></details>`;
      const input = main.querySelector("input[type=file]");
      input.onchange = () => { file = input.files[0]; input.value = ""; if (file) send(""); }; // emptied, so that the same file can be chosen again after a correction
    }

    function list(tests) {
      main.querySelector(".shelf").innerHTML = tests.map((t) => `<li><div><h2>${esc(t.test ? t.test.title : t.id)}</h2>
          <p>${t.test ? `${names(t.test)}. ${t.test.minutes} minutes.` : `Not shown, there is a mistake in it: ${esc(t.problems[0])}`}</p>
          <p class="meta"><b class="${t.published ? "on" : ""}">${t.published ? "On the site" : "Hidden"}</b> <code>${esc(t.id)}</code> Saved on ${day(t.updated)}</p></div>
          ${t.test ? `<div class="does">${t.published ? "" : `<button class="btn line" data-a="start" data-test="${esc(t.id)}">Try</button>`}
            <a class="btn line" href="/api/admin/tests/${esc(t.id)}" download>Download</a>
            <button class="btn line" data-show="${esc(t.id)}" data-on="${t.published ? "" : "1"}">${t.published ? "Hide" : "Publish"}</button></div>` : ""}</li>`).join("") || "<li><p>There are no tests yet.</p></li>";
    }

    /** Sends the file to be checked, or, with `save`, to be kept. The server checks it again before it keeps it. */
    async function send(save) {
      const box = main.querySelector(".outcome"), buttons = main.querySelectorAll(".add .btn");
      buttons.forEach((b) => { b.disabled = true; });
      if (!save) box.innerHTML = "<p>Checking the file…</p>";
      try {
        if (file.size > 3 * 1024 * 1024) throw new Error("The file is larger than 3 MB.");
        const r = await call(`file${save ? `?save=${save}` : ""}`, await file.arrayBuffer());
        if (r.problems.length) {
          box.innerHTML = `<h3>${esc(file.name)}: ${r.problems.length + r.more} ${r.problems.length + r.more === 1 ? "thing" : "things"} to correct</h3>
            <ul class="problems">${r.problems.map((p) => `<li>${esc(p)}</li>`).join("")}</ul>${r.more ? `<p>And ${r.more} more.</p>` : ""}`;
        } else if (r.saved) {
          box.innerHTML = `<h3>${esc(r.test.title)} is ${save === "publish" ? "on the site" : "saved and hidden"}.</h3>`;
          list((await call("tests")).tests);
          await refresh();
        } else {
          box.innerHTML = `<h3>${esc(r.test.title)}</h3><p>${names(r.test)}. ${r.test.questions} questions, ${r.test.minutes} minutes. The file is in order.</p>
            ${r.replaces ? `<p><b>It replaces “${esc(r.replaces)}”</b>, which has the same id.</p>` : ""}
            <p class="act"><button class="btn" data-save="publish">Publish</button><button class="btn line" data-save="hide">Save hidden</button></p>`;
        }
      } catch (e) {
        box.innerHTML = `<p class="x-error">${esc(e.message)}</p>`;
      }
      buttons.forEach((b) => { b.disabled = false; });
    }

    main.onclick = async (e) => {
      const b = e.target.closest("button");
      if (!b) return;
      if (b.dataset.save) return send(b.dataset.save);
      if (!b.dataset.show) return;
      const error = main.querySelector(".x-error");
      error.textContent = "";
      b.disabled = true;
      try {
        list((await call(`tests/${b.dataset.show}`, JSON.stringify({ published: Boolean(b.dataset.on) }))).tests);
        await refresh();
      } catch (err) {
        error.textContent = err.message;
        b.disabled = false;
      }
    };
  };
})();
