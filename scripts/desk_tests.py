"""The failed tests of a nightly job, read from its log, and last night's failed tests as the
desk shows them. No model, no network.

Pure: the caller (desk_gather.py) reads the log, the history and the test-case document and
passes them; nothing here reads the clock, a file or the network. A fact that was not read is
never good news: a job whose tests could not be read is "unknown", not "known" with no failures,
and its leg is grey.

- `failed_tests` reads the test names pytest printed in the summary of the failed step.
- `needs_log` says whether a job is one whose log the caller should fetch.
- `job_tests` gives a job's state and the tests that failed (at most MAX_TESTS, with `cut`
  when there were more), and `at`: where each stopped, as pytest's report of it says (`_where`):
  - a green job whose test step is green: "known", none failed;
  - a red job whose test step was skipped: "not-run" (a setup step failed), and no log;
  - a job that failed or was cancelled, or whose test step failed, with that step there and
    not skipped: from the log, "known" only when pytest's totals line counts as many failures
    and errors as the summary names, else "unknown";
  - but a red job whose test step is green, with its log read, and whose failed step printed
    nothing of pytest (no summary line, no totals): "known", none failed, as that step ran no
    tests (a node or start-up step);
  - any other job, and one with no step of that name: "unknown".
- `tests` gives desk.json's `bench.tests`: each test that failed last night, with its legs (in
  each red one, the step of its case and the line of its file where it stopped), its label, its
  last nights and its case; the red jobs whose failed step names no test; and the
  red jobs whose tests could not be read, ten entries in all. The counts the page states (page
  and unit tests failed, those with a case, and per tab) are over every failed test; they are
  only the least when a page or unit job of the night was not read or its list was cut.
- `cases` gives desk.json's `bench.cases`: each tab's numbers and the tests that failed in it,
  and its dots: one per case, in the document's order, red when its test failed last night
  (`failed_cases`).
- `book` gives cases.json: each tab's cases with their texts, and its "No test yet" lines.

Every name here has passed the pattern TEST: a log's text is never shown as it is. The text a
test expected is read from the log only to find its case's step: it is kept in the history,
never in desk.json. A case's
texts come from Kitden's docs/test-cases.md and are cut to the lengths below; in cases.json a cut
text ends with "…".
"""

import json
import re
from collections.abc import Collection
from datetime import UTC, datetime

import desk_bench

# The step of each nightly job that runs the tests, and how the page names what it runs.
TEST_STEPS = {
    "systems": "Run uv run pytest -q",
    "browser": "The browser tests",
    "engines": "The browser tests",
    "clients": "The contract tests",
}
KINDS = {"systems": "unit", "browser": "page", "engines": "page", "clients": "clients"}
KNOWN, UNKNOWN, NOT_RUN = "known", "unknown", "not-run"
MAX_TESTS = 50  # names kept per job

TEST = re.compile(r"tests/[\w/.-]+::[\w:]+")  # used with fullmatch
NAMED = re.compile(r"^\S+ (?:FAILED|ERROR) (.+)$")  # a summary line, after the timestamp
BRACKETS = re.compile(r"\[[^\]]*\]$")  # the parameters: "[chromium]"
# pytest's last line: "1 failed, 158 passed, 3221 deselected in 350.97s (0:05:50)"
TOTALS = re.compile(r"^\S+ (?:=+ )?(?=[\d, a-z]*\b(?:failed|passed|errors?)\b)"
                    r"(?:\d+ [a-z]+(?:, )?)+ in \d+(?:\.\d+)?s\b")
# The numbers of the totals line that have a summary line each: "1 failed", "2 errors".
SUMMED = re.compile(r"\b(\d+) (?:failed|errors?)\b")


