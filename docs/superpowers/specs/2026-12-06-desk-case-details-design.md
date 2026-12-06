# A case's details on the desk, and a check that keeps the desk reading

## Why

The desk's "Test cases by tab" panel draws one dot per case, but a dot is only a count. The
owner asked on 6 Dec 2026:

- how to open a case and see its steps and what each should show. Today that is only possible
  for a case that failed last night ("What failed"), or in Kitden's `docs/test-cases.md`;
- that adding a case is never forgotten when Kitden changes, and that the desk needs no upkeep
  by hand.

What already holds, checked on 6 Dec 2026:

- Kitden's `tests/unit/test_test_cases_doc.py` fails when a browser test has no case in
  `docs/test-cases.md`, or a case names no test. Kitden's unit tests run on every pull request
  (`release.yml`).
- The desk reads the document at the night's commit on every run. Its reader read the last
  four versions of the document (161, 162, 165 and 165 cases) with no change here.

What does not hold yet:

1. **The document's form.** The desk's reader is strict: a tab's line "N cases with a test · M
   with no test yet." must agree with the cases and bullets under it, every case needs its
   `**Why:**`, `**Test:**` and steps. Nothing in Kitden checks this. One forgotten number makes
   the whole panel "The test cases could not be read.", and the owner learns it on the desk.
2. **A new thing on the page with no test.** No rule in Kitden asks for a "No test yet" line.
3. **Steps that went stale.** A test changes, its case's steps do not. Only a reviewer sees it.
4. **Names from Kitden's nightly workflow.** The desk holds the nightly's job names, its
   matrices and three step names (`scripts/desk_bench.py`, `scripts/desk_tests.py`). A rename in
   Kitden turns those rows grey, and nothing says so before the merge.

## What the owner sees

**On the desk.** The panel looks as today, with these changes:

- The dots of a tab are in the document's order, feature by feature. A case that failed last
  night is red in its own place (today the red ones come first).
- Pointing at a dot shows the case's title. A dot is a button: a click, a tap, or Enter on it
  opens the case under that tab's row:

  ```
  Overview · Cards, worst first                                   ‹ 1 of 14 ›   ×
  After Apply the skill list card says the new limit and leaves Needs attention
  ● Has a test
  Why: A fixed limit would still be shown as a problem to a person.

  #  Step                                               Expect
  1  Open Kitden; on the "Skill list in Claude Code"    —
     card click Set to 1.1%.
  2  Click Apply.                                       Undo shows
  3  Go to Overview.                                    The "Skill list in Claude Code" card says …

  The test: test_context_numbers.py · In the document
  ```

- A red dot's case says "Failed last night" in place of "Has a test". A hollow dot's case is
  the document's one line and "No test yet": the document has no steps for it.
- One case is open at a time. The same dot again, `×` or Esc closes it. `‹` and `›` go to the
  tab's case before and after, so a finger that lands on the next dot is one tap from the
  right one.
- A tab's name is a link to its section of the document, and the panel's bar has a link to the
  document.
- When the cases' texts could not be loaded, the dots are as today: not buttons. Nothing else
  on the page changes.

