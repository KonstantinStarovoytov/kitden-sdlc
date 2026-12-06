# A case's details on the desk, and the desk check: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** every dot of "Test cases by tab" opens its case, and a check in Kitden's pull requests
runs the desk's own reader, so the desk needs no upkeep by hand.

**Architecture:** the reader (`desk_cases.py`) keeps the document's order and says why it could
not read. The desk run writes the cases' texts to a fifth file, `cases.json`; `desk.json` gets
only the dots' order and colours. `view.js` joins the two, `index.html` draws. A script,
`desk_check.py`, runs the same reader and compares Kitden's `nightly.yml` with the names the
desk holds; a reusable workflow runs it on Kitden's pull requests.

**Tech Stack:** Python 3.13 (stdlib; `pyyaml` in the check only), plain JavaScript modules
tested in Node through pytest, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-06-desk-case-details-design.md`

## Global Constraints

- Before each commit: `uv run pytest -q`, `uv run ruff check .`,
  `uv run python scripts/check_agent_workflows.py .github/workflows`. All three pass.
- Code, comments, page text and docs are in simple English, short and plain. Sentences on the
  page and in the check are the spec's, character for character.
- No model and no secret anywhere in this change. `desk_cases.py` and `desk_tests.py` stay pure:
  no clock, file or network.
- A text from Kitden's document reaches the page only as text: through `line` and `marks` in
  `view.js`; every address through `href`. `index.html` sets no `innerHTML`.
- A fact that was not read is never good news: a file that cannot be used leaves the dots as
  they are today, never as buttons with another night's texts.
- The reader accepts in the desk run exactly what it accepts in the check: one function,
  `desk_cases.read`.
- Lengths: `TITLE_CUT`, `WHY_CUT`, `STEP_CUT`, `STEPS_CUT`, `NAME_CUT` of `desk_tests.py`, as
  `bench.tests` uses them. At most 40 tabs, 2000 cases, 20 problems named.
- Pin every action by its full SHA with the tag in a comment. Every workflow file and every
  caller in `examples/` starts with `# What:` and `# Why:`.
- A `desk.json` written before this change, and a missing `cases.json`, draw the page as it is
  today.
- Work only in this worktree, on branch `desk-case-details`. Do not touch another worktree or
  the main checkout.
- A fact about a client comes from Agent Docs or the vendor's page, with the address and the
  date; a subagent that cannot reach them writes `not checked`. (No client facts here.)

## Review Focus

- `desk.json` and `cases.json` fetched from two different runs (the commit lands between the
  two reads): the `sha` differs, the dots stay spans. Task 3.
- A `desk.json` of the old shape (no `dots`, no `sha`, no tab `url`): the panel draws as
  before, red first. Task 3.
- A tab with no case with a test (only bullets), and a tab with neither: no error, an empty or
  all-hollow row, `‹ ›` do nothing wrong at the ends. Tasks 1, 3, 4.
- A pull request that deletes one of the two files, or makes `nightly.yml` not YAML, or writes
  a matrix as `include:` or as an expression string: a sentence and exit 1, never a traceback.
  Task 5.
- The open case with the keyboard only: Enter opens, Esc closes, focus comes back to the dot;
  opening a dot in another tab closes the first. Task 4.

---

### Task 1: the reader keeps the order and says why

**Files:**
- Modify: `scripts/desk_cases.py`
- Modify: `tests/test_desk_cases.py`

**Interfaces:**
- Produces:
  - `desk_cases.read(text: str) -> tuple[dict | None, list[tuple[int, str]]]`: the index and
    the problems, each `(line number from 1, sentence)`, in the document's order, at most
    `MAX_PROBLEMS = 20`. The index is None exactly when the list is not empty.
  - `desk_cases.index(text: str) -> dict | None` stays: `read(text)[0]`.
  - Each tab of the index gets `"cases": [key, ...]` (document order) and
    `"none_yet": [text, ...]` (each bullet under "No test yet", without the leading `- `, as
    typed). `tested`, `none` and the `cases` dict by key are as today.
  - `MAX_CASES = 2000`.