def _failed_part(lines: list[str]) -> list[str]:
    """The lines of the failed step: from the last "Run" group before the first ##[error] line,
    up to it. A log with no ##[error] line has none."""
    error = next((i for i, line in enumerate(lines) if "##[error]" in line), None)
    if error is None:
        return []
    start = max((i for i in range(error) if "##[group]Run " in lines[i]), default=0)
    return lines[start:error]


def _name(line: str) -> str | None:
    found = NAMED.match(line)
    if not found:
        return None
    name = found.group(1).split(" - ", 1)[0].strip()
    name = BRACKETS.sub("", name)
    return name if TEST.fullmatch(name) else None


def failed_tests(log: str) -> tuple[list[str], bool]:
    """The tests the failed step's part of the log names, in order, each once; and whether that
    part is complete: it has pytest's totals line, and the failures and errors the totals count
    are as many as the summary lines that name a test. A setup step that failed or timed out
    names no test and has no totals; a file pytest could not collect is an error with no test's
    name, so a part with one is not complete."""
    lines = desk_bench.ESCAPES.sub("", log).split("\n")
    names: list[str] = []
    named = counted = 0
    totals = False
    for line in _failed_part(lines):
        name = _name(line)
        if name is not None:
            named += 1  # a test that fails and then errors at teardown has two lines, as in totals
            if name not in names:
                names.append(name)
        elif (found := TOTALS.match(line)):
            totals = True
            counted += sum(int(n) for n in SUMMED.findall(found.group(0)))
    return names, totals and counted == named


# Where a failed test stopped, from pytest's report of it in the failed step's part of the log.
# A report starts with "____ test_name ____"; a setup or teardown error starts with "ERROR at"
# and is no step of the test. Its place is the last line of the test's own file in the
# traceback, and the text a Playwright `expect` wanted, when it wanted one: kept only to find the
# case's step whose Expect says it, never shown.
REPORT = re.compile(r"^\S+ _{3,} (.+?) _{3,}$")
PLACE = re.compile(r"^\S+ (tests/[\w/.-]+\.py):(\d+): ")
WANTED = re.compile(r"^\S+ E\s+AssertionError: Locator expected to (?:contain|have) text '(.*)'$")
EXPECT_CUT = 200


def _where(log: str, names: list[str]) -> dict[str, dict]:
    """{test: {"line", "expect"}} for each test of `names` whose report gives a place in its own
    file or a text it expected; either may be None."""
    by_key = {name.split("::", 1)[1]: name for name in names}
    found: dict[str, dict] = {}
    test = None
    for line in _failed_part(desk_bench.ESCAPES.sub("", log).split("\n")):
        if (report := REPORT.match(line)):
            test = by_key.get(BRACKETS.sub("", report.group(1)).replace(".", "::"))
            if test is not None:
                found[test] = {"line": None, "expect": None}
            continue
        if test is None:
            continue
        if (place := PLACE.match(line)) and place.group(1) == test.split("::", 1)[0]:
            found[test]["line"] = int(place.group(2))
        elif (wanted := WANTED.match(line)) and found[test]["expect"] is None:
            found[test]["expect"] = wanted.group(1)[:EXPECT_CUT]
    return {test: at for test, at in found.items() if at["line"] or at["expect"]}


def _pytest_printed(log: str) -> bool:
    """Whether the failed step's part of the log has a pytest summary line or totals line."""
    lines = desk_bench.ESCAPES.sub("", log).split("\n")
    return any(NAMED.match(line) or TOTALS.match(line) for line in _failed_part(lines))


def _test_step(job: dict, part: str) -> dict | None:
    return next((s for s in job.get("steps") or []
                 if isinstance(s, dict) and s.get("name") == TEST_STEPS[part]), None)


def _from_log(job: dict, step: dict | None) -> bool:
    """Whether the job's tests are read from its log: its test step is there and was not
    skipped, and the job failed or was cancelled (a step cut short ran some tests), or the step
    itself failed."""
    if step is None or step.get("conclusion") == "skipped":
        return False
    return (desk_bench.state(job.get("conclusion")) == "red"
            or job.get("conclusion") == "cancelled"
            or desk_bench.state(step.get("conclusion")) == "red")


