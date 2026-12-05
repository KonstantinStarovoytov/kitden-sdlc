# Failed tests and test cases on the desk: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** the desk names each test that failed last night, its case from Kitden's
`docs/test-cases.md` and where it failed, and shows the cases of each tab as dots.

**Architecture:** two new pure modules. `desk_tests.py` reads pytest's summary from a job's log,
keeps each job's failed tests in `history.json`, and builds `bench.tests` and `bench.cases` for
`desk.json`. `desk_cases.py` turns the text of `docs/test-cases.md` into an index.
`desk_gather.py` does the reads (the logs of red test jobs, the document at the night's
commit); `view.js` makes the words; `index.html` draws two panels.

**Tech Stack:** Python 3.13 with the standard library only, pytest; plain ES modules, tested in
Node as `tests/test_desk_page.py` does.

**Spec:** `docs/superpowers/specs/2026-12-05-desk-test-cases-design.md`

## Global Constraints

- Nothing changes in Kitden. No model writes or chooses a word.
- A fact that was not read is grey or null, never good news.
- The texts from Kitden (a case's tab, feature, title, why, steps; a test's name) go on the
  page as text nodes. No link is built from them. The CSP does not change.
- Cuts, made in Python: title 200 characters, why 300, a step or an expect 400, 20 steps, a
  test's name 200. A test's path is kept only when it fully matches `tests/[\w/.-]+::[\w:]+`.
- At most 50 failed tests kept per job; at most 10 entries in What failed; 14 nights
  (`desk_bench.NIGHTS`).
- After any change to `docs/desk/view.js`, the `?v=` in `index.html` is the first 12 hex of
  its SHA-256 (`tests/test_desk_page.py` checks it).
- Before each commit: `uv run pytest -q`, `uv run ruff check .`,
  `uv run python scripts/check_agent_workflows.py .github/workflows`.
- A fact about a client comes from Agent Docs or the vendor's page, with the address and the
  date; a subagent that cannot reach them writes `not checked`. (No client facts here.)
- Words on the page, exactly:
  - panels: `What failed`, its link `Last night's run`; `Test cases by tab`, beside it
    `one dot is one case`;
  - labels: `A bug in the page`, `Fails everywhere`, `Comes and goes`, `Only WebKit`,
    `Only Chrome and WebKit`, `In 3 of 4 browsers`, `On 3 of 8 systems`, `Step failed`;
  - notes: `Fails in every browser`, `Fails on every system`,
    `Only WebKit, 3 of the last 14 nights`, `red since 3 Dec`;
  - a step entry: `"Run uv sync --locked" failed.` then, when the tests did not run,
    ` The tests did not run there.`;
  - not read: `Could not read which tests failed in WebKit.`,
    `The test cases could not be read.`;
  - steps: `Show the 3 steps`, `Show the 1 step`; the rest: `and 4 more`;
  - dots: `has a test`, `no test yet`, `failed last night`; numbers `have a test`,
    `have none yet`, `failed last night`; a row's count `10 of 14`;
  - headline: `2 test cases failed last night.`, `1 test case failed last night.`,
    `2 tests failed last night.`

## Review Focus

- A history line written before this change has no `tests` on its jobs: its legs are grey,
  not green, and "Comes and goes" does not count it.
- Kitden renames a test step: a green job without the step named in `TEST_STEPS` is "not
  known", not "none failed".
- A whole suite red (160 failed tests in each of four jobs): 50 kept per job, 10 entries shown,
  `more` says the rest, `desk.json` stays small.
- A case's title or step that holds `<img onerror=…>` or `[x](javascript:…)`: it stays text,
  and no `href` on the page comes from it.
- The document changes shape (a heading without its numbers line, a case without `**Test:**`):
  the index is "not read", the dots give way to one line, and failed tests still show by name.

---

### Task 1: read the failed tests from a log, and a job's state

**Files:**
- Create: `scripts/desk_tests.py`
- Create: `tests/test_desk_tests.py`
- Create: `tests/fixtures/desk_tests/{firefox-4-dec,chromium-1-dec,webkit-1-dec,install-firefox-1-dec,keyring-4-dec}.log`