**In Kitden.** Every pull request gets a check, "Check what the desk reads", and main requires
it (the owner's choice, 6 Dec 2026). It looks at `docs/test-cases.md` and
`.github/workflows/nightly.yml` when the pull request changes them, and is green in seconds
when it changes neither. It is red when the desk could not read the result, with one plain
line per problem, on the file's line:

```
docs/test-cases.md, line 18: Overview: the line says 11 cases with a test, the tab has 12.
docs/test-cases.md, line 412: Library, L7: the case has no **Test:** line.
.github/workflows/nightly.yml: the desk does not know the engine "edge". Add it to ENGINES in
kitden-sdlc's scripts/desk_bench.py first.
```

## Goals

- Every dot opens its case: title, feature, why, steps and what each should show.
- The desk and the pull request check use one reader, so they cannot disagree.
- A document or a nightly workflow the desk could not read does not merge in Kitden unnoticed.
- Kitden's rules ask for a case, or a "No test yet" line, with every change to the page.
- No file in kitden-sdlc changes when Kitden adds a case, a feature or a tab.

## Not in this change

- Writing cases from tests, by a script or a model (see Approaches).
- Cases for unit tests and client tests: the document has none.
- The hand cases under "## By hand".
- A check of `latest-deps.yml`, `use.yml` and `release.yml`, which the desk also reads.
- A link from a "What failed" entry to its dot, and an address that opens a case.

## Must not happen

- A text from Kitden's document reaches the page as anything but text. It goes through the
  same `line` and `marks` as a failed case's texts do today.
- The texts of one night are shown on the dots of another. When the two files do not agree,
  the dots are not buttons.
- The check runs a file the pull request brings, or holds a secret or a model.
- The desk's reader accepts in the desk run what it refuses in the check, or the other way.

## The data

### What the reader gives

`desk_cases.py` stays pure. Two things change.

- It keeps the order. Each tab of the index gets `cases`: the keys of its cases in the
  document's order, and `none_yet`: the text of each bullet under its "No test yet", as typed,
  without the leading `- `.
- It says why. A new `read(text)` returns the index and a list of problems, each a line number
  (1-based) and a sentence. `index(text)` stays and returns `read(text)`'s index. The index is
  None exactly when the list is not empty. Every way `index` returns None today gets its
  sentence, and the sentence names the tab and, for a case, its ID from the document (`O1`),
  which is kept for this only. The reader keeps going after a problem where it can, so one run
  of the check names every problem it can find, at most 20.
- It takes Windows line ends: a line's trailing carriage return is dropped, so a document
  saved with them reads the same in the check and on the desk.

The sentences, with the values of the example:

| When | Sentence |
| --- | --- |
| no `## ` tab before "## By hand" | `No tab was found.` |
| more than 40 tabs | `More than 40 tabs.` |
| a second tab of one name | `Overview: the tab is named twice.` |
| a tab with no numbers line | `Overview: no line "N cases with a test · M with no test yet."` |
| cases counted are not N | `Overview: the line says 11 cases with a test, the tab has 12.` |
| bullets counted are not M | `Overview: the line says 4 with no test yet, "No test yet" has 5.` |
| a case outside a feature, or under "No test yet" | `Overview, O3: the case is not under a feature.` |
| a case with no `**Test:**` | `Overview, O3: the case has no **Test:** line.` |
| a case with no `**Why:**` | `Overview, O3: the case has no **Why:** line.` |
| a case with no step | `Overview, O3: the case has no steps.` |
| a step row that is not three cells | `Overview, O3: the row is not "\| n \| step \| expect \|".` |
| a test named by two cases | `Overview, O3: its test is also the test of O1.` |
| more than 2000 cases | `More than 2000 cases.` |

The last row is new: it bounds the new file. A case with a bad row is named once, for the row,
and not also for having no steps. The line number is the tab's numbers line for the
two count rows, the tab's heading when there is no numbers line, the case's `<summary>` line
for a case, the row's own line for a row, and 1 for the rest.

### `cases.json`

The desk run writes a fifth file next to `desk.json` on the `numbers` branch, and `desk.yml`
commits it with the others. A new pure function in `desk_tests.py` builds it from the index,
the night's failed tests, the repository and the night's commit:

```json
{"sha": "<the night's commit>",
 "tabs": [{"name": "Overview",
           "cases": [{"test": "tests/browser/test_context_numbers.py::test_after_apply_…",
                      "feature": "Cards, worst first",
                      "title": "After Apply the skill list card says the new limit …",
                      "why": "A fixed limit would still be shown as a problem to a person.",
                      "steps": [["Open Kitden; on the … click **Set to 1.1%**.", "—"]],
                      "url": "https://github.com/<repo>/blob/<sha>/tests/browser/test_context_numbers.py"}],
           "none": ["**Connect** on a card for a client the gateway does not reach"]}]}
```

- A title, a why, a feature and a test's name are cut to the lengths `bench.tests` uses today
  (`TITLE_CUT`, `WHY_CUT`, `NAME_CUT`). A step and what it should show keep 1000 characters and
  a "No test yet" line 400: today's document has three expectations over 400 characters and one
  line over 200. A text that is cut ends with `…`, so a cut text is never shown as the whole
  one. A tab's name is cut as in `desk.json`, with no mark: the page compares the two.
- A case with more than 20 steps keeps the first 19 and a last row `and N more steps` /
  `See the document.`
- A markdown link in a "No test yet" line is kept as its text only.
- With no index the file is `{"sha": null, "tabs": []}`. So it is when the file would be over
  2,000,000 characters: the page must not load a file of any size, and the dots are then not
  buttons.
- With today's document (166 cases) it is about 185 KB.
- The two builders run guarded in the desk run, as the other readers do: a fault in one costs
  the cases panel or this file, never the rest of the bench.

### `desk.json`

`bench.cases` gets what the page needs to draw the dots without the texts:

```json
{"read": true, "sha": "<the night's commit>", "url": "…/blob/<sha>/docs/test-cases.md",
 "tabs": [{"name": "Overview", "tested": 11, "none": 4, "failed": 1,
           "dots": "ggrgggggggg", "url": "…/docs/test-cases.md#overview"}]}
```

- `dots` has one letter per case with a test, in the document's order: `r` when the case's
  test is among last night's failed page tests, else `g`. A tab's `failed` number stays where
  it is counted today (before the cut to 10 entries); the letters come from the same night's
  failed tests, so the number of `r` is `failed`, and the page checks that it is.
- A tab's `url` is the document's address with the heading's anchor as GitHub makes it: lower
  case; every character that is not a letter, a digit, a space, `-` or `_` dropped; each space
  a `-`. None when the document's address is None.

## The page

`view.js` stays the place for words and checks; `index.html` only draws.

- `view(desk, now).cases.tabs[]` gets `url` (through `href`) and its `dots` in the document's
  order when `bench.cases` has a well-formed `dots` for every tab (only `g` and `r`, as long as
  `tested`, with `failed` letters `r`); the hollow dots follow. A `desk.json` of the shape
  before this change, with no `dots`, draws as today.
- A new exported pure function takes the view's cases and the parsed `cases.json` and returns,
  per tab and per dot, what the open case shows; or null when the file cannot be used: not an
  object, its `sha` is not `bench.cases.sha`, a tab's name differs, a tab's `cases` is not as
  long as `tested` or its `none` not as long as `none`, or a field has the wrong type. Per dot:
  `state` (`green`, `red`, `none`), `label` (`Has a test`, `Failed last night`, `No test yet`),
  `where` (`Overview · Cards, worst first`; the tab alone for a hollow dot), `title`, `name`
  (the title as plain text), `why`, `steps` (pieces from `marks`, as a failed case's steps are
  today), `test` (the file's name and its address through `href`, or null), `place`
  (`1 of 14`), and `says`, the dot's name for a screen reader: the name, a comma, the label.
- `index.html` loads `cases.json` after the desk is drawn, from the same folder as `desk.json`,
  with the same fetch options, and does not wait for it. Until it is there, and when it cannot
  be used, the dots are the spans they are today. When it can be used the dots become buttons.
- The open case is drawn under the tab's row, with the steps in the table "What failed" uses.
  It is a region with a name, and focus goes to it when it opens and back to its dot when it
  closes. After `‹` or `›` focus stays on the arrow, and a line for screen readers says the new
  case and its place.
- Where the pointer is a finger (`pointer: coarse`) a dot's place to tap is 24 by 24 CSS
  pixels, at 375 px wide too. With a mouse the dots keep their size and the button fills the
  space between them.
- Under 860 px wide a steps table, here and in "What failed", puts what a step should show
  under the step, so nothing scrolls sideways on a phone.
- The `?v=` in `index.html` follows `view.js`, as today.

## The check

### The script

`scripts/desk_check.py`, with no model and no network:
`--cases <file>` and `--nightly <file>`, at least one. It prints one
`::error file=<path in Kitden>,line=<n>::<sentence>` per problem and ends with 1, or prints
one line per file of what it read (`9 tabs, 166 cases with a test, 30 with none.`) and ends
with 0. A file that is given and cannot be read, a workflow that is not YAML, and a call with
no file are problems. It reads a file's bytes as the desk run does, so the two see the same
text.

- The cases: `desk_cases.read`.
- The nightly: a new pure function next to the names it checks, given the parsed workflow:

| The desk has | The workflow must have |
| --- | --- |
| the jobs of `nightly.yml` in `desk.NIGHTLY` | these job ids and no other (`systems`, `clients`, `browser`, `engines`), none with a `name:` |
| `desk_bench.SYSTEMS`, `PYTHONS` | `systems`' matrix `os` and `python`, the same values |
| `desk_bench.CLIENT_SYSTEMS` | `clients`' matrix `os`, the same values |
| `desk_bench.ENGINES` | `engines`' matrix `leg`, the same values |
| the job names GitHub builds | the matrix's keys, in order: `os, python` / `os` / `leg`, with no `include`, `exclude` or other key |
| `desk_tests.TEST_STEPS` values | in each job, a step of that name |
| `desk_bench.STARTUP_STEP` | in `systems`, a step of that name |

  A step's name is its `name:`, or `Run ` and the first line of its `run:` when it has none,
  as GitHub shows it.
  A value the workflow has and the desk does not, and a value the desk has and the workflow
  does not, are both problems; so is a job. A new nightly job the desk does not know would be
  red with no row to show it.

  The desk names the nightly's jobs in four places: `desk.NIGHTLY`, and the keys of
  `desk_tests.TEST_STEPS`, `desk_tests.KINDS` and `desk_post.MEANS`. `desk.NIGHTLY` is the one
  the check reads. A test in kitden-sdlc holds the other three to it, so changing one list
  alone fails here first. If the check's job cannot import `desk.py` with only `pyyaml` added,
  the list moves to `desk_bench.py` and `desk.py` imports it from there. Each sentence ends with what to do first: the names live in
  kitden-sdlc, so kitden-sdlc changes first and Kitden's pull request then passes.

### The workflow

`.github/workflows/desk-check.yml`, name "Check what the desk reads": `on: workflow_call`, no
inputs, no secret, no model, `contents: read`, one job with the id `desk-reads`. It is built
as `list-check.yml` is: it checks
out the pull request without credentials, checks out kitden-sdlc at the commit the workflow
file comes from, takes both files from git and not from the disk, and runs the script from the
temp folder with `uv run --no-project --no-config --with pyyaml`.

It checks a file only when the pull request changed it (the merge commit's first parent
against the merge). So after kitden-sdlc learns a new name, only the Kitden pull request that
brings the name is checked against it, and a pull request that only edits the cases is not
red for the nightly. When the pull request changed neither file it says so in one line and
passes: main requires the check, so it has to finish on every pull request. That path does
not fetch uv or pyyaml, so most pull requests cannot be red because a download failed. A path
that is there and is not a file is `the path is not a file.` and red.

Unlike the list check it turns red: a document the desk cannot read is a fact, not a guess.

`examples/desk-check.yml` is the caller, on every `pull_request`, with no `paths:` (a required
check that does not run would leave a pull request waiting), calling `@main`. Its job's id is
`desk-check`: Kitden's list check already runs as `check / check`, and a required check needs
a name of its own. The map, the
README and RULES.md follow through `scripts/map_text.py --write`.

## In Kitden

A second, small pull request in Kitden, after this one is merged:

- `.github/workflows/desk-check.yml`, the caller from `examples/`.
- `AGENTS.md`, two rules, in the words of the rules around them:
  - A change to what a person can do on the page comes with a browser test and its case in
    `docs/test-cases.md`, or with a line under that tab's "No test yet", in the same pull
    request.
  - A change to a browser test updates its case's steps in `docs/test-cases.md` in the same
    pull request.
- `docs/development.md`, "Browser tests": one sentence that the tab's numbers line changes
  with a new case, and that "Check what the desk reads" checks it.

After that pull request is merged and the check has run once, main's ruleset in Kitden gets
the check as required, under the name GitHub gives the run: `desk-check / desk-reads` (the
caller's job, then this workflow's job). The ruleset is the owner's: it is changed by him, or
on his word.

The review agent reads Kitden's `AGENTS.md` on every pull request, so the two rules are
checked by it; no prompt in kitden-sdlc changes.

## After the merge

- Run the `desk` workflow once by hand, so `cases.json` exists. Until then the page finds no
  file and the dots are not buttons.

## Limits

- Stale steps (3 above) are caught by a rule and a reviewer, not by a script.
- A page change with no test and no "No test yet" line is caught the same way.
- Between kitden-sdlc learning a new nightly name and Kitden's pull request merging, the
  desk draws that night with the new names: a renamed step is grey for those nights.
- The check is required and runs kitden-sdlc's script at its `main`: a broken script there
  stops every pull request in Kitden until it is mended.
- A tab's link relies on GitHub's way of making anchors.
- A pull request that edits Kitden's own caller file can change what the required check runs,
  as with every required check there. The owner sees that file in the diff.
- The check does not read the nightly's `on:`, and not the other workflows the desk reads.

## Safety

- `cases.json` is written by the desk run, which holds no model. Its texts are Kitden's and
  are cut in Python; the page puts them in as text and builds every address through `href`.
- The page's Content-Security-Policy already allows `raw.githubusercontent.com`; it does not
  change.
- The check's job reads the pull request's two files as data from git. It has no secret and
  only `contents: read`.

## Tests

- `tests/test_desk_cases.py`: the order lists and the bullets' texts on the fixture; each
  sentence of the table with its line number; `index` is None exactly when `read` has a
  problem; two problems in one document are both named; Kitden's document at `76bc022`, kept
  as a fixture, reads with no problem, and with Windows line ends reads the same.
- `tests/test_desk_tests.py`: `dots` for a night with one failed case, in the document's
  order; the number of `r` is the tab's `failed`; a tab's anchor for "Catalog and sources" and
  for a name with a mark in it; `cases.json` for the fixture, its texts cut, and with no index.
- `tests/test_desk_gather.py`: `main` writes `cases.json`; with the document not read it is the
  empty one.
- `tests/test_desk_page.py`: dots in the document's order; a `desk.json` with no `dots` draws
  as before; the new function's values for a green, a red and a hollow dot; null for each way
  the file cannot be used; a title `<img src=x onerror=alert(1)>` comes back as the same
  characters; an address that is not GitHub's gives null.
- `tests/test_desk_check.py`: the script's lines and exit code for a good pair of files, for
  each row of the nightly table broken in a copy of Kitden's `nightly.yml`, for a job added to
  it, for a missing file and for no file; the keys of `TEST_STEPS`, `KINDS` and `MEANS` against
  `desk.NIGHTLY`. The workflow passes `scripts/check_agent_workflows.py`.
- By eye, in the browser: open and close a case with the mouse and the keyboard, in dark, light
  and at 375 px wide, on a night with a red dot and on one without.

## Approaches

1. **The document stays the one source; checks close the gaps.** Chosen by the owner on
   6 Dec 2026. Kitden already refuses a browser test with no case. What is missing is small:
   a check of the form with the desk's own reader, a check of the nightly's names, two rules.
2. **Make the document from the tests.** Steps live in each test's docstring and a script
   writes the document. A case cannot be forgotten, but 165 tests are rewritten two days after
   the document was, "No test yet" and the hand cases stay hand-written, and steps in a
   docstring go stale as steps in a document do.
3. **A model writes the case when a test appears.** It costs a run each time and puts text
   nobody read into a document people rely on. Kitden's own test already makes the author
   write the case in the same pull request.

For the dots: the texts could go into `desk.json` (it would grow from 56 KB to about 190 KB
and every reader of it would carry them) or be read by the page from GitHub's API as the
document itself (a second reader, in JavaScript). A file of its own, written by the one
reader, is the smallest.

## Left to the builder

- The names of the new functions and of the view's new keys.
- The look of the open case and of a dot that is open, within `docs/desk`'s present style.
- How the dots get their 24 px place to tap.
- Where the nightly's check function lives.
- The exact sentences for the nightly's problems, in the manner of the example above.