def needs_log(job: dict) -> bool:
    """Whether the job's tests are read from its log, so the caller should fetch it."""
    part = desk_bench.job_parts(job.get("name", ""))[0]
    return part in TEST_STEPS and _from_log(job, _test_step(job, part))


def job_tests(job: dict, log: str | None) -> dict | None:
    """{"state", "failed"} for a job of a part in TEST_STEPS, else None; with "cut": True when
    more than MAX_TESTS failed. `job` is GitHub's job and `log` its log, or None when it was not
    read. The states are in this module's first lines."""
    part = desk_bench.job_parts(job.get("name", ""))[0]
    if part not in TEST_STEPS:
        return None
    step = _test_step(job, part)
    if _from_log(job, step):
        if log is not None and step.get("conclusion") == "success" and not _pytest_printed(log):
            return {"state": KNOWN, "failed": []}  # the tests passed; the failed step ran none
        names, complete = failed_tests(log) if log is not None else ([], False)
        if not complete:
            return {"state": UNKNOWN, "failed": []}
        at = _where(log, names[:MAX_TESTS])
        return {"state": KNOWN, "failed": names[:MAX_TESTS],
                **({"cut": True} if len(names) > MAX_TESTS else {}),
                **({"at": at} if at else {})}
    red = desk_bench.state(job.get("conclusion")) == "red"
    if step is not None and step.get("conclusion") == "skipped" and red:
        return {"state": NOT_RUN, "failed": []}
    if step is not None and desk_bench.state(job.get("conclusion")) == "green" \
            and desk_bench.state(step.get("conclusion")) == "green":
        return {"state": KNOWN, "failed": []}
    return {"state": UNKNOWN, "failed": []}


# --- Last night's failed tests ---

# The longest texts kept from Kitden's test-case document and its logs.
NAME_CUT = 200  # a test's name, a tab's and a feature's
TITLE_CUT = 200
WHY_CUT = 300
STEP_CUT = 400  # a step, and what it should show
STEPS_CUT = 20  # steps kept per case
# cases.json's own room: a step and what it should show, and a "No test yet" line. Kitden's longest
# were 449 and 215 characters on 2026-12-06; MAX_BOOK bounds the file.
BOOK_STEP_CUT = 1000
BOOK_LINE_CUT = 400
MARK = "…"  # ends a text of cases.json that was cut
LINK = re.compile(r"\[([^\]]+)\]\([^)\s]*\)")  # a markdown link: its text is kept
MAX_ENTRIES = 10  # failed tests, failed steps and unread jobs together
CASES_URL = "https://github.com/{repo}/blob/{sha}/docs/test-cases.md"
FILE_URL = "https://github.com/{repo}/blob/{sha}/{file}"
FULL_COMMIT = re.compile(r"[0-9a-f]{40}")  # used with fullmatch
MAX_BOOK = 2_000_000  # characters of cases.json; the page must not load a file of any size
EVERYWHERE, SOME, COMES_AND_GOES = "everywhere", "some", "comes-and-goes"
ORDER = (EVERYWHERE, SOME, COMES_AND_GOES)
# The legs of each kind, in the page's order: how the page names each, and its job.
LEGS = {
    "page": [("Chromium", desk_bench._is("browser")),
             *((label, desk_bench._is("engines", leg)) for leg, label in desk_bench.ENGINES)],
    "unit": [(f"{os_name} · {arch}, Python {py}", desk_bench._is("systems", runner, py))
             for runner, os_name, arch in desk_bench.SYSTEMS for py in desk_bench.PYTHONS],
    "clients": [(os_name, desk_bench._is("clients", runner))
                for runner, os_name in desk_bench.CLIENT_SYSTEMS],
}
# The other nightly workflows: a red job of their row is a failed step, named by the row.
STEP_ROWS = (("latest-deps.yml", "Newest dependencies", desk_bench._is("test")),
             ("use.yml", "CPU and memory", desk_bench._is("use")))