The fixtures are real logs of Kitden's jobs 144796227615, 142941307340, 142941307303,
142941307226 and 144796227701:
`gh api --allow-escape-sequences repos/KonstantinStarovoytov/kitden/actions/jobs/<id>/logs`.
Keep the colour codes and the timestamps. Keep every `##[group]Run` line, the failed step's
part in full from "short test summary info" (or, where there is none, its last 20 lines) to
the `##[error]` line, and cut the rest of each step to its first five lines.

**Interfaces:**
- Produces, in `desk_tests.py`:
  - `TEST_STEPS = {"systems": "Run uv run pytest -q", "browser": "The browser tests",
    "engines": "The browser tests", "clients": "The contract tests"}`
  - `KINDS = {"systems": "unit", "browser": "page", "engines": "page", "clients": "clients"}`
  - `KNOWN, UNKNOWN, NOT_RUN = "known", "unknown", "not-run"`; `MAX_TESTS = 50`
  - `failed_tests(log: str) -> tuple[list[str], bool]`: the tests the failed step's part of
    the log names, in order, each once; and whether that part has pytest's totals line.
  - `needs_log(job: dict) -> bool`: a job of a part in `TEST_STEPS` whose conclusion is red
    (`desk_bench.RED`).
  - `job_tests(job: dict, log: str | None) -> dict | None`: `{"state": …, "failed": [...]}`;
    None for a part not in `TEST_STEPS`. `job` is GitHub's job (`name`, `conclusion`, `steps`).

The state, from the test step's own conclusion (`desk_bench._step_state(job, TEST_STEPS[part])`):

| The test step | The job | `log` | Result |
| --- | --- | --- | --- |
| green | green | any | known, `[]` |
| green | red | given | known, the tests the failed step's part names (the keyring steps run pytest too) |
| green | red | None | known, `[]` |
| red | red | given, with totals | known, the names |
| red | red | given, no totals | unknown |
| red | red | None | unknown |
| not there, skipped, cancelled | red | any | not-run |
| not there, skipped, cancelled | not red | any | unknown |

The failed step's part of a log: from the last `##[group]Run ` line before the first
`##[error]` line, to that line. A failed test step ends with `##[error]Process completed with
exit code 1.`; a step past its time limit ends with `##[error]The action '…' has timed out`
(both setup fixtures). A log with no `##[error]` line names no test. A name: a line that, after the timestamp and
with the colour codes removed (`desk_bench.ESCAPES`), starts with `FAILED ` or `ERROR `
followed by a path that matches the Global Constraints' pattern; a trailing `[…]` is dropped;
what follows " - " is dropped. The totals line: `N failed` or `N passed` or `N error`, then
` in ` and seconds.

- [ ] **Step 1: write the failing tests** in `tests/test_desk_tests.py`:

```python
def test_one_failed_test_is_read_with_its_totals():
    names, complete = failed_tests(log("firefox-4-dec"))
    assert names == ["tests/browser/test_one_state.py::test_the_library_line_follows_an_apply"]
    assert complete

def test_a_failure_and_an_error_in_one_job_are_both_read():
    names, _ = failed_tests(log("webkit-1-dec"))
    assert names == [
        "tests/browser/test_same_actions.py::"
        "test_with_a_project_picked_a_plugin_has_the_librarys_switches_on_context",
        "tests/browser/test_live_details.py::test_details_of_a_thing_that_is_gone_close"]

def test_a_setup_step_names_no_test():
    assert failed_tests(log("install-firefox-1-dec")) == ([], False)
```

  and, on logs built in the test: a log cut before the totals line gives `(names, False)`; a
  `FAILED` line in a "Tests set aside" part after a green test step is not read; a name with
  `[chromium]` loses it; `…py::TestLowerPlace::test_x` keeps its class; a `FAILED` line whose
  path does not match the pattern (`FAILED ../etc::x`, a path with a space) is dropped; 60
  names give 50. For `job_tests`: one test per row of the table above, plus
  `job_tests({"name": "use", …}, None) is None`, and the real pair
  `job_tests(job("engines (firefox)", "failure", steps=[install_failed]), log("install-firefox-1-dec"))
  == {"state": "not-run", "failed": []}`.
- [ ] **Step 2:** `uv run pytest -q tests/test_desk_tests.py` fails: no module `desk_tests`.
- [ ] **Step 3:** implement the three functions. Pure: no clock, file or network.
- [ ] **Step 4:** the same command passes; `uv run ruff check .` is clean.
- [ ] **Step 5:** commit: `Read the failed tests from a nightly job's log`.

