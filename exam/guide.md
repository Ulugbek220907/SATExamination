# How to write a test file

One test is one JSON file in UTF-8. Upload it on the Admin page. It is checked first, and nothing changes on the site until it is published.

## Rules
- Write every question yourself. Do not copy or reword questions from College Board, Bluebook, the question bank or "leaked" tests: they may not be used here.
- Every question has one right answer. Solve it twice before you publish it. The site checks the shape of the file, not whether the answer is right.
- Passages are written by us, or are in the public domain. Say which in `source`.
- Everything is in English.

## The file
- `id`: lower-case letters, digits and hyphens. A file with the same `id` replaces the older one. `title`: up to 80 letters.
- `modules`: in order. Each has `section` (`rw` or `math`), `seconds`, and `questions`.

## A question
- `id` (unique in the file), `type` (`choice` or `typed`; typed is for math only), `skill`, `level` (`easy`, `medium`, `hard`), `stem`, `explanation` (a list of paragraphs), `source`.
- `choice`: `options` A to D, `answer`, and `why_wrong` with a reason for each of the three wrong options.
- `typed`: `accept`, a list of right answers as text, such as `["15/2"]`. Equal values, such as 7.5, are accepted too.
- `passage`: a list of paragraphs. In `rw` the text is 25 to 150 words. `notes` with `notes_intro`: a list of notes, for the skill `synthesis`.

## Inside a text
- Maths between dollar signs: `$x^2$`, `$x_1$`, `$\frac{1}{2}$`, `$\sqrt{3}$`, `$\le$`, `$\ge$`, `$\ne$`, `$\pi$`, `$90\circ$`, `$\angle$`. In JSON a backslash is written twice: `"$\\frac{1}{2}$"`. A dollar sign that is not maths is `\$`, in JSON `"\\$5"`.
- `*italic*`, `[[underlined]]`, and `______` for the blank.

## Figures
Never use image files. A figure is written as code in the question, and the site draws it. Each needs `alt`, one sentence that says what it shows without giving the answer away (a table does not need it). Formulas in a graph use `x`, numbers, `+ - * / ^`, `( )`, `| |`, `sqrt`, `sin`, `cos`, `tan`, `ln`, `log`, `exp`, `pi` and `e`.

{{FIGURES}}

More for `graph`: `"step": [1, 10]` (lines of the grid), `"labels": ["Time", "Distance"]` (names of the axes), a curve `{"f": "2x + 1", "from": 0, "to": 4, "dashed": true, "name": "p"}`, a vertical line `{"x": 3}`, a broken line `{"through": [[0, 0], [3, 150], [5, 150]]}`, a point with a name `[3, 2, "P"]`, an open point `{"at": [1, 1], "open": true}`.
More for `shape`: `"dashed": ["CD"]`, and `"hide": ["D"]` for points without a name.
`drawing` takes any SVG code made of shapes and text. Use single quotes inside it, or write `\"`. No scripts, no `<style>` block, no links, no pictures.

## Skills
{{SKILLS}}

## A complete example
```json
{{EXAMPLE}}
```
