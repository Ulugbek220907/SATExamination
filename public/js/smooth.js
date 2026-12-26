/**
 * Scrolling, taken from the owner's two sites. Lenis gives the eased glide of testday.uz on every page; on the home page
 * one turn of the wheel, or one arrow or Page key, moves one panel, as on ulugbekisoqov.uz.
 *
 * Touch screens keep their own scrolling. Off for people who ask for reduced motion, and never inside a test.
 */
(function () {
  "use strict";
  if (typeof Lenis === "undefined" || matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  const mouse = matchMedia("(hover: hover) and (pointer: fine), (min-width: 1024px) and (any-pointer: fine)");
  const QUIET = 220; // ms without wheel events that end a gesture (a trackpad keeps sending after a swipe)
  const SLACK = 40; // px: smaller differences are not worth a step
  const inExam = () => document.body.classList.contains("in-exam");
  const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
  let turning = false, timer = 0, wheelAt = 0, wheelSize = 0, used = false;

  const paging = () => mouse.matches && !inExam() && document.querySelector(".panel");

  /** Where a turn can stop: the top of each panel, steps inside a panel taller than the window, and the page's end. */
  function stops() {
    const vh = innerHeight, limit = lenis.limit, raw = [0]; // 0: the belt of stars above the first panel
    if (limit < vh * 1.2) return [0, limit]; // two screens: one turn down, one turn up, no small steps between
    document.querySelectorAll(".panel, .panel ~ .foot").forEach((p) => {
      const top = p.getBoundingClientRect().top + scrollY, extra = p.offsetHeight - vh;
      if (top > vh * 0.3) raw.push(top); // the first panel is seen from the top of the page, header and all
      if (extra > SLACK) for (let i = 1; i <= Math.ceil(extra / (vh * 0.85)); i++) raw.push(top + Math.min(i * vh * 0.85, extra));
    });
    raw.push(limit);
    return raw.map((y) => Math.max(0, Math.min(limit, Math.round(y)))).sort((a, b) => a - b)
      .filter((y, i, all) => y === limit || (limit - y > SLACK && (!i || y - all[i - 1] > SLACK)));
  }
  function glide(y, duration) {
    const done = () => { turning = false; clearTimeout(timer); };
    turning = true;
    clearTimeout(timer);
    timer = setTimeout(done, duration * 1000 + 200); // in case the glide is interrupted and never reports back
    lenis.scrollTo(y, { duration, easing: ease, onComplete: done });
  }
  function turn(dir) {
    const y = scrollY, near = Math.max(8, Math.min(innerHeight * 0.12, SLACK)), list = stops();
    const target = dir > 0 ? list.find((s) => s > y + near) ?? list[list.length - 1] : list.filter((s) => s < y - near).pop() ?? 0;
    if (Math.abs(target - y) < 1) return false;
    glide(target, 1.15);
    return true;
  }
  function onWheel(data) {
    const e = data.event;
    if (!e || e.type !== "wheel" || !paging() || e.ctrlKey || e.target.closest?.("textarea, select, .table-box")) return true;
    if (Math.abs(data.deltaX) > Math.abs(data.deltaY)) return true;
    e.preventDefault();
    const now = performance.now(), size = Math.abs(data.deltaY);
    if (!turning && (now - wheelAt > QUIET || size > wheelSize * 1.8 + 4)) used = false;
    wheelAt = now;
    wheelSize = size;
    if (!turning && !used && size >= 2 && turn(data.deltaY > 0 ? 1 : -1)) used = true;
    return false;
  }

  const lenis = new Lenis({ lerp: 0.1, autoRaf: true, smoothWheel: true, allowNestedScroll: true, prevent: inExam, virtualScroll: onWheel });
  window.siteScroll = lenis;

  document.addEventListener("keydown", (e) => {
    if (!paging() || e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey || e.target.closest?.("input, textarea, select")) return;
    if (e.key === " " && e.target.closest?.("button, a, summary")) return;
    const dir = { PageDown: 1, ArrowDown: 1, PageUp: -1, ArrowUp: -1, " ": e.shiftKey ? -1 : 1 }[e.key];
    if (!dir && e.key !== "Home" && e.key !== "End") return;
    e.preventDefault();
    if (turning) return;
    if (dir) turn(dir);
    else glide(e.key === "Home" ? 0 : lenis.limit, 1.6);
  });
})();
