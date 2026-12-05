"""The failed tests of a nightly job, read from its log. No model, no network.

Pure: the caller (desk_gather.py) reads the log and passes it; nothing here reads the clock, a
file or the network. A fact that was not read is never good news: a job whose tests could not be
read is "unknown", not "known" with no failures.

- `failed_tests` reads the test names pytest printed in the summary of the failed step.
- `needs_log` says whether a job is one whose log the caller should fetch.
- `job_tests` gives a job's state ("known", "unknown", "not-run") and the tests that failed.

Every name here has passed the pattern TEST: a log's text is never shown as it is.
"""

import re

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
    """The tests the failed step's part of the log names, in order, each once (at most
    MAX_TESTS); and whether that part has pytest's totals line. A setup step that failed or
    timed out names no test and has no totals."""
    lines = desk_bench.ESCAPES.sub("", log).split("\n")
    names: list[str] = []
    complete = False
    for line in _failed_part(lines):
        name = _name(line)
        if name is not None:
            if name not in names:
                names.append(name)
        elif TOTALS.match(line):
            complete = True
    return names[:MAX_TESTS], complete


def needs_log(job: dict) -> bool:
    """Whether the job is one that runs tests and failed: the one case its log is read for."""
    part = desk_bench.job_parts(job.get("name", ""))[0]
    return part in TEST_STEPS and desk_bench.state(job.get("conclusion")) == "red"


def job_tests(job: dict, log: str | None) -> dict | None:
    """{"state", "failed"} for a job of a part in TEST_STEPS, else None. `job` is GitHub's job
    and `log` its log, or None when it was not read. The state follows the test step's own
    conclusion; a test step that did not run is not-run when the job failed (a setup step did)."""
    part = desk_bench.job_parts(job.get("name", ""))[0]
    if part not in TEST_STEPS:
        return None
    red = desk_bench.state(job.get("conclusion")) == "red"
    step = desk_bench._step_state(job, TEST_STEPS[part])
    if step == "green":
        names = failed_tests(log)[0] if red and log is not None else []
        return {"state": KNOWN, "failed": names}
    if step == "red":
        if log is None:
            return {"state": UNKNOWN, "failed": []}
        names, complete = failed_tests(log)
        return {"state": KNOWN, "failed": names} if complete \
            else {"state": UNKNOWN, "failed": []}
    return {"state": NOT_RUN if red else UNKNOWN, "failed": []}