### Task 2: keep each job's tests in the history

**Files:**
- Modify: `scripts/desk_bench.py` (`record`)
- Modify: `scripts/desk_gather.py` (`_read_run`, `_again`, `update_history`)
- Modify: `tests/test_desk_bench.py`, `tests/test_desk_gather.py`

**Interfaces:**
- Consumes: `desk_tests.needs_log`, `desk_tests.failed_tests`, `desk_tests.job_tests`.
- Produces:
  - `desk_bench.record(workflow, run, jobs, version, startup, unread=0, tries=0, tests=None)`:
    `tests` maps a job's name to its `job_tests` result; a job named there gets the key
    `"tests"`. A job not named gets no key.
  - In `history.json`, a job of `nightly.yml` in a `TEST_STEPS` part has `tests`.

Rules for `desk_gather`:
- Only for `nightly.yml`. Each job's log is read at most once, also when the job measures
  the start-up and is red.
- A needed log that cannot be read counts in `unread` exactly as a start-up log does, so the
  line is tried again for `LOG_TRIES` days; that job's `tests` is then `job_tests(job, None)`.
- `_again` gets one more reason: the run is one of the newest `desk_bench.NIGHTS` runs in the
  `nightly.yml` listing, its line has a red job of a `TEST_STEPS` part with no `tests` key.
  `update_history` passes what `_again` needs to know that. The daily limit `NEW_RUNS` stays.

- [ ] **Step 1: write the failing tests.** In `tests/test_desk_gather.py`, with `LogApi`:
  a nightly run whose `browser` job is red at "The browser tests" and whose log is the
  Chromium fixture gets `tests == {"state": "known", "failed": [<the test>]}`; a green
  `browser` job gets `{"state": "known", "failed": []}` and its log is not asked for
  (`f"repos/{REPO}/actions/jobs/702/logs" not in api.asked` stays true); a red job whose log
  cannot be read gives `unknown`, `unread_logs == 1`, and is read again the next day; a known
  line whose red `engines (webkit)` job has no `tests` is read again when its run is among the
  newest 14 and is left alone when it is the 15th; a `release.yml` line gets no `tests`. In
  `tests/test_desk_bench.py`: `record(..., tests={"browser": T})["jobs"]` carries `T` on
  `browser` only.
- [ ] **Step 2:** run both files; the new tests fail.
- [ ] **Step 3:** implement.
- [ ] **Step 4:** `uv run pytest -q tests/test_desk_gather.py tests/test_desk_bench.py` passes.
- [ ] **Step 5:** commit: `Keep each nightly job's failed tests in the history`.

### Task 3: the index of test cases

**Files:**
- Create: `scripts/desk_cases.py`
- Create: `tests/test_desk_cases.py`
- Create: `tests/fixtures/desk_cases/test-cases.md`

The fixture is cut from Kitden's document at commit `24e93c1`
(`git show origin/main:docs/test-cases.md` in a Kitden checkout): the head down to the first
`##`, the whole "Overview" tab, the whole "Catalog and sources" tab (its numbers line has no
"· M" part), the case `C66` under a "Context" heading with the numbers line changed to
"1 cases with a test · 0 with no test yet." so it agrees, and "By hand" with `H1`.

**Interfaces:**
- Produces: `desk_cases.index(text: str) -> dict | None`:

```python
{"tabs": [{"name": "Overview", "tested": 10, "none": 4}, ...],   # the document's order
 "cases": {"tests/browser/test_context_numbers.py::test_after_apply_the_overview_card_says_a_new_chat_shows_it":
           {"tab": "Overview", "feature": "Cards, worst first",
            "title": "After Apply the skill list card says the new limit and leaves Needs attention",
            "why": "A fixed limit would still be shown as a problem to a person.",
            "steps": [["Open Kitden; on the \"Skill list in Claude Code\" card click **Set to 1.1%**.", "—"], ...]}}}
```