The sentences and their line numbers are the spec's table ("What the reader gives"). The
reader keeps going after a problem where it can: a tab with wrong numbers does not hide a case
with no test further down.

- [ ] **Step 1: write the failing tests** in `tests/test_desk_cases.py`:

```python
def test_each_tab_keeps_its_cases_in_the_documents_order_and_its_bullets():
    found, problems = read(TEXT)
    assert problems == []
    overview = found["tabs"][0]
    assert len(overview["cases"]) == 10 and len(overview["none_yet"]) == 4
    assert overview["cases"][0] == ("tests/browser/test_context_numbers.py::"
                                    "test_after_apply_the_overview_card_says_a_new_chat_shows_it")
    assert all(key in found["cases"] for tab in found["tabs"] for key in tab["cases"])
    assert not overview["none_yet"][0].startswith("- ")

def test_a_wrong_number_is_named_on_its_line():
    text = TEXT.replace("10 cases with a test · 4 with no test yet.",
                        "11 cases with a test · 4 with no test yet.")
    found, problems = read(text)
    line = text.split("\n").index("11 cases with a test · 4 with no test yet.") + 1
    assert found is None
    assert problems == [(line, "Overview: the line says 11 cases with a test, the tab has 10.")]
```

  and one test per other row of the spec's table, each asserting the exact sentence and line
  (take the numbers line, the first case's `**Test:**`, `**Why:**`, steps or a step row out of
  the fixture, repeat a test's name, add 2001 cases, 41 tabs, an empty text); two problems in
  one text are both returned, in order; 30 broken cases give 20 problems;
  `index(text) is None` exactly when `read(text)[1]` is not empty, over every broken text of
  this file; a tab with a numbers line "0 cases with a test · 2 with no test yet." and two
  bullets reads with `cases == []`.
- [ ] **Step 2:** `uv run pytest -q tests/test_desk_cases.py` fails: `read` is not defined.
- [ ] **Step 3:** implement. One pass over the lines, as today; the case's ID from the
  `<summary>` is kept for the sentences only and is not in the index.
- [ ] **Step 4:** `uv run pytest -q` passes in full (the other desk tests read `index`).
- [ ] **Step 5:** commit: `Keep the cases' order and say why a document was not read`.

### Task 2: the dots in desk.json, the texts in cases.json

**Files:**
- Modify: `scripts/desk_tests.py`, `scripts/desk_gather.py`, `.github/workflows/desk.yml`
- Modify: `tests/test_desk_tests.py`, `tests/test_desk_gather.py`

**Interfaces:**
- Consumes: the index's `cases` and `none_yet` per tab (Task 1).
- Produces:
  - `desk_tests.failed_cases(history: list[dict], cases: dict | None, now: datetime) -> list[str]`:
    the keys of the cases whose test is among the failed tests of the newest nightly line,
    over the same list `_count` counts `tabs` from (before the cap), sorted; `[]` when
    `tests(...)` would be None or `cases` is None.
  - `desk_tests.cases(index, tests, repo, sha, failed: Collection[str] = ())`: as today, and
    with an index also `"sha": sha or None` (None when it is not a full commit), and per tab
    `"dots"` (one letter per key of the tab's `cases`: `"r"` when the key is in `failed`, else
    `"g"`) and `"url"` (the document's address, `#`, `anchor(name)`; None when the address is
    None). A tab's `failed` is the number of `r`.
  - `desk_tests.anchor(name: str) -> str`: lower case; drop every character that is not a
    letter, a digit, a space, `-` or `_`; each space a `-`.
  - `desk_tests.book(index: dict | None, repo: str, sha: str | None) -> dict`: the content of
    `cases.json`, the spec's shape; `{"sha": None, "tabs": []}` with no index, no full
    commit, or a JSON text longer than `MAX_BOOK = 2_000_000` characters. A case's `url` is
    `https://github.com/{repo}/blob/{sha}/{the key's file}`.
  - `desk_gather.read_bench(...) -> tuple[dict, dict]`: the bench and the book. `main` writes
    `cases.json` (`json.dumps(book, indent=1)`) next to `desk.json`; the empty book when the
    bench was not read.
  - `desk.yml` commits `cases.json` with the other four files, and its comments say five.

- [ ] **Step 1: write the failing tests.** In `tests/test_desk_tests.py`, on the fixture's
  index (`desk_cases.index` of `tests/fixtures/desk_cases/test-cases.md`) and a night where the
  third case of Overview failed in Chromium:

```python
def test_the_dots_are_in_the_documents_order_with_the_failed_case_red_in_its_place():
    failed = failed_cases([night], FIXTURE_INDEX, NOW)
    assert failed == [FIXTURE_INDEX["tabs"][0]["cases"][2]]
    found = cases(FIXTURE_INDEX, tests([night], FIXTURE_INDEX, NOW), REPO, SHA, failed)
    overview = found["tabs"][0]
    assert overview["dots"] == "ggrggggggg" and overview["failed"] == 1
    assert overview["url"] == f"https://github.com/{REPO}/blob/{SHA}/docs/test-cases.md#overview"
    assert found["sha"] == SHA

def test_an_anchor_is_made_as_github_makes_it():
    assert anchor("Catalog and sources") == "catalog-and-sources"
    assert anchor("Apply & Undo (new)") == "apply--undo-new"
```

  and: `cases(...)` with no `failed` gives all `g`; with `sha` not a commit `sha` and every
  `url` are None; `book(FIXTURE_INDEX, REPO, SHA)` has the three tabs, 10 cases and 4 lines in
  Overview, the first case's `url` ends `/tests/browser/test_context_numbers.py`, a title of
  500 characters is cut to 200, 30 steps to 20; `book(None, REPO, SHA)` and
  `book(FIXTURE_INDEX, REPO, None)` are the empty book; so is the book of an index of 2000
  cases with the longest texts, because its JSON is over `MAX_BOOK = 2_000_000` characters. In
  `tests/test_desk_gather.py`: `main` writes `cases.json` with the document's cases at the
  newest nightly line's `sha`; when the document's fetch fails the file is the empty book and
  `desk.json` is still written.
- [ ] **Step 2:** run the two files; the new tests fail.
- [ ] **Step 3:** implement; change `desk.yml`'s status, add and comment lines.
- [ ] **Step 4:** `uv run pytest -q` and
  `uv run python scripts/check_agent_workflows.py .github/workflows` pass.
- [ ] **Step 5:** commit: `Write the cases' texts to cases.json and the dots' order to desk.json`.

### Task 3: the view joins the two files

**Files:**
- Modify: `docs/desk/view.js`, `docs/desk/index.html` (only the `?v=`)
- Modify: `tests/test_desk_page.py`

**Interfaces:**
- Consumes: `bench.cases` with `sha`, `dots`, tab `url` (Task 2); `cases.json` (Task 2).
- Produces, in `view.js`:
  - `view(desk, now).cases`: also `sha` (text or null), and per tab `url` (through `href`) and
    `dots` in the document's order when every tab of `bench.cases` has a well-formed `dots`
    (only `g` and `r`, as long as `tested`, with `failed` letters `r`); the hollow dots
    follow. Otherwise the dots are as today (red first) and `sha` is null.
  - `export function caseBook(cases, file)`: `cases` is `view(...).cases`, `file` the parsed
    `cases.json`. Returns null when the file cannot be used (the spec's list under "The page"),
    else one list per tab, one entry per dot, in the dots' order:
    `{state, label, where, title, why, steps: [{step, expect}], test: {name, url} | null,
    place, says}`. `title` is pieces from `marks` for a hollow dot (the document's line) and
    for a case; `why`, `step`, `expect` are pieces from `marks`; `test.name` is the file's
    name (`test_context_numbers.py`); `place` is `1 of 14`; `says` is the title's plain text,
    a comma, the label.
  - The test runner's `call` gets `caseBook` (`{call: 'caseBook', desk, file, now}`).

- [ ] **Step 1: write the failing tests** in `tests/test_desk_page.py`, on a desk built with
  Task 2's functions from the fixture's index and its book: the dots of Overview are
  `['green', 'green', 'red', …, 'none' × 4]`; a `bench.cases` with `dots` taken out of every
  tab gives red first and `sha` null; a `dots` with a wrong length, a letter `x`, or two `r`
  for `failed: 1` gives the same; `caseBook` gives for Overview's third dot
  `state == 'red'`, `label == 'Failed last night'`, `where == 'Overview · Cards, worst first'`,
  `place == '3 of 14'`; for its first `label == 'Has a test'` and
  `test == {'name': 'test_context_numbers.py', 'url': 'https://github.com/…'}`; for its last
  `state == 'none'`, `label == 'No test yet'`, `where == 'Overview'`, `steps == []`,
  `test is None`; null for: a file that is a list, a `sha` that differs, a tab's name changed,
  one case taken out, one line taken out, a `title` that is a number; a title
  `<img src=x onerror=alert(1)>` comes back as the same characters; a case `url` on
  `evil.example` gives that entry `test.url` null and the rest of the entry as before; every
  address in the result matches `ALLOWED`.
- [ ] **Step 2:** `uv run pytest -q tests/test_desk_page.py` fails on the new tests.
- [ ] **Step 3:** implement; set the new `?v=` in `index.html` (the first 12 hex of the
  SHA-256 of `view.js`).
- [ ] **Step 4:** the command passes.
- [ ] **Step 5:** commit: `Give each dot its case`.

### Task 4: the page opens a case

**Files:**
- Modify: `docs/desk/index.html`
- Modify: `tests/test_desk_page.py`

**Interfaces:**
- Consumes: `view(...).cases` and `caseBook` (Task 3).
- Produces: the panel of the spec's "What the owner sees" and "The page".

Rules:
- `cases.json` is fetched after the desk is drawn, from the folder `desk.json` comes from,
  with the same fetch options; the page does not wait for it. A fetch that fails, a body that
  is not JSON, and `caseBook` null all leave the dots as spans.
- With a book each dot is a `<button type="button">` with `aria-label` (`says`), `title` (the
  title's plain text) and `aria-expanded`; the row of dots is no longer `role="img"`.
- One case is open at a time, drawn under its tab's row in a region named by its title: the
  `where` line, `‹`, `place`, `›`, `×`; the title; the label with its dot; `Why:`; the steps
  in the table "What failed" uses (`.fsteps`); `The test: <name>` as a link when `test.url`
  is set, and `In the document` as a link to the tab's `url` when set.
- The same dot again, `×` or Esc closes it and focus goes back to the dot. `‹` and `›` open
  the tab's dot before and after, and are disabled at the ends. Opening a dot of another tab
  closes the first.
- A dot's place to tap is at least 24 by 24 CSS pixels, at 375 px wide too.
- The tab's name is a link when its `url` is set; the bar has `The document` as a link when
  `cases.url` is set.
- `window.renderDesk(desk, now, book)` takes the parsed `cases.json` as a third argument, for
  a look in the console.

- [ ] **Step 1: write the failing tests** in `tests/test_desk_page.py`: the page's text names
  `cases.json` once, built from the same base as `desk.json`; it has no `innerHTML`,
  `insertAdjacentHTML` or `outerHTML`; `test_the_page_reads_only_keys_the_view_gives` holds
  for the new keys.
- [ ] **Step 2:** the new tests fail.
- [ ] **Step 3:** implement, in the page's present style (its colours, `make`, `panel`,
  `link`).
- [ ] **Step 4:** `uv run pytest -q` passes.
- [ ] **Step 5:** commit: `Open a case from its dot`.

### Task 5: the check's script

**Files:**
- Create: `scripts/desk_check.py`, `tests/test_desk_check.py`,
  `tests/fixtures/desk_check/nightly.yml` (Kitden's file:
  `git -C /Users/amandawoodward/Documents/work/mcp-gateway show origin/main:.github/workflows/nightly.yml`)
- Modify: `tests/test_desk_tests.py` or `tests/test_desk_post.py` (the lists held together)

**Interfaces:**
- Consumes: `desk_cases.read` (Task 1); `desk.NIGHTLY`, `desk_tests.TEST_STEPS`,
  `desk_tests.KINDS`, `desk_post.MEANS`, `desk_bench.SYSTEMS`, `PYTHONS`, `CLIENT_SYSTEMS`,
  `ENGINES`, `STARTUP_STEP`.
- Produces:
  - `desk_check.nightly_problems(workflow: object) -> list[str]`: pure; the spec's table under
    "The script", both ways, a job too. Anything of another shape (not a mapping, no `jobs`,
    a matrix that is not a mapping of lists) is a sentence, not an error.
  - `desk_check.main(argv: list[str]) -> int`: `--cases <file>`, `--nightly <file>`, each
    optional. Prints `::error file=docs/test-cases.md,line=<n>::<sentence>` and
    `::error file=.github/workflows/nightly.yml::<sentence>`; 1 with any problem. With none it
    prints what it read (`9 tabs, 165 cases with a test, 30 with none.`,
    `nightly.yml: 4 jobs, as the desk reads them.`), or
    `Neither file changed: nothing to check.` with no argument; 0.
  - The script runs as `uv run --no-project --no-config --with pyyaml python <path>` from
    another folder. If importing `desk` needs more than `pyyaml`, `NIGHTLY` moves to
    `desk_bench.py` and `desk.py` imports it from there.

Each nightly sentence says what the desk has, what the workflow has, and what to do first, as
the spec's example does: `the desk does not know the engine "edge". Add it to ENGINES in
kitden-sdlc's scripts/desk_bench.py first.`

- [ ] **Step 1: write the failing tests** in `tests/test_desk_check.py`:

```python
def test_kitdens_own_files_pass(capsys):
    assert main(["--cases", str(CASES), "--nightly", str(NIGHTLY)]) == 0
    assert "3 tabs, 16 cases with a test, 4 with none." in capsys.readouterr().out

def test_a_new_engine_is_named_with_what_to_do_first():
    workflow = yaml.safe_load(NIGHTLY.read_text())
    workflow["jobs"]["engines"]["strategy"]["matrix"]["leg"].append("edge")
    assert nightly_problems(workflow) == [
        'the desk does not know the engine "edge". Add it to ENGINES in kitden-sdlc\'s '
        "scripts/desk_bench.py first."]
```

  and one test per row of the table, each breaking a copy of the fixture one way (a job
  renamed, a job added, a job given a `name:`, an `os` taken out of `systems`, a Python added,
  an `os` added to `clients`, an engine taken out, "The browser tests" renamed in `engines`,
  the pytest step given a `name:`, the measure-start step taken out) and asserting one
  sentence that names the value; `nightly_problems` of `None`, `[]`, `{"jobs": {}}` and of a
  workflow whose `systems` matrix is `{"include": [...]}` or the string `${{ fromJSON(x) }}`
  returns sentences; `main` with a cases file with a wrong number prints
  `::error file=docs/test-cases.md,line=` and returns 1; with a path that does not exist
  returns 1 and prints a sentence; with a nightly file that is not YAML the same; with no
  argument returns 0. The lists: the keys of `TEST_STEPS`, of `KINDS`, and the keys of `MEANS`
  that are nightly jobs, are the jobs of `nightly.yml` in `desk.NIGHTLY`.
- [ ] **Step 2:** `uv run pytest -q tests/test_desk_check.py` fails: no module.
- [ ] **Step 3:** implement.
- [ ] **Step 4:** `uv run pytest -q` passes; from `/tmp`-like another folder,
  `uv run --no-project --no-config --with pyyaml python <worktree>/scripts/desk_check.py
  --cases <fixture> --nightly <fixture>` ends with 0.
- [ ] **Step 5:** commit: `Check that the desk can read Kitden's cases and nightly workflow`.

### Task 6: the workflow, its caller and the docs

**Files:**
- Create: `.github/workflows/desk-check.yml`, `examples/desk-check.yml`
- Modify: whatever `uv run python scripts/map_text.py --write` changes (the README, RULES.md,
  the map), `docs/owner.md`, `docs/agents.md`
- Modify: `tests/` where the workflows and examples are listed, if a test lists them

**Interfaces:**
- Consumes: `scripts/desk_check.py` (Task 5).
- Produces: the reusable workflow "Check what the desk reads" (`on: workflow_call`, no
  inputs, no secret, `permissions: {}` at the top and `contents: read` on the job, job id
  `check`), built step for step as `.github/workflows/list-check.yml`: harden-runner in audit,
  the two `job.workflow_*` values checked, the pull request checked out with depth 2 and no
  credentials, `.kitden-sdlc` cleared, kitden-sdlc checked out at `job.workflow_sha`, uv set
  up with no cache. Then:
  - one step finds which of `docs/test-cases.md` and `.github/workflows/nightly.yml` differ
    between `HEAD^1` and `HEAD` (by `git diff --name-only`, or the blob ids) and writes each
    changed file from git (`git show HEAD:<path>`) into `$RUNNER_TEMP`; a file the pull
    request deleted is written as an empty file, so the script names it;
  - one step runs the script from `$RUNNER_TEMP` with
    `uv run --no-project --no-config --with pyyaml`, passing `--cases` and `--nightly` only
    for the files that changed.
  - `examples/desk-check.yml`: `on: pull_request` with no `paths:`, `permissions: {}`,
    a `concurrency` group per pull request, job `check` using
    `KonstantinStarovoytov/kitden-sdlc/.github/workflows/desk-check.yml@main` with
    `contents: read`.

`docs/owner.md` gets, where it describes the desk's panels: that a dot opens its case, and
that the check is required in Kitden and what to do when it is red (the sentence says which
file and line; for a nightly name, kitden-sdlc changes first). `docs/agents.md` gets
`cases.json` among the files the desk run writes, and the check among the workflows with no
model.

- [ ] **Step 1:** write both workflow files.
- [ ] **Step 2:** `uv run python scripts/map_text.py --write`; read what it changed.
- [ ] **Step 3:** `uv run python scripts/check_agent_workflows.py .github/workflows`,
  `uv run pytest -q` and `uv run ruff check .` pass.
- [ ] **Step 4:** run the workflow's two shell steps by hand in a throwaway clone of Kitden
  (`git clone --depth 2`, a merge commit that changes one number in `docs/test-cases.md`):
  the script prints the `::error` line and ends with 1; with no change it prints
  `Neither file changed: nothing to check.` and ends with 0. Put both outputs in the report.
- [ ] **Step 5:** write the docs.
- [ ] **Step 6:** commit: `Check what the desk reads on Kitden's pull requests`.

---

## After this plan

Not tasks of this plan; each waits for the step before it.

1. This branch's pull request is merged; the `desk` workflow is run once by hand, so
   `cases.json` exists.
2. A pull request in Kitden, in its own worktree, after reading Kitden's `AGENTS.md`: the
   caller `.github/workflows/desk-check.yml`, the two rules in `AGENTS.md`, the sentence in
   `docs/development.md` (the spec's "In Kitden").
3. When that is merged and the check has run once: the check becomes required in Kitden's
   ruleset for main, by the owner or on his word.
