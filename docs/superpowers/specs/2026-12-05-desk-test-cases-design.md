# Failed tests and test cases on the desk

## Why

When a nightly test job is red, the desk names the job and the step: "engines (firefox): The
browser tests". The owner then opens the run and reads the log to learn three things:

- which test failed;
- whether one test failed or the whole platform did not start;
- what a person who uses Kitden loses.

Since 4 Dec 2026 Kitden's `docs/test-cases.md` answers the third question: every browser test
is a case with a tab, a line on why it matters, and its steps. The desk does not use it yet.

Real nights show that the answer is in the logs already:

| Night | Job | Failed step | What the log says |
| --- | --- | --- | --- |
| 4 Dec | `engines (firefox)` | The browser tests | one test failed, 163 passed |
| 4 Dec | `systems (ubuntu-latest, 3.13)` | A keyring on the session bus (Ubuntu) | setup, no test ran |
| 1 Dec | `browser` | The browser tests | one test failed, 158 passed |
| 1 Dec | `engines (webkit)` | The browser tests | another test failed, one more had an error |
| 1 Dec | `engines (firefox)` | Install Firefox | setup, no test ran |

## What the owner sees

The owner approved a mock-up of the page on 5 Dec 2026. Two panels are new.

**What failed**, right under the headline, only when last night has something red:

```
What failed                                                  Last night's run

[A bug in the page]  Overview
After Apply the skill list card says the new limit and leaves Needs attention
A fixed limit would still be shown as a problem to a person.
■ Chromium  ■ Chrome  ■ Firefox  ■ WebKit      Fails in every browser
▸ Show the 3 steps

[Comes and goes]  Context
A group header opens and closes its group with the mouse and the keyboard
A person could not fold a group, or a keyboard user could not reach the plugin's switch.
● Chromium  ● Chrome  ● Firefox  ■ WebKit      Only WebKit, 3 of the last 14 nights  ▮▮▮▮
▸ Show the 6 steps

[Step failed]  Linux · arm64, Python 3.13
"Run uv sync --locked" failed. The tests did not run there.
```

- One entry per failed test, however many jobs it failed in.
- A label in plain words, set by rules (below). No case numbers on the page.
- For a case: its tab, its title, its "Why" line, and its steps, closed until asked for.
- For a test that is not a case (a unit or contract test): its name as words, and its file.
- A red job whose failed step names no test is one entry, "Step failed", with the step's
  name. It adds "The tests did not run there." when they did not. The mock-up called this
  entry "Not a test"; that is wrong when the step is Kitden's Node tests or its start-up
  measure.

**Test cases by tab**, after the Nightly panel, always:

```
Test cases by tab                                      one dot is one case
161 have a test    30 have none yet    2 failed last night
● has a test   ◌ no test yet   ■ failed last night

Overview       ■●●●●●●●●●◌◌◌◌                                  10 of 14
Context        ■●●●●●●●●●●●●●●●●●●●●●●●●●●●●●●●●●●●●●●●●●●●…◌◌  76 of 78
Gateway        ●●●●●●●●●●●◌◌◌◌◌◌◌◌                             11 of 19
```

The headline says the number when tests failed in a row that blocks a release: "2 test cases
failed last night." (or "2 tests failed last night." when one of them is not a case). The
line under it sums the labels: "One is a bug in the page. One comes and goes." That line
stands before today's sentence about the stores, in the same paragraph. On a night with more
failures than the panel shows, the line does not sum the labels: the headline's number, counted
before the cut, says it. When a browser's or a system's tests are not known, or a job's list
was cut at 50, the number is a lower bound and the headline says so: "At least 3 tests failed
last night.", and "and at least 41 more" under the entries. The headline's colour follows the
same rules as today.

The Nightly rows keep their names, cells, strips and Run links. A red row no longer lists
"job: step" under it: What failed says it.

## Goals

- The owner learns which test failed and what it means without opening a log.
- One failed test, a whole platform that did not start, and a test that fails by chance look
  different at a glance.
- The owner sees how much of each tab has a test.

## Not in this change

- The versions of Claude Code and Codex in the clients row.
- The hand cases (H1 to H8) in the release strip.
- The failed tests in the `ci-failure` issue.
- Which step of a case failed: a test's name does not say it.
- Any change in Kitden.