Reading rules, from the spec's "The cases": `## By hand` ends the reading; a tab's numbers
line is "N cases with a test · M with no test yet." or "N cases with a test." (M is 0); a case
is `<summary>ID. Title</summary>`, the ID (`O1`) is not kept; `**Test:**` holds
`file.py::name` or `file.py::Class::name` in backticks and the key gets `tests/browser/`
before it; the `<br>` that ends `**Why:**` is dropped and its first letter is made capital; a
step row is `| n | step | expect |`; `**bold**` and backticks stay in the text as typed. The
bullets under the feature "No test yet" are counted, not kept. None when there is no tab, when
a tab has no numbers line, when a tab's cases with a test are not N or its bullets are not M,
or when a case under a tab has no `**Test:**`.

- [ ] **Step 1: write the failing tests:**

```python
def test_the_fixture_gives_three_tabs_with_the_documents_numbers():
    found = index(TEXT)
    assert found["tabs"] == [{"name": "Overview", "tested": 10, "none": 4},
                             {"name": "Catalog and sources", "tested": 5, "none": 0},
                             {"name": "Context", "tested": 1, "none": 0}]
    assert len(found["cases"]) == 16

def test_a_case_keeps_its_tab_feature_title_why_and_steps():
    case = index(TEXT)["cases"]["tests/browser/test_context_groups.py::"
                                "test_a_header_opens_its_group_with_the_mouse_and_the_keyboard"]
    assert (case["tab"], case["feature"]) == ("Context", "Groups and plugins")
    assert case["why"].startswith("A person could not fold a group") and "<br>" not in case["why"]
    assert case["steps"][5] == ["Press Tab", "Focus is on **Turn off superpowers**"]
```

  and: a why that starts lower-case gets a capital; a `**Test:**` with a class keeps it; no
  hand case is in `cases`; None for the text with one case deleted (numbers disagree), for a
  tab with its numbers line deleted, for a case with `**Test:**` deleted, for `""`.
- [ ] **Step 2:** `uv run pytest -q tests/test_desk_cases.py` fails: no module.
- [ ] **Step 3:** implement `index`. Pure. Regular expressions on lines; no Markdown library.
- [ ] **Step 4:** the command passes.
- [ ] **Step 5:** commit: `Read Kitden's test cases into an index`.

### Task 4: `bench.tests` and `bench.cases` in desk.json

**Files:**
- Modify: `scripts/desk_tests.py`, `scripts/desk_bench.py` (`bench`, the first lines' rule
  about texts), `scripts/desk_gather.py` (`read_bench`)
- Modify: `tests/test_desk_tests.py`, `tests/test_desk_bench.py`, `tests/test_desk_gather.py`

**Interfaces:**
- Consumes: the history's `tests` (Task 2), `desk_cases.index` (Task 3).
- Produces:
  - `desk_tests.tests(history: list[dict], cases: dict | None, now: datetime) -> dict | None`
  - `desk_tests.cases(index: dict | None, tests: dict | None, repo: str, sha: str | None) -> dict`
  - `desk_bench.bench(..., cases_text: str | None = None)` adds `"tests"` and `"cases"`.
  - `desk_gather.CASES = "https://raw.githubusercontent.com/{repo}/{sha}/docs/test-cases.md"`,
    read with `_read("test cases", …)` at the `sha` of the newest `nightly.yml` line.

`tests(...)` is None when the history has no `nightly.yml` line or the newest one is older
than `desk_bench.NIGHT_DAYS` (the rows are grey then). Otherwise:

```python
{"night": "2026-12-01", "run": "<the run's url>",
 "failed": [{"test": "tests/browser/test_codex_top_limit.py::test_one_window_…",
             "kind": "page",                      # KINDS of the job's part
             "case": {"tab", "feature", "title", "why", "steps"} | None,   # cut to the limits
             "legs": [{"label": "Chromium", "state": "red", "url": "<job url>"}, ...],
             "label": "everywhere" | "comes-and-goes" | "some",
             "nights": [{"night": "2026-11-30", "state": "green"}, ...],   # up to 14, oldest first
             "red_nights": 1, "since": None}],
 "steps": [{"leg": "Firefox", "step": "Install Firefox", "ran": False, "url": "<job url>"}],
 "unread": [{"leg": "WebKit", "url": "<job url>"}],
 "more": 0}
```

- Legs of a kind, in this order, one per job the newest line could have: page: `Chromium`
  (`browser`) then `desk_bench.ENGINES`; unit: `"{os} · {arch}, Python {py}"` over
  `desk_bench.SYSTEMS` and `PYTHONS`; clients: `desk_bench.CLIENT_SYSTEMS`. A leg is red when
  its job's `tests` is known and holds the test; green when known and not holding it; grey
  when the job is missing, has no `tests`, or its state is unknown or not-run.