def _cut(text, length: int):
    """The text, cut to `length` characters; None when it is not a text."""
    return text[:length] if isinstance(text, str) else None


def _cut_marked(text: str, length: int) -> str:
    """The text, at most `length` characters; when it was cut, its last character is MARK."""
    return text if len(text) <= length else text[:length - 1] + MARK


def _read_tests(job: dict) -> dict | None:
    """A job's tests from the history; None when it has none. The history is a file on a
    branch: tests of another shape, or a name that is not a test's path, read as unknown."""
    if "tests" not in job:
        return None
    found = job["tests"]
    if isinstance(found, dict) and found.get("state") in (KNOWN, UNKNOWN, NOT_RUN) \
            and isinstance(found.get("cut", False), bool) \
            and isinstance(found.get("failed"), list) \
            and all(isinstance(name, str) and TEST.fullmatch(name) for name in found["failed"]):
        return found
    return {"state": UNKNOWN, "failed": []}


def _leg_of(job: dict) -> str | None:
    """How the page names the leg a job is, or None for a job that is no leg."""
    part, args = desk_bench.job_parts(job.get("name", ""))
    legs = LEGS.get(KINDS.get(part), [])
    return next((label for label, match in legs if match(part, args)), None)


def _leg_state(line: dict, match, test: str) -> str:
    """Red when the test failed in the leg's job, green when that job's tests are known without
    it, grey when the job is missing or its tests were not read or did not run, or its list was
    cut and the test is not in it."""
    states = []
    for job in desk_bench._jobs(line, match):
        found = _read_tests(job)
        if found is None or found["state"] != KNOWN:
            states.append("grey")
        elif test in found["failed"]:
            states.append("red")
        else:
            states.append("grey" if found.get("cut") else "green")
    return desk_bench.worst(states) if states else "grey"


def _nights(nightly: list[dict], matches: list, test: str) -> list[dict]:
    """The test's last NIGHTS nights over the legs where it is red now, oldest first."""
    return [{"night": line.get("night"),
             "state": desk_bench.worst(_leg_state(line, m, test) for m in matches)}
            for line in nightly[-desk_bench.NIGHTS:]]


def _label(legs: list[dict], nights: list[dict]) -> str:
    """everywhere, comes-and-goes or some: the rules of the spec's table."""
    seen = [leg["state"] for leg in legs if leg["state"] != "grey"]
    if len(seen) >= 2 and all(state == "red" for state in seen):
        return EVERYWHERE
    states = [night["state"] for night in nights]
    if any(state == "red" and "green" in states[i + 1:] for i, state in enumerate(states)):
        return COMES_AND_GOES
    return SOME


def _case(case: dict | None) -> dict | None:
    """A case with its texts cut to the lengths above, at most STEPS_CUT steps."""
    if case is None:
        return None
    return {"tab": _cut(case["tab"], NAME_CUT), "feature": _cut(case["feature"], NAME_CUT),
            "title": _cut(case["title"], TITLE_CUT), "why": _cut(case["why"], WHY_CUT),
            "steps": [[_cut(step, STEP_CUT), _cut(expect, STEP_CUT)]
                      for step, expect in case["steps"][:STEPS_CUT]]}


def _place(found: dict | None, test: str) -> dict | None:
    """The test's place in a job's tests from the history (_where), or None when it has none or
    one of another shape."""
    at = found.get("at") if found else None
    place = at.get(test) if isinstance(at, dict) else None
    if not isinstance(place, dict):
        return None
    number, expect = place.get("line"), place.get("expect")
    if not (number is None or (type(number) is int and number > 0)):
        return None
    if not (expect is None or (isinstance(expect, str) and len(expect) <= EXPECT_CUT)):
        return None
    return {"line": number, "expect": expect}