## Must not happen

- A failed test shown as passed, or a job whose log was not read shown as "no test failed".
  What was not read is grey, as everywhere on the desk.
- A text from Kitden's files put on the page as HTML, or used to build a link.
- A model writing or choosing any word on the page.

## Where the data comes from

No new source of access: the desk already reads Kitden's job logs for the start-up times
(`desk_gather._read_run`) and Kitden's files at a commit (`PYPROJECT`).

### The failed tests: the job's log

For each run of `nightly.yml` the desk reads into `history.json`, it now also reads the log
of every red job of these parts:

| Part | Its legs, as the page names them | Kind |
| --- | --- | --- |
| `browser` | Chromium | page |
| `engines (chrome)`, `(firefox)`, `(webkit)` | Chrome, Firefox, WebKit | page |
| `systems (<runner>, <python>)` | "macOS · arm64, Python 3.13" and so on, 8 legs | unit |
| `clients (<runner>)` | macOS, Linux | clients |

In the log pytest prints one line per failed test and one line of totals (read from the logs
of 1 and 4 Dec):

```
FAILED tests/browser/test_one_state.py::test_the_library_line_follows_an_apply - AssertionError: …
ERROR tests/browser/test_live_details.py::test_details_of_a_thing_that_is_gone_close - Failed: …
1 failed, 158 passed, 3221 deselected, 1 error in 538.40s (0:08:58)
```

Each part has one step that runs its tests: `Run uv run pytest -q` in `systems`, `The browser
tests` in `browser` and `engines`, `The contract tests` in `clients`. What the desk knows
about a job's tests comes from that step's conclusion, which GitHub gives with the job:

| The job and its test step | The job's tests |
| --- | --- |
| the job is green and the step passed | known, none failed |
| the job is red and the step failed, or was stopped by the job's time limit or a cancel | read from the log: known when pytest's totals count as many failures and errors as the names read; else not known |
| the job is red and the step passed | read from the log too, since a later step can run pytest (the keyring steps of `systems`): known, none failed, when the step that failed printed nothing of pytest; known with its names when its totals agree; else not known |
| the job is red and the step was skipped: a step before it failed | did not run; no log is read |
| no step of that name, in a green or a red job | not known |
| the log is needed and cannot be read | not known |

"Not known" is never good news: such a job's place is grey for every test, and the page says
"Could not read which tests failed in WebKit." A collection error is one such case: pytest
counts it in the totals and names no test.

- Only the failed step's part of the log is read. Kitden's "Tests set aside" step prints the
  same lines and never turns the job red.
- A `FAILED` or `ERROR` line there that names `tests/…::…` is one failed test, whatever step
  printed it: the keyring steps of `systems` also run pytest. A `[…]` at the end of the name
  (a parameter) is dropped. Nothing after " - " is kept.
- When that part names no test, the job gives a "Step failed" entry with the step's name, as
  GitHub gives it.
- A log that cannot be read is tried again on later days, as the start-up logs are
  (`unread_logs`, `LOG_TRIES`).

Each job of a history line gets `tests`: one of the three states (known, not known, did not
run) and, when known, the failed tests (`tests/…::name`, at most 50). When more than 50
failed, the job's `tests` says the list was cut: a test that is not in a cut list is grey in
that place, not green. A green job needs no log.

The red jobs of `latest-deps.yml` ("Newest dependencies") and `use.yml` ("CPU and memory") give
a "Step failed" entry from the step's name. Their logs are not read.

On the first day the lines already in `history.json` have no `tests`. The desk reads the
last 14 nights again, the green ones too, within the daily limit (`NEW_RUNS`) and after the
new runs, so "Comes and goes" and "red since" have their history from the start: a green
night that stayed grey would hide that a test passed in between. A line read again for this
keeps its start-up times, so a green night costs one call and no log. `_again` in
`desk_gather.py` needs this as a new reason to read a line again. GitHub keeps logs for 90
days.

### The cases: `docs/test-cases.md` in Kitden

Read once a day from raw.githubusercontent.com at the commit of the newest nightly run. A new
pure module turns its text into an index:

- `## <Tab>` starts a tab; `## By hand` and what follows is not read.
- "N cases with a test · M with no test yet." under the heading gives the tab's two numbers.
  A tab where every case has a test says only "N cases with a test." and has no "No test
  yet" feature: M is 0.