- `label`: the spec's table. everywhere: every leg that is not grey is red and at least two
  are not grey. Else comes-and-goes: `nights` has a red night with a green night after it.
  Else some.
- `nights`: per `nightly.yml` line of the last 14, over the legs that are red now: red when
  the test failed in any of them, green when all of them are known without it, else grey.
  `red_nights` counts the red. `since`: the first night of the red run that ends last night,
  grey nights not breaking it (as `desk_bench._since`); None when that is last night itself.
- `steps`: each red job of the newest `nightly.yml` line with no failed test and a state that
  is not unknown, and each red job of the newest `latest-deps.yml` and `use.yml` lines when
  those are not older than `NIGHT_DAYS`. `leg` is the leg's label, or the row's name
  (`Newest dependencies`, `CPU and memory`). `step` is the job's `failed_step`. `ran`: True
  when the state is known, False when not-run, None for a job with no `tests`.
- `unread`: each red job whose state is unknown.
- Order of `failed`: everywhere, some, comes-and-goes; inside one label by `test`. `failed`,
  then `steps`, then `unread` are cut so that 10 entries are left in all; `more` is the number
  cut.
- A test of kind page takes its case from `cases["cases"]`; others have `case: None`.

`cases(...)`: `{"read": True, "url": "https://github.com/{repo}/blob/{sha}/docs/test-cases.md",
"tabs": [{"name", "tested", "none", "failed"}]}`, where `failed` counts the failed tests whose
case is in that tab (0 when `tests` is None). With no index: `{"read": False, "url": None,
"tabs": []}`.

`desk_bench.py`'s first lines now end: "Every text here is ours or a job's or step's name from
Kitden's own workflows, with one exception: a test's name, and a case's tab, feature, title,
why and steps from Kitden's `docs/test-cases.md` at the night's commit (desk_tests.py). They
are cut to a length there and the page puts them in as text."

- [ ] **Step 1: write the failing tests.** Build lines with `night_line` from
  `tests/test_desk_bench.py`, adding `tests` to jobs. In `tests/test_desk_tests.py`:

```python
def test_the_night_of_1_dec():
    # Chromium and WebKit each failed their own test; Firefox did not install; Chrome's log
    # was not read.
    found = tests([DEC_1], INDEX, NOW)
    by = {entry["test"].split("::")[1][:20]: entry for entry in found["failed"]}
    chromium = by["test_one_window_one_"]
    assert [(leg["label"], leg["state"]) for leg in chromium["legs"]] == [
        ("Chromium", "red"), ("Chrome", "grey"), ("Firefox", "grey"), ("WebKit", "green")]
    assert chromium["label"] == "some"
    assert found["steps"] == [{"leg": "Firefox", "step": "Install Firefox", "ran": False,
                               "url": JOB_URL.format(7, 12)}]
    assert found["unread"] == [{"leg": "Chrome", "url": JOB_URL.format(7, 11)}]
```

  and one test each for: red in all four legs → `everywhere`; red in two legs with two grey →
  `everywhere`; red in the only leg that is not grey → `some`; `g g r g r` over five nights →
  `comes-and-goes`, `red_nights == 2`, `since is None`; `r r r` → `since` is the first of
  them; an old line whose jobs have no `tests` is a grey night and never makes
  `comes-and-goes`; a red `systems` job at "Run node --test …" with a green test step →
  a step with `ran is True` and that leg green for a unit test failed elsewhere; a red
  `latest-deps.yml` job → a step with `leg == "Newest dependencies"`, `ran is None`; the same 50
  tests failed in each of the four browser jobs → `len(failed) == 10`, `more == 40`, and
  `len(json.dumps(found)) < 40_000`; a title of 500 characters is cut to 200 and 30 steps to
  20; a newest line two days old → None; `cases(INDEX, found, REPO, SHA)` gives the tab its
  `failed`, and `cases(None, found, REPO, SHA)["read"] is False`. In
  `tests/test_desk_gather.py`: `main` writes `bench.tests` and `bench.cases`; the document is
  asked for at the newest nightly line's `sha`; when that fetch fails `cases.read` is False and
  a failed page test still has its entry with `case: None`.