def _plain(text: str) -> str:
    """The text without ** and backticks, its spaces as one."""
    return " ".join(re.sub(r"\*\*|`", "", text).split())


def _step(case: dict | None, expect: str | None) -> int | None:
    """The number of the one step of the case whose Expect has the text; None when no step or
    more than one has it."""
    wanted = _plain(expect) if expect else ""
    if case is None or not wanted:
        return None
    found = [number for number, (_, shown) in enumerate(case["steps"], 1)
             if isinstance(shown, str) and wanted in _plain(shown)]
    return found[0] if len(found) == 1 else None


def _leg_place(newest: dict, match, test: str, case: dict | None) -> dict:
    """Where the test stopped in a leg: the case's step and the line of its file, each None
    when it is not known."""
    places = [place for job in desk_bench._jobs(newest, match)
              if (place := _place(_read_tests(job), test))]
    if not places:
        return {"step": None, "line": None}
    return {"step": _step(case, places[0]["expect"]), "line": places[0]["line"]}


def _entry(test: str, kind: str, nightly: list[dict], index: dict | None) -> dict:
    """One failed test of the newest line: its legs (with where it stopped in each red one),
    label, nights and case."""
    newest = nightly[-1]
    case = _case(index["cases"].get(test) if index is not None and kind == "page" else None)
    legs = []
    for label, match in LEGS[kind]:
        state = _leg_state(newest, match, test)
        legs.append({"label": label, "state": state,
                     "url": next((j.get("url") for j in desk_bench._jobs(newest, match)
                                  if j.get("url")), None),
                     **(_leg_place(newest, match, test, case) if state == "red"
                        else {"step": None, "line": None})})
    red = [match for (_, match), leg in zip(LEGS[kind], legs, strict=True)
           if leg["state"] == "red"]
    nights = _nights(nightly, red, test)
    since = desk_bench._since(
        nightly, lambda line: desk_bench.worst(_leg_state(line, m, test) for m in red))
    return {"test": test[:NAME_CUT], "kind": kind, "case": case, "legs": legs,
            "label": _label(legs, nights), "nights": nights,
            "red_nights": sum(night["state"] == "red" for night in nights),
            "since": None if since == newest.get("night") else since}


def _failed(newest: dict) -> set[tuple[str, str]]:
    """(kind, test) of every test a leg's job of the newest line failed."""
    found = set()
    for job in newest.get("jobs") or []:
        tests_read = _read_tests(job)
        kind = KINDS.get(desk_bench.job_parts(job.get("name", ""))[0])
        if _leg_of(job) and tests_read and tests_read["state"] == KNOWN:
            found.update((kind, test) for test in tests_read["failed"])
    return found


def _red_jobs(newest: dict) -> tuple[list[dict], list[dict]]:
    """The red jobs of the newest line that give no failed test: as steps (the failed step,
    and whether the tests ran there) and as unread (their tests could not be read)."""
    steps, unread = [], []
    for job in newest.get("jobs") or []:
        if job.get("state") != "red":
            continue
        leg = _leg_of(job) or job.get("name")
        found = _read_tests(job)
        if found and found["state"] == UNKNOWN:
            unread.append({"leg": leg, "url": job.get("url")})
        elif not (found and found["failed"] and _leg_of(job)):
            ran = {KNOWN: True, NOT_RUN: False}.get(found["state"]) if found else None
            steps.append({"leg": leg, "step": job.get("failed_step"), "ran": ran,
                          "url": job.get("url")})
    return steps, unread


