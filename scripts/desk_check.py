"""Check that the desk can read what it reads of Kitden: docs/test-cases.md and the jobs of
.github/workflows/nightly.yml. Kitden's pull requests run this, so a document the desk cannot
read, or a nightly workflow whose names the desk does not know, is seen before the merge.
No model, no network.

- The cases: `desk_cases.read`. The script adds no rule of its own about the document.
- The nightly: `nightly_problems` holds the parsed workflow against the names the desk keeps
  (`desk.NIGHTLY`, `desk_bench`, `desk_tests`), both ways, and the matrices' keys against the
  order GitHub builds the job names from. Each sentence ends with what to do first: the names
  live in kitden-sdlc, so it changes first and Kitden's pull request passes.

Prints one `::error` line (GitHub's annotation) per problem and ends with 1, or prints what it
read and ends with 0. A bad file is a problem, never a traceback. With no file given it is an
error too: the workflow decides whether a file changed, so the script is never green unchecked.
Run with only pyyaml added: `uv run --no-project --no-config --with pyyaml python <this file>`.
"""

import argparse
import sys
from pathlib import Path

import yaml

import desk
import desk_bench
import desk_cases
import desk_tests

CASES_FILE = "docs/test-cases.md"
NIGHTLY_FILE = ".github/workflows/nightly.yml"
WORKFLOW = "nightly.yml"
IN = "in kitden-sdlc's scripts/"
NO_JOBS = "the workflow has no jobs that the desk can read."
FAILED = "The desk could not read this. See the lines above."


def _unknown(thing: str, value: str, name: str, file: str) -> str:
    return (f'the desk does not know the {thing} "{value}". '
            f"Add it to {name} {IN}{file}.py first.")


def _missing(thing: str, value: str, name: str, file: str) -> str:
    return (f'the desk expects the {thing} "{value}" and the workflow does not have it. '
            f"Take it out of {name} {IN}{file}.py first.")


# The keys of each matrix, in order: GitHub builds the job's names from them, as
# "systems (<os>, <python>)".
KEYS = {"systems": ("os", "python"), "clients": ("os",), "engines": ("leg",)}


def _matrix_of(job: object) -> object:
    strategy = job.get("strategy") if isinstance(job, dict) else None
    return strategy.get("matrix") if isinstance(strategy, dict) else None


def _keys(jobs: dict, job: str) -> list[str]:
    """A sentence when the job's matrix is a dict whose keys, in order, are not KEYS[job]: then
    the job names the desk reads change (another order, or include and exclude add or take runs)."""
    matrix = _matrix_of(jobs.get(job))
    if not isinstance(matrix, dict) or tuple(matrix) == KEYS[job]:
        return []
    return [f'the job "{job}" has the matrix keys {", ".join(map(str, matrix))}. The desk reads '
            f'its runs by the keys {", ".join(KEYS[job])}, in that order: keep them, with no '
            "include or exclude."]


def _values(job: object, key: str) -> list[str] | None:
    """The list `key` of the job's strategy.matrix as text, or None when it is not one."""
    matrix = _matrix_of(job)
    found = matrix.get(key) if isinstance(matrix, dict) else None
    if not isinstance(found, list) or not all(isinstance(v, str | int | float) for v in found):
        return None
    return [str(v) for v in found]


def _matrix(jobs: dict, job: str, key: str, thing: str, have: list[str], name: str) -> list[str]:
    """The problems of one matrix list against the values the desk has (in `name`)."""
    if job not in jobs:
        return []  # the missing job is already a problem
    found = _values(jobs[job], key)
    if found is None:
        return [f'the job "{job}" has no matrix list "{key}" that the desk can read.']
    return ([_unknown(thing, v, name, "desk_bench") for v in dict.fromkeys(found) if v not in have]
            + [_missing(thing, v, name, "desk_bench") for v in have if v not in found])


def _step_names(job: object) -> list[str]:
    """The names GitHub shows for a job's steps: the `name:`, else `Run ` and the first line of
    the `run:`, stripped (a `run: |` block shows so)."""
    steps = job.get("steps") if isinstance(job, dict) else None
    names = []
    for step in steps if isinstance(steps, list) else []:
        if not isinstance(step, dict):
            continue
        if isinstance(step.get("name"), str):
            names.append(step["name"])
        elif "name" not in step and isinstance(step.get("run"), str):
            names.append("Run " + step["run"].split("\n", 1)[0].strip())
    return names