- `<summary><b>Feature</b> · N</summary>` is a feature; the feature "No test yet" holds one
  bullet per case without a test.
- `<summary>O1. Title</summary>` is a case, with `**Why:**`, `**Test:**` and a table of steps.
  `**Test:**` holds, in backticks, a file name with no folder, sometimes a class, and the
  test's name: `test_limit_line.py::TestLowerPlace::test_…`. The desk puts `tests/browser/`
  before it to match the log's line.
- The `<br>` that ends a `**Why:**` line is dropped, and the line starts with a capital.

The index must agree with the document: in each tab the cases found with a test equal N and
the bullets equal M. If one tab does not agree, or the file cannot be read, the whole index is
"not read". The same holds for a case with no `**Why:**`, no `**Test:**` or no steps, a case
outside a feature, a test named by two cases, and a numbered step row that is not exactly a
step and an expect. Kitden's own test (`tests/unit/test_test_cases_doc.py`) already keeps the cases
and the browser tests one to one.

A failed test of kind page is matched to its case by file name and test name. A page test
with no case, and every unit or contract test, is shown by its name.

## The labels

For one failed test, its legs are those of its kind. A leg is red when the test failed there,
green when that job's tests are known and the test is not among the failed, grey when they
are not known or did not run.

| Label | Rule | Words |
| --- | --- | --- |
| everywhere | red in every leg that is not grey, and at least two legs are not grey | page: "A bug in the page" · else: "Fails everywhere" |
| comes and goes | not everywhere; over the legs where it is red now, the last 14 nights have a red night with a green night after it | "Comes and goes" |
| some | the rest | "Only WebKit", "Only Chrome and WebKit", then "In 3 of 4 browsers", "On 3 of 8 systems" |

The nights of a test are counted over the legs where it is red now: a night is red when it
failed in any of them, green when all of them are known without it, else grey. The label is
read from this one strip, the same strip the page draws, so the label and the strip agree.

"Only" and "every" are said only when every leg of the test was read. With a grey leg the
words claim less: "In WebKit" and "In Chrome and WebKit" for "Only …"; "On 2 of 8 systems"
for "Fails everywhere"; "Fails in every browser that was read" and "Fails on every system
that was read" in the quiet line. "A bug in the page" stays: two browsers that were read and
both failed are enough for it.

"Comes and goes" claims no cause. A fix that broke again reads the same, and that is true to
the words.

Beside the legs one quiet line: "Fails in every browser", "Only WebKit, 3 of the last 14
nights" with the test's own 14 nights as a strip, and "red since 3 Dec" when it has been red
for more than one night in a row.

Order: everywhere, some, comes and goes, then the "Step failed" entries. At most 10 entries;
after them "and N more" links to the run.

"Last night" is the newest `nightly.yml` run, by the same rule as the rows: when it is older
than a day, nothing is shown as failed and the page says the night was not read.

## desk.json

`bench` gets two keys, both built in `desk_tests.py` from the history and the index, with no
network and no clock (`desk_gather.py` passes them to `desk_bench.bench`; `desk_bench.py` does
not import `desk_tests.py`, which uses its constants):

- `tests`: `night`, `run`, `failed` (per test: `test`, `kind`, `case` or null, `legs`, `label`,
  `nights`, `red_nights`, `since`), `steps` (the "Step failed" entries: `leg`, `step`, whether
  the tests ran, `url`), `more`, and `unread` (red jobs whose tests are not known). The lists
are cut to 10 entries in all, so two numbers are counted before the cut: `count` (the failed
tests of kind page or unit, and those of them with a case) for the headline, and `tabs` (the
failed cases of each tab) for the dots. `count.least` is true when the number is a lower bound.
- `cases`: `read`, `tabs` (`name`, `tested`, `none`, `failed`), and the address of the
  document at that commit.

A failed case carries its `tab`, `title`, `why` and `steps` (pairs of step and expect), so
the page needs no second read. Only failed cases carry text; the dots need numbers only.

## The page

- `view.js` turns the two keys into what `index.html` draws; all words are in `view.js`, as
  today.
- What failed sits between the headline and the release strip. It is absent when `failed`,
  `steps` and `unread` are empty.
- An `unread` job is a grey entry: "Could not read which tests failed in WebKit." with a link
  to the job.