def _other_steps(history: list[dict], today) -> list[dict]:
    """The red jobs of the newest latest-deps.yml and use.yml lines that are not old: their
    logs are not read, so whether the tests ran is not known."""
    steps = []
    for workflow, name, match in STEP_ROWS:
        lines = [line for line in history if line.get("workflow") == workflow]
        newest = lines[-1] if lines else None
        if desk_bench._old(newest, today):
            continue
        steps += [{"leg": name, "step": job.get("failed_step"), "ran": None, "url": job.get("url")}
                  for job in desk_bench._jobs(newest, match) if job.get("state") == "red"]
    return steps


COUNTED_KINDS = ("page", "unit")  # the failed tests the headline counts


def _least(newest: dict) -> bool:
    """Whether the counts may be too small: a page or unit leg's job of the newest line has
    tests not read, unknown, or cut."""
    for job in newest.get("jobs") or []:
        if KINDS.get(desk_bench.job_parts(job.get("name", ""))[0]) not in COUNTED_KINDS \
                or not _leg_of(job):
            continue
        found = _read_tests(job)
        if found is None or found["state"] == UNKNOWN or found.get("cut"):
            return True
    return False


def _count(failed: list[dict], newest: dict) -> tuple[dict, dict]:
    """Over every failed test, before the cap: the page and unit tests and how many of them have
    a case, and whether those are only the least (_least); and per tab, the failed tests whose
    case is in it."""
    counted = [entry for entry in failed if entry["kind"] in COUNTED_KINDS]
    tabs: dict[str, int] = {}
    for entry in counted:
        if entry["case"]:
            tabs[entry["case"]["tab"]] = tabs.get(entry["case"]["tab"], 0) + 1
    return {"tests": len(counted), "cases": sum(tabs.values()), "least": _least(newest)}, tabs


def _cap(*groups: list[dict]) -> tuple[list[list[dict]], int]:
    """The groups, in order, cut so that MAX_ENTRIES entries are left in all; and how many
    were cut."""
    room, kept = MAX_ENTRIES, []
    for group in groups:
        kept.append(group[:room])
        room -= len(kept[-1])
    return kept, sum(map(len, groups)) - sum(map(len, kept))


def _nightly(history: list[dict], today) -> list[dict] | None:
    """The nightly.yml lines, oldest first; None when there is none or the newest is old."""
    nightly = [line for line in history if line.get("workflow") == "nightly.yml"]
    return None if desk_bench._old(nightly[-1] if nightly else None, today) else nightly


def tests(history: list[dict], cases: dict | None, now: datetime) -> dict | None:
    """desk.json's `bench.tests`: what failed in the newest nightly.yml line. `cases` is the index
    of the test cases (desk_cases.index), or None when it was not read. None when there is no
    nightly line or the newest is older than NIGHT_DAYS, as the rows are grey then. `count` and
    `tabs` are counted before `failed`, `steps` and `unread` are cut to MAX_ENTRIES."""
    today = now.astimezone(UTC).date()
    nightly = _nightly(history, today)
    if nightly is None:
        return None
    newest = nightly[-1]
    failed = sorted((_entry(test, kind, nightly, cases) for kind, test in _failed(newest)),
                    key=lambda entry: (ORDER.index(entry["label"]), entry["test"]))
    count, tabs = _count(failed, newest)
    steps, unread = _red_jobs(newest)
    (failed, steps, unread), more = _cap(failed, steps + _other_steps(history, today), unread)
    return {"night": newest.get("night"), "run": newest.get("url"), "failed": failed,
            "steps": steps, "unread": unread, "more": more, "count": count, "tabs": tabs}


# --- The cases of each tab ---


def failed_cases(history: list[dict], cases: dict | None, now: datetime) -> list[str]:
    """The keys of the cases whose test failed in the newest nightly line, sorted: the same
    tests `tests` counts per tab, before the cap. None failed when `tests` would be None or the
    cases were not read."""
    nightly = _nightly(history, now.astimezone(UTC).date())
    if cases is None or nightly is None:
        return []
    return sorted(test for kind, test in _failed(nightly[-1])
                  if kind == "page" and test in cases["cases"])