def _step(jobs: dict, job: str, name: str, where: str, file: str) -> list[str]:
    if job not in jobs or name in _step_names(jobs[job]):
        return []
    return [f'the job "{job}" has no step named "{name}". The desk reads that step: keep its '
            f"name, or change {where} {IN}{file}.py first."]


def nightly_problems(workflow: object) -> list[str]:
    """What the desk cannot read in the parsed nightly.yml, one sentence per problem. In this
    order: the jobs, the matrices, the steps. Anything of another shape is a sentence."""
    jobs = workflow.get("jobs") if isinstance(workflow, dict) else None
    if not isinstance(jobs, dict) or not jobs:
        return [NO_JOBS]
    expected = list(dict(desk.NIGHTLY)[WORKFLOW])
    problems = [_missing("job", j, "NIGHTLY", "desk") for j in expected if j not in jobs]
    problems += [_unknown("job", str(j), "NIGHTLY", "desk") for j in jobs if j not in expected]
    for job in expected:
        if isinstance(jobs.get(job), dict) and "name" in jobs[job]:
            problems.append(f'the job "{job}" has a name. The desk reads its runs by the '
                            "job's id: take the name out.")
    systems = [row[0] for row in desk_bench.SYSTEMS]
    clients = [row[0] for row in desk_bench.CLIENT_SYSTEMS]
    engines = [row[0] for row in desk_bench.ENGINES]
    problems += _keys(jobs, "systems")
    problems += _matrix(jobs, "systems", "os", "system", systems, "SYSTEMS")
    problems += _matrix(jobs, "systems", "python", "Python", list(desk_bench.PYTHONS), "PYTHONS")
    problems += _keys(jobs, "clients")
    problems += _matrix(jobs, "clients", "os", "client system", clients, "CLIENT_SYSTEMS")
    problems += _keys(jobs, "engines")
    problems += _matrix(jobs, "engines", "leg", "engine", engines, "ENGINES")
    for job, name in desk_tests.TEST_STEPS.items():
        problems += _step(jobs, job, name, "TEST_STEPS", "desk_tests")
    problems += _step(jobs, "systems", desk_bench.STARTUP_STEP, "STARTUP_STEP", "desk_bench")
    return problems


def escape(text: str) -> str:
    """The text as GitHub wants it in an annotation's message."""
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _error(file: str, sentence: str, line: int | None = None) -> str:
    where = f"file={file}" + (f",line={line}" if line is not None else "")
    return f"::error {where}::{escape(sentence)}"


def _read(path: str) -> str | None:
    """The file's text as the desk reads it: its bytes decoded, line ends kept as they are."""
    try:
        return Path(path).read_bytes().decode()
    except (OSError, UnicodeError):
        return None


def _check_cases(path: str, out: list[str], problems: list[str]) -> None:
    text = _read(path)
    if text is None:
        problems.append(_error(CASES_FILE, "the file could not be read."))
        return
    index, found = desk_cases.read(text)
    problems += [_error(CASES_FILE, sentence, line) for line, sentence in found]
    if index is not None and not found:
        tabs = index["tabs"]
        out.append(f"{len(tabs)} tabs, {sum(t['tested'] for t in tabs)} cases with a test, "
                   f"{sum(t['none'] for t in tabs)} with none.")


def _check_nightly(path: str, out: list[str], problems: list[str]) -> None:
    text = _read(path)
    if text is None:
        problems.append(_error(NIGHTLY_FILE, "the file could not be read."))
        return
    try:
        workflow = yaml.safe_load(text)
    except (yaml.YAMLError, ValueError, RecursionError):
        problems.append(_error(NIGHTLY_FILE, "the file is not YAML."))
        return
    found = nightly_problems(workflow)
    problems += [_error(NIGHTLY_FILE, sentence) for sentence in found]
    if not found:
        out.append(f"{WORKFLOW}: {len(workflow['jobs'])} jobs, as the desk reads them.")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--cases", help="Kitden's docs/test-cases.md")
    parser.add_argument("--nightly", help="Kitden's .github/workflows/nightly.yml")
    args = parser.parse_args(argv)
    if args.cases is None and args.nightly is None:
        print("::error::no file was given to check.")
        return 1
    out: list[str] = []
    problems: list[str] = []
    if args.cases is not None:
        _check_cases(args.cases, out, problems)
    if args.nightly is not None:
        _check_nightly(args.nightly, out, problems)
    if problems:
        print("\n".join(problems + [FAILED]))
        return 1
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
