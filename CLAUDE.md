# SAT practice site: read this first

A practice site for the digital SAT for students in Uzbekistan, by the owner of TestDay (www.testday.uz, IELTS
practice). It has a working name; the owner bought saturation.uz on 1 Jan 2027 and connects it later. The plan, with the current step, is in [docs/PLAN.md](docs/PLAN.md) (in
Uzbek, for the owner). Keep both files up to date: a new chat knows only what is written here.

Written on 24 Dec 2026 in the TestDay chat, updated on 1 Jan 2027. The exam's skills, shares and
our question plan are in [docs/SPEC.md](docs/SPEC.md).

## Where things are
| What | Where |
|---|---|
| Sign-in with Google: checking the token; accounts are in `users`, results belong to the account | `exam/signin.py`, `exam/store.py` |
| Server and API; a module's questions leave it only after Begin, answers only after the last module | `server.py` |
| Test files: format, checks, what the browser may see | `exam/content.py` |
| Admin page (`#/admin`): the owner uploads a test as a JSON file; it is checked and kept in Supabase; hide, try, download | `public/js/admin.js`, `/api/admin/` in `server.py`, `exam/example.json` |
| Marking of typed answers by value | `exam/marking.py` |
| Question markup: `$...$` maths to MathML, `[[...]]` underlined, `\$` a dollar sign; no library to download | `exam/markup.py` |
| Figures are code, never image files (the owner's wish, 1 Jan 2027: it saves storage): graphs by formula, scatterplots, bar and line graphs, shapes, or any SVG code, cleaned. `STARTERS` has an example of each | `exam/figures.py`, `exam/formula.py` |
| Writing a test on the site (`#/admin/edit/<id>`): form, live preview, drafts; the guide to the file format for the owner or an AI | `public/js/editor.js`, `exam/guide.md` |
| The question a visitor may try without an account (ours, in git on purpose) | `exam/taste.json` |
| Attempts: Supabase when `SUPABASE_URL` and `SUPABASE_SECRET_KEY` are set (tests come from there too), SQLite otherwise | `exam/store.py`, `supabase/schema.sql` |
| One SQL file with the tables and all tests, for the owner to paste into Supabase; a rehearsal on a real local Postgres | `scripts/make_setup_sql.py`, `scripts/rehearse_supabase.sh` |
| Ornament (suzani, medallion, bands), drawn by code | `scripts/make_ornaments.py`, `public/img/` |
| Exam screen; home, tests, results and the sign-in window (`#/...` addresses); scrolling | `public/js/exam.js`, `app.js`, `smooth.js` |
| All tests; content check; one-file page for the owner to try | `scripts/test_app.py`, `validate_content.py`, `build_preview.py` |

Run: `pip install -r requirements.txt`, `python server.py` (port 8080), `python scripts/test_app.py`.

Trial hosting: `render.yaml` (Render, free plan), `NOINDEX=1` keeps it out of search. The service was `reach1200`; the owner asked for the
project's name, so it is `saturation` from 26 Dec 2026, at https://saturation-no2e.onrender.com, with the owner's Supabase behind it
(set up and checked on 26 Dec 2026). The owner deletes the old service.
The new version, with sign-in on, has been live since 1 Jan 2027. To connect the domain: Render, Settings, Custom Domains (free plan is fine, 2 per workspace);
DNS `www` CNAME to saturation-no2e.onrender.com and the root ALIAS, or A 216.24.57.1, with no AAAA; then add `https://saturation.uz` and
`https://www.saturation.uz` to the Google client's JavaScript origins. The name holds "SAT", so the trademark question below is settled before launch.
The service sleeps after 15 idle minutes. Without Supabase it then forgets all attempts, and tests are Secret Files (`CONTENT_DIR=/etc/secrets`).

The owner's new Supabase project is in another Google account, so the Supabase tools here do not see it. They show only "CIFS": never touch
that one. The owner runs the SQL file and types the keys into Render.

Sign-in is with Google only, at the owner's wish (30 Dec 2026). `GOOGLE_CLIENT_ID` in Render switches it on, and then every test needs an account;
the `users` table must be in Supabase first (`supabase/schema.sql`). Without the variable there is no sign-in, and a random number in an HttpOnly
cookie (`visitor`) ties a browser to its attempts; the first sign-in moves those to the account. The signed cookie's key comes from
`SUPABASE_SECRET_KEY`, so changing that key signs everyone out. Admins are the Google addresses in
`ADMIN_EMAILS` (Render), so the admin page needs `GOOGLE_CLIENT_ID` too. A test that students have taken can be corrected, but its question ids may not
change (the editor then offers a copy). A draft may be unfinished: it is kept in `tests` with `published` false, and never replaces a test that is on the site or was taken. The page checks a file's shape, not whether its answers are right or whose questions they are: the content rules below still hold. Still to do before launch: Privacy and Terms pages, and deleting an account on request.

**The questions are not in git** (`content/*.json` is ignored, and a test checks it). The 10 samples are in the owner's
private artifact "SATuration": the JSON block with the id `data` has the questions, keys and explanations. Move them to
the new Supabase project when it exists. Test 1 (`test-1.json`, the first module of each section, 49 questions) is kept the same way in
the private artifact "SATuration Test 1"; the second modules are not written yet. Test 2 (`test-2.json`, 49 new questions, the
first module of each section) was given to the owner as a file on 1 Jan 2027, to upload on the admin page; "Download" there gives it back.

## Decided by the owner on 24 Dec 2026
- Working name **SATuration**, set in one place, `SITE_NAME`. The final name and domain are settled before launch, with the
  trademark rule below in view.
- Everything on the site is in English, explanations too. Nothing extra on the pages.
- Design close to TestDay's, own name. On 26 Dec 2026 the owner asked for national patterns, richer than TestDay's: lapis, suzani cloth, madder
  red, headings in El Messiri. Drawn by our own code, never copied from the pictures the owner sends. The exam screen has none.
- The blue is one light lapis, `--lapis` (#2c68c8), at the owner's wish (28 Dec 2026, "make all of it lighter"); text on it is white or cloth.
- The About and Progress pages were removed (30 Dec 2026). A test's last result stands beside it on the home and Tests pages. `suzani.svg` is not
  used by any page now.
- The footer on every page: the big name on the horizon and the owner's caravan picture (made with Google Flow, sky cut out,
  `public/img/caravan*.webp`) passing in front of it. The owner did not want the other generated pictures. TestDay's bands (stars, vine,
  arches) are used on all pages at the owner's wish.