def anchor(name: str) -> str:
    """The anchor GitHub gives a heading: lower case, every character that is not a letter, a
    digit, a space, - or _ dropped, each space a -."""
    return re.sub(r"[^\w\- ]", "", name.lower()).replace(" ", "-")


def _commit(sha: str | None) -> str | None:
    """The sha when it is a full commit, else None."""
    return sha if isinstance(sha, str) and FULL_COMMIT.fullmatch(sha) else None


def cases(index: dict | None, tests: dict | None, repo: str, sha: str | None,
          failed: Collection[str] = ()) -> dict:
    """desk.json's `bench.cases`: each tab's numbers and how many of last night's failed tests
    are its cases (from `tests["tabs"]`, counted before the cap), and the document at the
    night's commit. Each tab's dots, one per case in the document's order: "r" when its key is
    in `failed` (failed_cases), else "g". Not read without an index."""
    if index is None:
        return {"read": False, "url": None, "tabs": []}
    counted = (tests or {}).get("tabs") or {}
    failed = set(failed)
    sha = _commit(sha)
    url = CASES_URL.format(repo=repo, sha=sha) if sha else None
    return {"read": True, "sha": sha, "url": url,
            "tabs": [{"name": _cut(tab["name"], NAME_CUT), "tested": tab["tested"],
                      "none": tab["none"], "failed": counted.get(_cut(tab["name"], NAME_CUT), 0),
                      "dots": "".join("r" if key in failed else "g" for key in tab["cases"]),
                      "url": f"{url}#{anchor(tab['name'])}" if url else None}
                     for tab in index["tabs"]]}


def _book_steps(steps: list[list[str]]) -> list[list[str]]:
    """At most STEPS_CUT rows: with more steps, the first STEPS_CUT - 1 and a row that says how
    many more. A row stays two texts, as the page checks."""
    rows = [[_cut_marked(step, BOOK_STEP_CUT), _cut_marked(expect, BOOK_STEP_CUT)]
            for step, expect in steps]
    if len(rows) <= STEPS_CUT:
        return rows
    more = len(rows) - (STEPS_CUT - 1)  # at least 2
    return [*rows[:STEPS_CUT - 1], [f"and {more} more steps", "See the document."]]


def _book_case(key: str, case: dict, repo: str, sha: str) -> dict:
    """A case of cases.json: its test, texts and the test's file. A cut text ends with MARK."""
    return {"test": _cut_marked(key, NAME_CUT),
            "feature": _cut_marked(case["feature"], NAME_CUT),
            "title": _cut_marked(case["title"], TITLE_CUT),
            "why": _cut_marked(case["why"], WHY_CUT),
            "steps": _book_steps(case["steps"]),
            "url": FILE_URL.format(repo=repo, sha=sha, file=key.split("::", 1)[0])}


def _book_line(line: str) -> str:
    """A "No test yet" line: a markdown link kept as its text, then cut."""
    return _cut_marked(LINK.sub(r"\1", line), BOOK_LINE_CUT)


def book(index: dict | None, repo: str, sha: str | None) -> dict:
    """cases.json: each tab's cases in the document's order, with their texts, and its "No test
    yet" lines. Empty with no index, no full commit, or more than MAX_BOOK characters. A tab's
    name is cut as in `cases`, with no mark: the page compares the two."""
    sha = _commit(sha)
    if index is None or sha is None:
        return {"sha": None, "tabs": []}
    found = {"sha": sha,
             "tabs": [{"name": _cut(tab["name"], NAME_CUT),
                       "cases": [_book_case(key, index["cases"][key], repo, sha)
                                 for key in tab["cases"]],
                       "none": [_book_line(line) for line in tab["none_yet"]]}
                      for tab in index["tabs"]]}
    if len(json.dumps(found, indent=1)) > MAX_BOOK:
        return {"sha": None, "tabs": []}
    return found
