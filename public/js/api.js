/** Talks to the server. The review page (scripts/build_preview.py) replaces this file with one that needs no server. */
(function () {
  "use strict";
  async function call(path, data) {
    const options = data === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) };
    let answer;
    try {
      answer = await fetch("/api" + path, options);
    } catch (e) {
      throw Object.assign(new Error("There is no connection."), { offline: true });
    }
    const body = await answer.json().catch(() => ({}));
    if (!answer.ok) throw Object.assign(new Error(body.error || "Something went wrong."), { status: answer.status });
    return body;
  }
  window.examApi = {
    config: () => call("/config"),
    signIn: (credential) => call("/signin", { credential }),
    signOut: () => call("/signout", {}),
    history: () => call("/attempts"),
    start: (test) => call("/attempts", { test }),
    state: (id) => call(`/attempts/${id}`),
    begin: (id, n) => call(`/attempts/${id}/modules/${n}/begin`, {}),
    submit: (id, n, answers) => call(`/attempts/${id}/modules/${n}`, { answers }),
    results: (id) => call(`/attempts/${id}/results`),
  };
})();