- [ ] **Step 2:** run the three files; the new tests fail.
- [ ] **Step 3:** implement.
- [ ] **Step 4:** `uv run pytest -q` passes in full.
- [ ] **Step 5:** commit: `Put last night's failed tests and the cases of each tab in desk.json`.

### Task 5: the words, in view.js

**Files:**
- Modify: `docs/desk/view.js`, `docs/desk/index.html` (only the `?v=`)
- Modify: `tests/test_desk_page.py`

**Interfaces:**
- Consumes: `bench.tests`, `bench.cases` (Task 4).
- Produces, in what `view(desk, now)` returns:
  - `failed`: null when `bench.tests` is not an object or has nothing to show, else
    `{run, entries, more}`. An entry:
    `{tone: 'bad'|'warn'|'plain'|'grey', label, where, title, why, legs: [{label, state, url}],
    note, nights, steps: [{step, expect}], show}`. `why`, `step` and `expect` are pieces from
    `marks`; `nights` is `strip(...)` or null; `show` is `Show the 3 steps` or ''.
  - `cases`: `{read, url, totals: {tested, none, failed}, tabs: [{name, dots, count, says}]}`;
    `dots` is a list of `'red' | 'green' | 'none'`, the red first, then green, then none.
  - `marks(text)`: pieces of a text with `**bold**` as `{b: '…'}` and backticks as `{code}`.
  - the row's `failed` list is gone from `bench(...)`; `since` and `means` stay.

Rules:
- A failed test's entry: `tone` and `label` from its label (everywhere: bad, `A bug in the
  page` for kind page, else `Fails everywhere`; comes-and-goes: warn; some: plain, with the
  words made from its red legs: one or two names, else `In 3 of 4 browsers` for page and
  `On 3 of 8 systems` for the rest, the second number being all its legs). `where` is the
  case's tab, or the test's file for a test with no case. `title` is the case's title, or the
  test's name without `test_`, with spaces for `_` and a capital. `note`: everywhere:
  `Fails in every browser` (page) or `Fails on every system`; comes-and-goes: the some-words
  then `, 3 of the last 14 nights`; some: ''. ` · red since 3 Dec` is added when `since` is
  set. `nights` only for comes-and-goes.
- A step entry: tone plain, label `Step failed`, `title` the leg, `why` the sentence from the
  Global Constraints, with `step` put through `line`. An unread entry: tone grey, no label,
  `title` the not-read sentence, a link to the job.
- Every `url` goes through `href`; every text through `line` (a why and a step keep their
  marks).
- The headline: when a platform row is red and `n` failed tests of kind page or unit are
  shown, `{state: 'red', text: '<n> test cases failed last night.'}` (`test case` for 1;
  `tests` and `test` when one of them has no case). Otherwise as today.
- `says`: on a night with failed tests, one sentence per label in the order everywhere,
  some, comes-and-goes, then today's stores sentence. `One is a bug in the page.` /
  `2 are bugs in the page.`; `One fails everywhere.` / `2 fail everywhere.`;
  `One fails only in WebKit.` (one red leg) else `One fails only in some places.` /
  `2 fail only in some places.`; `One comes and goes.` / `2 come and go.`
- `cases`: `count` is `10 of 14`; `says` is `10 of 14 cases have a test` with
  `, 1 failed last night` when so; `totals.failed` is the sum of the tabs'.
- The file's first comment says which texts now come from Kitden's document, as text.

- [ ] **Step 1: write the failing tests** in `tests/test_desk_page.py`, on a desk built with
  `desk_tests.tests` and `desk_tests.cases` from Task 4's lines: the headline and `says` for
  one everywhere page case and one comes-and-goes case
  (`"2 test cases failed last night."`, `"One is a bug in the page. One comes and goes."`);
  the entry of each tone with the exact label and note from the Global Constraints; a unit
  test with no case has `where == "tests/unit/test_x.py"` and a title in words; a step entry
  with `ran` False ends with `The tests did not run there.` and with `ran` True or null does
  not; `failed is None` when nothing failed; `cases.read` False gives no tabs;
  `marks("Click **Apply** in `tray`")` is `["Click ", {"b": "Apply"}, " in ", {"code": "tray"}]`;
  a title `<img src=x onerror=alert(1)>` and a step `[x](javascript:alert(1))` come back as
  the same characters, and `hrefs(view)` holds only addresses that match `ALLOWED`; a job
  `url` that is not on github.com gives `url: null`. Teach the test's `pieces()` the `{b}`
  piece. Change the test at line 147 that reads `arm["failed"]`: the row has no `failed`.
- [ ] **Step 2:** `uv run pytest -q tests/test_desk_page.py` fails on the new tests.
- [ ] **Step 3:** implement in `view.js`; set the new `?v=` in `index.html`.
- [ ] **Step 4:** the command passes.
- [ ] **Step 5:** commit: `Say which tests failed and how each tab is covered`.

### Task 6: the two panels on the page

**Files:**
- Modify: `docs/desk/index.html`
- Modify: `tests/test_desk_page.py` (only if a test of the page's text needs it)

**Interfaces:**
- Consumes: `view.failed`, `view.cases`, the `{b}` piece (Task 5).

What to draw, in the page's own look (its CSS variables, `panel`, `sock`, `make`, `put`):
- `put` learns `{b}`: a `<b>` element with the text.
- What failed: a `<section>` put before `#release` (`main.insertBefore`), its panel's border
  mixed with `--lamp-bad` as `.release.failed` is. One block per entry, a line between them:
  the label as a tag (`bad`: `--lamp-bad` on a soft red; `warn`: `--lamp-warn` on
  `--lamp-warn-soft`; plain and grey: the `.tag` of today) and `where` in `.quiet`; the title
  at 16 px, weight 600; `why`; the legs as sockets with their names (a red leg's name in
  `--lamp-bad`, weight 600; a leg with a `url` is a link) and `note` in `.quiet`, with the
  `.strip` when `nights` is set; then `<details>` with `show` as its `<summary>` and the steps
  as a table with the columns `#`, `Step`, `Expect` inside an `overflow-x: auto` box. After
  the entries, `and N more` as a link to the run when `more` is not 0.