- Test cases by tab sits after Nightly. When the index is not read: one quiet line, "The test
  cases could not be read.", and no dots.
- The steps open with `<details>`, built by `make`, closed by default.
- A failed case's dot is first in its row and is a square, so it differs by shape and not
  only by colour.
- `docs/owner.md` and `docs/agents.md` say what the two panels mean.

## Limits

- The red dots and the third number of Test cases by tab count the failed cases that were
  read. On a night when a browser was not read they can be too few; What failed says which
  browser was not read.
- A later pytest step that is cut off before pytest prints its summary (the keyring step of
  `systems` at the job's time limit) leaves no summary line; the job then reads "Step failed"
  and its tests as known. Kitden's nights have not had this case.

- pytest's summary does not name skipped tests. Two cases are skipped where the browser has
  no view transitions; there the leg counts as green. Such a case failing in every browser
  that runs it reads "In 3 of 4 browsers", not "A bug in the page".
- A night whose run was started again shows the newest attempt only, as the rows do. A test
  that failed and then passed on a re-run leaves no red night.

## Safety

Today `desk_bench.py` says: "titles written by a person or a model never reach this file".
This change makes one exception, and the file's first lines must say it: a case's tab, title,
why and steps, and a test's name, from Kitden's `main` at the night's commit. Pull requests
from other people land there after the owner merges them.

- The page puts them in as text nodes, as it does everything. `**bold**` and backticks become
  `<b>` and `<code>` elements made by `make`; every other mark stays as typed.
- No link is built from these texts. Links go to the run, the job, and the document at the
  commit, all made from the repository's name and values GitHub gave.
- Lengths are cut in `desk_tests.py`: a title 200 characters, a why 300, a step or expect
  400, 20 steps, a test's name 200.
- A test's path is kept only when it matches `tests/[\w/.-]+::[\w:]+`. `history.json` is a
  file on a branch: a job whose `tests` there has another shape or another kind of name is
  read as "not known".
- The CSP does not change.

## Tests

- The log reader: the saved parts of the three real logs above (one failed; failed and error
  in one job; a job red at a setup step), a log with no totals line, a log with "Tests set
  aside" lines after a green test step, a name with a parameter, a name with a class.
- The three states: a job red at a step before its tests, one red at a step after them, one
  red at the test step.
- The index: a saved copy of a part of the real document with a tab of each form ("· M with
  no test yet" and without it); a tab whose numbers do not agree; a document without the
  headings.
- The labels: every row of the table, a grey leg, one leg only. The night of 1 Dec as a whole:
  Chromium and WebKit each with their own failed test, Firefox not run.
- `view.js` in Node, as `tests/test_desk_page.py` does today: failed cases, a failed test with
  no case, a "Step failed" entry of each kind, an unread job, nothing failed, the index not
  read.

## Approaches

1. **Read the job's log (chosen).** The desk already reads logs for the start-up times, with
   the same retry. Nothing changes in Kitden, and the last 14 nights can be read back on the
   first day. It depends on pytest's summary lines, which are stable; the totals line says
   when a list is complete. It does not give the tests that passed or were skipped: a leg is
   green by "the list is complete and the test is not in it".
2. **A JUnit file from Kitden's nightly.** Each job would upload its results, the desk would
   download and unpack them. It gives every test's outcome and time. It needs a change in
   Kitden's workflow, zip and XML handling on the desk, and gives no history before the day
   it ships. Worth it only when the desk needs times or skipped tests.
3. **Kitden writes its own results file to a branch**, as `use.yml` does with `chart.json`. The
   nightly would need write permission and one more script in Kitden.

In chat on 5 Dec I first named the second approach. Reading `desk_gather.py` and the real
logs showed the first gives the same page with less to build and to keep.

## Left to the builder

- The names of the new module and functions, and how the log is cut to the failed step (the
  logs have `##[group]Run <command>` before each step and a `##[error]` line after the failed
  one: "Process completed with exit code 1." or "The action '…' has timed out").
- The exact words of the line under the headline, from the examples above.
- The page's CSS for the dots and the entries, in the look the page has.

## Later

Each its own change: client versions in the clients row; hand cases in the release strip
(release prep must first write them into the pull request); the failed tests in the
`ci-failure` issue.