- Two first pages (1 Jan 2027). Signed in: the test rows, as the owner's screenshot shows. Not signed in: `welcome()` in `app.js`, laid out as TestDay's public
  page: a headline, one main button, the two sections, then one question to try, on lapis that runs into the footer.
- The home page follows TestDay's layout (a quiet third on the left, test rows on the right), one screen and the footer. The
  owner had the plate, the exam facts, the large suzani and the meander taken off it. The owner also
  rejected a drawn flower with the score in it (26 Dec 2026) and made the pomegranate branch on the left in Google Flow (`public/img/pomegranate.webp`, white cut out); it
  grows from behind the footer's edge. The owner removed the flower logo beside the name (the name alone is the mark) and the headline ("Reach 1200, petal by petal"): the test names are the large type.
  One turn of the wheel goes to the footer and one goes back, with no small stops between. The owner's film of it in a light breeze (`pomegranate.mp4`: forward, then back, so it loops) plays over the
  picture; slow connections, data saving and reduced motion keep the picture. Scrolling as on the owner's `ulugbekisoqov` (one panel per turn, home page) and
  TestDay (Lenis glide, everywhere outside the exam).
- Claude merges its own PRs here once tests and CI pass.
- The owner opens a new Supabase project for all data and makes the repository private later.

## Two projects, kept apart
- This chat works on SAT only. TestDay has its own chat, repository (`Ulugbek220907/MockExamination`), Render
  services, database and scheduled tasks. Read its code to reuse it; never change, deploy or post anything there
  from here.
- To read TestDay's code, clone that repository with read access (it is public, checked on 24 Dec 2026). Start with its `README.md`, `DESIGN.md`,
  `PRODUCT.md`, `DEPLOY.md` and `docs/SECURITY.md`.
- The SAT site gets its own hosting, database, keys and admin token. Never reuse TestDay's.

## Working with the owner
- Reply in Uzbek, Latin script, short and plain. The owner writes Uzbek, sometimes English.
- Explain choices simply, give one recommendation, and do the work instead of listing options.
- Never ask for a key or password in chat, and never print, log or commit one. The owner enters them on the hosting
  service or in the Claude environment's network secrets.
- Nothing goes public (posts, videos, messages to students) before the owner has seen it and said yes.
- Paid services: say the price first and wait for a yes.
- Work on a branch, run all tests, open a PR, and merge it once tests and CI pass.
- Say what was checked and what was not. If something failed, say so.

## The exam (check against College Board before building)
| | Reading and Writing | Math |
|---|---|---|
| Questions | 54 (2 modules of 27) | 44 (2 modules of 22) |
| Time | 64 min (32 + 32) | 70 min (35 + 35) |
| Unscored questions | 2 per module | 2 per module |
| Answers | 4 options, one question per short text | about 75% 4 options, the rest typed in |

- Adaptive by module: module 1 has mixed difficulty, and the result decides whether module 2 is the easier or the
  harder one. Inside a module the student can move freely and change answers; a finished module cannot be reopened.
- Scores: 200 to 800 per section, 400 to 1600 in total. The exact conversion for the adaptive test is not public,
  so our score is an estimate. Show it as a range and call it an estimate.