- A red socket in What failed and a red dot are squares (`border-radius: 2px`), so red
  differs from green by shape too.
- Test cases by tab: a `<section>` right after the Nightly section. The bar: the title and
  `one dot is one case`. Then the three numbers at 26 px (the third, in `--lamp-bad`, only
  when it is not 0), the legend, and one row per tab: the name, the dots (11 px circles, 4 px
  apart, wrapping; `none` is a dashed ring), the count. The dots of a row are one
  `role="img"` with `says` as its label. When `read` is false: the bar and the not-read
  sentence only.
- A red Nightly row keeps `since` and `means` under it and no longer draws the list of jobs.
- Narrow screens: a tab's row stacks (name, then dots, then count) under 860 px, as `.row`
  does.

- [ ] **Step 1:** draw both panels and the CSS.
- [ ] **Step 2:** `uv run pytest -q tests/test_desk_page.py` passes (the page still "reads
  only", every text goes in as text, the CSP line is the same).
- [ ] **Step 3: look at it.** Serve `docs/desk` (`python3 -m http.server -d docs/desk 8765`),
  open the page, and in the console call `renderDesk(desk)` with a `desk.json` made by
  running `desk_tests.tests` on Task 4's 1 Dec lines plus one everywhere case and one
  comes-and-goes case. Check in light and dark (`?theme=dark`) and at 375 px: the three
  tones, the open steps, the dots with red squares first, a night with nothing failed (no
  What failed panel), and `cases.read` false.
- [ ] **Step 4:** commit: `Draw What failed and Test cases by tab on the desk`.

### Task 7: say it in the docs

**Files:**
- Modify: `docs/owner.md` (the first paragraph's list of what the page shows; the row
  "A nightly test job is red"), `docs/agents.md` ("The desk page": two bullets, and the
  paragraph on `history.json`: the logs of red test jobs are read too, and names of tests are
  kept from them)

- [ ] **Step 1:** write both, in the simple English of those files. `owner.md`'s row gains:
  look at What failed first; "A bug in the page" needs a fix, "Comes and goes" is a test to
  steady or set aside, "Step failed" with "The tests did not run there." is a job to run
  again.
- [ ] **Step 2:** the three checks from the Global Constraints pass.
- [ ] **Step 3:** commit: `Docs: what the desk's two new panels mean`.

## After the last task

On the first days after the merge, look at the real page once a day: the history fills with
the last 14 nights' red jobs, at most 20 runs a day. Then check one real red night against
its log by hand.