- Content areas and their shares are in the test specifications. Read them there; do not write them from memory.
- Sources: [specification overview](https://satsuite.collegeboard.org/media/pdf/digital-sat-test-spec-overview.pdf),
  [assessment framework](https://satsuite.collegeboard.org/media/pdf/assessment-framework-for-digital-sat-suite.pdf),
  [how scores are calculated](https://satsuite.collegeboard.org/scores/what-scores-mean/how-scores-calculated).

## Why students here need it
- **The law, checked on 24 Dec 2026:** Cabinet of Ministers resolution No. 578 of 13 Sep 2025, annex 1, point 42
  ([lex.uz](https://lex.uz/uz/docs/-7726569), edition of 19 Nov 2026). An applicant with 1200 or more is admitted on an
  additional state grant to bachelor's programmes whose entrance exams include the certificate's subjects. The result
  must be sent to the assessment agency electronically, by DI code. Annex 2, point 16 has a similar rule for master's.
- **The details are set each year by the ministry.** For 2026/2027
  ([a university's copy](https://tuit.uz/ru/post/sat-sertifikati-bilan-qoshimcha-davlat-grantiga-qabul)): full-time
  programmes with maths and a foreign language; extra places equal to 50% of the programme's quota; applicants ranked by
  score over up to 5 choices; result sent by 25 June 2026. So 1200 lets you compete, it does not promise a place.
- The 2027/2028 details: one search on 24 Dec 2026 found nothing. Find them before the site states a deadline or a number of places.
  gov.uz refuses automated reading (403), so the owner may need to open it.
- So the natural goal to build around is "reach 1200".

## Content rules (the ones that can sink the project)
- **The repository was public on 24 Dec 2026.** Do not push questions or answer keys until the owner has made it
  private (check `private` with `gh api repos/Ulugbek220907/SATExamination`).
- **Write every question ourselves.** College Board does not allow its test material to be reproduced in commercial
  test prep. This includes Bluebook, the question bank and "leaked" tests on Telegram.
- **Do not feed College Board questions to an AI to rewrite.** One of its pages also refuses use of its questions
  with generative AI. Use the public specifications (skills, lengths, formats) and write from those.
- Files of real SAT tests, whoever sends them, are not opened, copied, rewritten or imported.
- **Every answer is proved before it is published.** Math: solve it independently twice and check it with code.
  Reading and Writing: a second pass that has not seen the key must reach the same single answer, and each wrong
  option needs a written reason. A wrong key costs more trust than a missing test.
- Texts are original or in the public domain, with the source recorded.
- **Trademark:** "SAT" must not be in the name, domain or logo. College Board's
  [guidelines](https://privacy.collegeboard.org/copyright-trademark/guidelines) are strict: they say that marketing
  an SAT prep product with the mark needs written permission. Every page that names the exam says that SAT is a
  trademark of College Board, which is not affiliated with and does not endorse the site. The same page
  (read on 24 Dec 2026) also rules out the mark in domain names, social media pages, slogans and meta tags, and in
  Google and Facebook ads, and says an ad for a tutoring company is not fair use. Permission is asked with a form on that
  page and takes 4 to 6 weeks. How we use the name in headlines and ads is an open question for the owner, not something
  to decide silently.
- The exam screen may work like the real one (timer, flags, crossing out options, question map), but uses no College
  Board or Bluebook logos, artwork or text.

## What to take from TestDay
Copy and adapt; do not link the two code bases. Same stack: Python (Tornado) server, plain HTML/CSS/JavaScript, no
build step, tests in one file, Supabase in production and SQLite locally, Render hosting.

| Need | TestDay file |
|---|---|
| Server, security headers, limits | `server.py`, `mockexam/web.py`, `mockexam/guard.py` |
| Sign-in by email code and Google | `mockexam/auth.py`, `google_signin.py`, `accounts.py` |
| Database and storage | `mockexam/db.py`, `dbcache.py`, `storage.py`, `supabase/schema.sql` |
| Test model, answer-free public view, checks | `mockexam/content.py`, `scripts/validate_content.py` |
| Exam screen, autosave, timer, navigator | `public/js/exam.js`, `highlighter.js`, `public/css/cd-ielts.css` |
| Results and progress | `public/js/results.js`, `progress.js`, `charts.js` |
| Payments (later) | `mockexam/billing.py`, `click_merchant.py`, `dodo.py` |
| Telegram and Instagram (later) | `mockexam/telegram_*.py`, `instagram_reels.py` |

New here: two-stage modules, formulas and graphs, typed-in Math answers (equivalent forms such as 0.5 and 1/2), a
calculator. The real test has the Desmos calculator built in. Its API needs our own key, and no official price was found
(24 Dec 2026); settle this before stage 2, and propose a free alternative if it costs money.

Not needed: recordings, the Speaking examiner, AI marking of essays.

## Lessons from TestDay
- The server decides everything that matters: correct answers and paid access are never sent to the browser early.
  Here that includes module 2, which is chosen on the server.
- Students use phones with slow internet: load little, save answers in the browser, survive a refresh.
- Old material of mixed origin had to be withdrawn or replaced on TestDay. Start with original content only.
- Lists grow: show a few rows and "See more", and ask the server only for those.
- Do not keep heavy files in the database.
- Never put an automatic job live without a limit, an off switch and a record of failures.
- The owner prefers calm pages: large type, few boxes, little text, one main button.
- Short videos: one problem, a character acting it out, little on-screen text, natural Uzbek voice. The template and
  the characters live in the TestDay chat; ask the owner when it is time for videos.
