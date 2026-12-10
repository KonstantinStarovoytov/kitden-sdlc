"""The failed tests of a nightly job: read from pytest's summary lines in the job's log, and
what a job's state says about its tests; then last night's failed tests as the desk shows them,
and the cases of each tab."""
import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import desk_cases
from desk_bench import job_parts, record
from desk_tests import (
    KNOWN,
    MAX_BOOK,
    MAX_TESTS,
    NOT_RUN,
    TEST_STEPS,
    UNKNOWN,
    anchor,
    book,
    cases,
    failed_cases,
    failed_tests,
    job_tests,
    needs_log,
)
from desk_tests import tests as night_tests  # "tests" alone would be collected by pytest
from tests.test_desk_bench import JOB_URL, RUN_URL, night_line, run
from tests.test_desk_bench import job as bench_job

FIXTURES = Path(__file__).parent / "fixtures" / "desk_tests"
TIME = "2026-12-04T03:39:08.6415669Z"
ONE = "tests/browser/test_one_state.py::test_the_library_line_follows_an_apply"
PYTEST_STEP = "Run uv run pytest -q"
BROWSER_STEP = "The browser tests"
STARTUP_STEP = "Run uv run python scripts/measure-start.py"


def log(name):
    return (FIXTURES / f"{name}.log").read_text(encoding="utf-8")


def built(*lines, error=True):
    """A log of one failed step: the colours and the timestamps are what Actions prints."""
    text = [f"{TIME} ##[group]Run uv run pytest -q", f"{TIME} collected 3 items"]
    text += [f"{TIME} \x1b[31m{line}\x1b[0m" for line in lines]
    if error:
        text.append(f"{TIME} ##[error]Process completed with exit code 1.")
    return "\n".join(text) + "\n"


def totals(text="1 failed, 2 passed in 3.10s"):
    return text


def job(name, conclusion="failure", steps=None):
    return {"name": name, "conclusion": conclusion, "steps": steps or []}


def step(name, conclusion):
    return {"name": name, "conclusion": conclusion}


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


def test_a_failed_test_in_the_chromium_job_is_read():
    names, complete = failed_tests(log("chromium-1-dec"))
    assert names == [
        "tests/browser/test_codex_top_limit.py::"
        "test_one_window_one_sentence_and_the_label_of_the_limit_set"]
    assert complete


def test_a_setup_step_names_no_test():
    assert failed_tests(log("install-firefox-1-dec")) == ([], False)


def test_a_step_that_timed_out_names_no_test():
    assert failed_tests(log("keyring-4-dec")) == ([], False)


def test_a_log_cut_before_the_totals_line_is_not_complete():
    text = built(f"FAILED {ONE} - AssertionError")
    assert failed_tests(text) == ([ONE], False)


def test_a_log_with_no_error_line_names_no_test():
    text = built(f"FAILED {ONE} - AssertionError", totals(), error=False)
    assert failed_tests(text) == ([], False)


def test_a_failed_line_after_a_green_test_step_is_not_read():
    text = (
        f"{TIME} ##[group]Run uv run pytest -q\n"
        f"{TIME} 3 passed in 1.00s\n"
        f"{TIME} ##[group]Tests set aside\n"
        f"{TIME} FAILED {ONE} - AssertionError\n"
        f"{TIME} ##[group]Run something else\n"
        f"{TIME} it broke\n"
        f"{TIME} ##[error]Process completed with exit code 1.\n")
    assert failed_tests(text) == ([], False)


def test_only_the_failed_steps_part_is_read():
    text = (f"{TIME} ##[group]Run uv run pytest -q\n"
            f"{TIME} FAILED tests/test_early.py::test_other - boom\n"
            f"{TIME} 1 failed in 1.00s\n"
            + built(f"FAILED {ONE} - boom", totals()))
    assert failed_tests(text) == ([ONE], True)


def test_a_name_loses_its_brackets_and_the_message_after_it():
    text = built(f"FAILED {ONE}[chrome] - AssertionError: x", totals())
    assert failed_tests(text) == ([ONE], True)


def test_a_name_without_a_message_is_read():
    assert failed_tests(built(f"ERROR {ONE}", totals("1 error in 2.00s"))) == ([ONE], True)


def test_a_name_keeps_its_class():
    name = "tests/test_x.py::TestLowerPlace::test_x"
    assert failed_tests(built(f"FAILED {name} - boom", totals())) == ([name], True)


def test_a_path_that_does_not_match_is_dropped():
    text = built("FAILED ../etc::x - boom", "FAILED tests/a b.py::test_x - boom",
                 f"FAILED {ONE} - boom", totals())
    assert failed_tests(text) == ([ONE], True)


def test_a_test_named_twice_is_named_once():
    text = built(f"FAILED {ONE}[firefox] - boom", f"FAILED {ONE}[chrome] - boom",
                 totals("2 failed in 3.10s"))
    assert failed_tests(text) == ([ONE], True)


def test_sixty_names_give_fifty_and_say_the_list_was_cut():
    lines = [f"FAILED tests/test_x.py::test_{n:02} - boom" for n in range(60)]
    names, complete = failed_tests(built(*lines, totals("60 failed in 9.00s")))
    assert names == [f"tests/test_x.py::test_{n:02}" for n in range(60)] and complete
    red = job("systems (macos-latest, 3.13)", steps=[step(PYTEST_STEP, "failure")])
    assert job_tests(red, built(*lines, totals("60 failed in 9.00s"))) == {
        "state": KNOWN, "failed": [f"tests/test_x.py::test_{n:02}" for n in range(MAX_TESTS)],
        "cut": True}


def test_a_collection_error_is_counted_by_pytest_but_names_no_test():
    # pytest names a file it could not collect without "::", and its totals count the error.
    broken = "ERROR tests/browser/test_broken.py"
    assert failed_tests(built(broken, totals("1 error in 0.05s"))) == ([], False)
    text = built(f"FAILED {ONE} - boom", broken, totals("1 failed, 2 passed, 1 error in 0.05s"))
    assert failed_tests(text) == ([ONE], False)


def test_a_test_that_fails_and_then_errors_at_teardown_is_counted_twice_and_complete():
    # As pytest 9.2 prints it: two summary lines, and both in the totals.
    text = built(f"FAILED {ONE} - assert False", f"ERROR {ONE} - RuntimeError: teardown",
                 totals("1 failed, 1 passed, 13 warnings, 1 error in 0.02s"))
    assert failed_tests(text) == ([ONE], True)


def test_totals_that_count_more_than_the_names_read_are_not_complete():
    text = built(f"FAILED {ONE} - boom", totals("3 failed, 2 passed in 3.10s"))
    assert failed_tests(text) == ([ONE], False)


def test_a_green_step_in_a_red_job_still_names_the_failed_tests_of_another_step():
    keyring = [step(PYTEST_STEP, "success"), step("The real keyring", "failure")]
    text = built(f"FAILED {ONE} - boom", totals())
    assert job_tests(job("systems (ubuntu-latest, 3.14)", steps=keyring), text) \
        == {"state": KNOWN, "failed": [ONE]}


# --- job_tests: one test per row of the table ---


def test_a_green_test_step_in_a_green_job_is_known_with_no_failure():
    green = job("systems (macos-latest, 3.13)", "success", [step(PYTEST_STEP, "success")])
    assert job_tests(green, None) == {"state": KNOWN, "failed": []}
    assert job_tests(green, built(f"FAILED {ONE}", totals())) == {"state": KNOWN, "failed": []}


def test_a_green_test_step_in_a_red_job_reads_the_log_when_it_is_given():
    red = job("systems (macos-latest, 3.13)", steps=[
        step(PYTEST_STEP, "success"), step(STARTUP_STEP, "failure")])
    text = built(f"FAILED {ONE} - boom", totals())
    assert job_tests(red, text) == {"state": KNOWN, "failed": [ONE]}


def test_a_green_test_step_in_a_red_job_without_a_log_is_unknown():
    # Later steps of systems run pytest too: without the log, what failed there is not known.
    red = job("systems (macos-latest, 3.13)", steps=[
        step(PYTEST_STEP, "success"), step(STARTUP_STEP, "failure")])
    assert needs_log(red)
    assert job_tests(red, None) == {"state": UNKNOWN, "failed": []}


def test_a_red_test_step_with_a_log_that_has_totals_is_known():
    red = job("engines (chrome)", steps=[step(BROWSER_STEP, "failure")])
    assert job_tests(red, log("firefox-4-dec")) == {"state": KNOWN, "failed": [ONE]}


def test_a_red_test_step_with_a_log_cut_before_the_totals_is_unknown():
    red = job("engines (chrome)", steps=[step(BROWSER_STEP, "failure")])
    assert job_tests(red, built(f"FAILED {ONE}")) == {"state": UNKNOWN, "failed": []}


def test_a_red_test_step_without_a_log_is_unknown():
    red = job("engines (firefox)", steps=[step(BROWSER_STEP, "failure")])
    assert job_tests(red, None) == {"state": UNKNOWN, "failed": []}


def test_a_test_step_that_did_not_run_in_a_red_job_is_not_run():
    install = job("engines (firefox)", steps=[step("Install Firefox", "failure"),
                                              step(BROWSER_STEP, "skipped")])
    assert job_tests(install, None) == {"state": NOT_RUN, "failed": []}
    assert job_tests(install, built(f"FAILED {ONE}", totals())) == {"state": NOT_RUN, "failed": []}


def test_a_red_job_whose_test_step_is_not_there_by_name_is_unknown():
    # Kitden renamed the step, or added a flag to it.
    renamed = job("systems (ubuntu-latest, 3.13)",
                  steps=[step("Run uv run pytest -q -x", "failure")])
    assert not needs_log(renamed)
    assert job_tests(renamed, None) == {"state": UNKNOWN, "failed": []}
    assert job_tests(renamed, built(f"FAILED {ONE}", totals())) == {"state": UNKNOWN, "failed": []}


def test_a_test_step_stopped_by_the_jobs_time_limit_or_a_cancel_is_read_from_the_log():
    for conclusion in ("timed_out", "cancelled"):
        stopped = job("engines (webkit)", conclusion, [step(BROWSER_STEP, "cancelled")])
        assert needs_log(stopped)
        assert job_tests(stopped, built(f"FAILED {ONE}", totals())) == {
            "state": KNOWN, "failed": [ONE]}
        assert job_tests(stopped, built(f"FAILED {ONE}")) == {"state": UNKNOWN, "failed": []}
        assert job_tests(stopped, None) == {"state": UNKNOWN, "failed": []}


def test_a_red_job_whose_test_step_was_skipped_needs_no_log():
    install = job("engines (firefox)", steps=[step("Install Firefox", "failure"),
                                              step(BROWSER_STEP, "skipped")])
    assert not needs_log(install)


def test_a_test_step_that_did_not_run_in_a_job_that_is_not_red_is_unknown():
    for conclusion in ("cancelled", "skipped", None):
        other = job("clients (macos-latest)", conclusion, [step("The contract tests", conclusion)])
        assert job_tests(other, None) == {"state": UNKNOWN, "failed": []}
    assert job_tests(job("clients (macos-latest)", "success"), None) \
        == {"state": UNKNOWN, "failed": []}


def test_the_real_install_failure_is_not_run():
    install_failed = [step("Run uv sync --locked", "success"),
                      step("Install Firefox", "failure"), step(BROWSER_STEP, "skipped")]
    got = job_tests(job("engines (firefox)", "failure", steps=install_failed),
                    log("install-firefox-1-dec"))
    assert got == {"state": NOT_RUN, "failed": []}


def test_a_part_that_has_no_test_step_gives_none():
    assert job_tests(job("use", "failure"), None) is None
    assert job_tests(job("test", "success"), None) is None


def test_a_job_needs_its_log_when_it_is_red_and_its_test_step_ran():
    assert needs_log(job("systems (macos-latest, 3.13)", steps=[step(PYTEST_STEP, "failure")]))
    assert needs_log(job("engines (chrome)", "timed_out", [step(BROWSER_STEP, "cancelled")]))
    assert needs_log(job("clients (ubuntu-latest)", steps=[step("The contract tests", "success"),
                                                          step("Keep the files", "failure")]))
    assert not needs_log(job("engines (webkit)", "startup_failure"))  # no step ran
    assert not needs_log(job("engines (chrome)", "success", [step(BROWSER_STEP, "success")]))
    assert not needs_log(job("engines (chrome)", "cancelled", [step(BROWSER_STEP, "skipped")]))
    assert not needs_log(job("engines (chrome)", None))
    assert not needs_log(job("use", "failure", [step("Run uv run pytest -q", "failure")]))


# --- tests and cases: last night's failed tests, and the cases of each tab ---


NOW = datetime(2026, 12, 2, 7, tzinfo=UTC)
REPO = "KonstantinStarovoytov/kitden"
SHA = "b" * 40
CHROME = ("tests/browser/test_codex_top_limit.py::"
            "test_one_window_one_sentence_and_the_label_of_the_limit_set")
WEBKIT = ["tests/browser/test_same_actions.py::"
          "test_with_a_project_picked_a_plugin_has_the_librarys_switches_on_context",
          "tests/browser/test_live_details.py::test_details_of_a_thing_that_is_gone_close"]
UNIT = "tests/unit/test_scan.py::test_a_scan_reads_every_client"
PAGE_LEGS = ["engines (chrome)", "engines (firefox)", "engines (webkit)"]
CASE = {"tab": "Overview", "feature": "Limits", "title": "One window says one sentence",
        "why": "A person would read two answers.", "steps": [["Open Kitden", "The line shows"]]}
# In the reader's shape (desk_cases.index): each tab's keys in order and its "No test yet" lines.
OVERVIEW_KEYS = [CHROME, *(f"tests/browser/test_overview.py::test_{n}" for n in range(9))]
CONTEXT_KEYS = [f"tests/browser/test_context.py::test_{n:02}" for n in range(76)]
INDEX = {"tabs": [{"name": "Overview", "tested": 10, "none": 4, "cases": OVERVIEW_KEYS,
                   "none_yet": [f"Not tested {n}" for n in range(4)]},
                  {"name": "Context", "tested": 76, "none": 2, "cases": CONTEXT_KEYS,
                   "none_yet": ["Not tested 4", "Not tested 5"]}],
         "cases": {CHROME: CASE,
                   **{key: {**CASE, "title": key[-7:]} for key in OVERVIEW_KEYS[1:]},
                   **{key: {**CASE, "tab": "Context", "title": key[-7:]}
                      for key in CONTEXT_KEYS}}}


def known(*names):
    return {"state": KNOWN, "failed": list(names)}


def line(run_id, night, red=None, steps=None, tests=True):
    """A nightly line: `red` maps a job to its tests (and makes it red), `steps` a red job to the
    step that failed. Every other job that runs tests passed them; with tests=False no job has
    `tests`, as in the lines written before the history kept them."""
    red, steps = red or {}, steps or {}
    found = night_line(run_id, night, {name: "failure" for name in [*red, *steps]})
    for job in found["jobs"]:
        if tests and job_parts(job["name"])[0] in TEST_STEPS:
            job["tests"] = red.get(job["name"], known())
        if job["name"] in steps:
            job["failed_step"] = steps[job["name"]]
    return found


def chrome_nights(*states):
    """One line per state, the last on 1 Dec: "r" is CHROME failed in the Chrome job, "g"
    not."""
    days = [(date(2026, 12, 1) - timedelta(days=len(states) - 1 - i)).isoformat()
            for i in range(len(states))]
    return [line(10 + i, day, {"engines (chrome)": known(CHROME)} if state == "r" else None)
            for i, (day, state) in enumerate(zip(days, states, strict=True))]


DEC_1 = line(7, "2026-12-01",
             {"engines (chrome)": known(CHROME), "engines (webkit)": known(*WEBKIT),
              "engines (firefox)": {"state": NOT_RUN, "failed": []}},
             steps={"engines (firefox)": "Install Firefox"})


def legs(entry):
    return [(leg["label"], leg["state"]) for leg in entry["legs"]]


def test_the_night_of_1_dec():
    # Chrome and WebKit each failed their own test; Firefox did not install.
    found = night_tests([DEC_1], INDEX, NOW)
    by = {entry["test"].split("::")[1][:20]: entry for entry in found["failed"]}
    chrome = by["test_one_window_one_"]
    assert [(leg["label"], leg["state"]) for leg in chrome["legs"]] == [
        ("Chrome", "red"), ("Firefox", "grey"), ("WebKit", "green")]
    assert chrome["label"] == "some"
    assert found["steps"] == [{"leg": "Firefox", "step": "Install Firefox", "ran": False,
                               "url": JOB_URL.format(7, 11)}]
    assert found["unread"] == []


def test_the_night_of_1_dec_gives_each_test_its_kind_case_and_run():
    found = night_tests([DEC_1], INDEX, NOW)
    assert (found["night"], found["run"], found["more"]) == ("2026-12-01", RUN_URL.format(7), 0)
    assert [entry["test"] for entry in found["failed"]] == [CHROME, *sorted(WEBKIT)]
    chrome = found["failed"][0]
    assert chrome["kind"] == "page" and chrome["case"] == CASE
    assert chrome["legs"][0]["url"] == JOB_URL.format(7, 10)
    assert chrome["nights"] == [{"night": "2026-12-01", "state": "red"}]
    assert (chrome["red_nights"], chrome["since"]) == (1, None)
    assert found["failed"][1]["case"] is None  # no case in the index
    assert legs(found["failed"][1]) == [
        ("Chrome", "green"), ("Firefox", "grey"), ("WebKit", "red")]


def test_webkit_stopped_at_a_collection_error_is_grey_beside_a_red_chrome():
    webkit = job_tests(job("engines (webkit)", steps=[step(BROWSER_STEP, "failure")]),
                       built("ERROR tests/browser/test_broken.py", totals("1 error in 0.05s")))
    assert webkit == {"state": UNKNOWN, "failed": []}
    found = night_tests([line(7, "2026-12-01", {"engines (chrome)": known(CHROME),
                                                "engines (webkit)": webkit})], INDEX, NOW)
    assert legs(found["failed"][0]) == [
        ("Chrome", "red"), ("Firefox", "green"), ("WebKit", "grey")]
    assert found["unread"] == [{"leg": "WebKit", "url": JOB_URL.format(7, 12)}]


def test_a_test_left_out_of_a_cut_list_is_grey_in_that_leg_never_green():
    z = "tests/browser/test_a.py::test_z"  # first by name, so it is not past the ten entries
    many = [f"tests/browser/test_many.py::test_{n:03}" for n in range(MAX_TESTS)]
    found = night_tests([line(7, "2026-12-01", {
        "engines (chrome)": known(z),
        "engines (webkit)": {"state": KNOWN, "failed": many, "cut": True}})],
        INDEX, NOW)
    entry = next(entry for entry in found["failed"] if entry["test"] == z)
    assert legs(entry) == [
        ("Chrome", "red"), ("Firefox", "green"), ("WebKit", "grey")]
    webkit = next(entry for entry in found["failed"] if entry["test"] == many[0])
    assert legs(webkit)[2] == ("WebKit", "red")


def test_a_test_red_in_all_three_legs_is_everywhere():
    red = dict.fromkeys(PAGE_LEGS, known(CHROME))
    found = night_tests([line(7, "2026-12-01", red)], INDEX, NOW)
    assert [entry["label"] for entry in found["failed"]] == ["everywhere"]


def test_a_test_red_in_two_legs_with_one_grey_is_everywhere():
    unread = {"state": UNKNOWN, "failed": []}
    found = night_tests([line(7, "2026-12-01", {"engines (chrome)": known(CHROME),
                                          "engines (firefox)": known(CHROME),
                                          "engines (webkit)": unread})], INDEX, NOW)
    assert legs(found["failed"][0]) == [("Chrome", "red"), ("Firefox", "red"), ("WebKit", "grey")]
    assert found["failed"][0]["label"] == "everywhere"


def test_a_test_red_in_the_only_leg_that_is_not_grey_is_some():
    unread = {"state": UNKNOWN, "failed": []}
    found = night_tests([line(7, "2026-12-01", {"engines (chrome)": known(CHROME),
                                          **dict.fromkeys(PAGE_LEGS[1:], unread)})], INDEX, NOW)
    assert found["failed"][0]["label"] == "some"


def test_red_then_green_then_red_comes_and_goes():
    found = night_tests(chrome_nights(*"ggrgr"), INDEX, NOW)
    entry = found["failed"][0]
    assert [n["state"][0] for n in entry["nights"]] == list("ggrgr")
    assert entry["nights"][0]["night"] == "2026-11-27"
    assert entry["label"] == "comes-and-goes"
    assert entry["red_nights"] == 2
    assert entry["since"] is None


def test_the_failed_tests_come_everywhere_first_then_some_then_comes_and_goes():
    z, a, b = (f"tests/browser/test_order.py::test_{name}" for name in "zab")
    history = [line(1, "2026-11-29", {"engines (chrome)": known(b)}),
               line(2, "2026-11-30"),
               line(3, "2026-12-01", {"engines (chrome)": known(z, a, b),
                                      **dict.fromkeys(PAGE_LEGS[1:], known(z))})]
    found = night_tests(history, INDEX, NOW)
    assert [(entry["test"], entry["label"]) for entry in found["failed"]] == [
        (z, "everywhere"), (a, "some"), (b, "comes-and-goes")]


def test_the_nights_stop_at_fourteen_on_a_longer_history():
    entry = night_tests(chrome_nights(*"r" * 15), INDEX, NOW)["failed"][0]
    assert len(entry["nights"]) == 14
    assert entry["nights"][0]["night"] == "2026-11-18"  # the second of the 15 lines
    assert entry["red_nights"] == 14


def test_red_three_nights_running_says_since_the_first():
    entry = night_tests(chrome_nights(*"grrr"), INDEX, NOW)["failed"][0]
    assert entry["label"] == "some"
    assert entry["since"] == "2026-11-29"  # the first red night
    assert entry["red_nights"] == 3


def test_an_old_line_without_tests_is_a_grey_night_and_never_comes_and_goes():
    history = [line(1, "2026-11-29", {"engines (chrome)": known(CHROME)}),
               line(2, "2026-11-30", tests=False),
               line(3, "2026-12-01", {"engines (chrome)": known(CHROME)})]
    entry = night_tests(history, INDEX, NOW)["failed"][0]
    assert [n["state"] for n in entry["nights"]] == ["red", "grey", "red"]
    assert entry["label"] == "some"
    assert entry["since"] == "2026-11-29"


def test_a_red_job_at_another_step_with_green_tests_is_a_step_that_ran_and_a_green_leg():
    mac = "systems (macos-latest, 3.13)"
    found = night_tests([line(7, "2026-12-01", {"systems (ubuntu-latest, 3.13)": known(UNIT)},
                        steps={mac: "Run node --test tests/js"})], INDEX, NOW)
    assert found["steps"] == [{"leg": "macOS · arm64, Python 3.13",
                               "step": "Run node --test tests/js", "ran": True,
                               "url": JOB_URL.format(7, 0)}]
    entry = found["failed"][0]
    assert (entry["test"], entry["kind"], entry["case"]) == (UNIT, "unit", None)
    assert entry["legs"][0] == {"label": "macOS · arm64, Python 3.13", "state": "green",
                                "url": JOB_URL.format(7, 0), "step": None, "line": None}
    assert [leg["label"] for leg in entry["legs"]][4:6] == [
        "Linux · x86_64, Python 3.13", "Linux · x86_64, Python 3.14"]
    assert entry["legs"][4]["state"] == "red" and entry["label"] == "some"


NODE_STEP = "Run node --test tests/frontend/*.test.mjs"


def node_log(*lines):
    """A systems job's log: pytest passed, then the node step failed with `lines`."""
    return (f"{TIME} ##[group]Run uv run pytest -q\n{TIME} 3 passed in 1.00s\n"
            f"{TIME} ##[group]{NODE_STEP}\n"
            + "".join(f"{TIME} {line}\n" for line in lines)
            + f"{TIME} ##[error]Process completed with exit code 1.\n")


def node_job(name="systems (macos-latest, 3.13)"):
    return job(name, steps=[step(PYTEST_STEP, "success"), step(NODE_STEP, "failure")])


def test_a_red_step_that_runs_no_tests_after_green_tests_is_known_with_none_failed():
    mac = "systems (macos-latest, 3.13)"
    found = job_tests(node_job(mac), node_log("not ok 3 - the tray closes", "# fail 1"))
    assert found == {"state": KNOWN, "failed": []}
    night = night_tests([line(7, "2026-12-01", {"systems (ubuntu-latest, 3.13)": known(UNIT),
                                                mac: found}, steps={mac: NODE_STEP})],
                        INDEX, NOW)
    assert night["steps"] == [{"leg": "macOS · arm64, Python 3.13", "step": NODE_STEP,
                               "ran": True, "url": JOB_URL.format(7, 0)}]
    assert night["failed"][0]["legs"][0]["state"] == "green" and night["unread"] == []


def test_a_red_step_after_green_tests_without_its_log_is_unknown():
    assert job_tests(node_job(), None) == {"state": UNKNOWN, "failed": []}


def test_a_red_step_after_green_tests_that_names_tests_without_totals_is_unknown():
    text = node_log(f"FAILED {ONE} - boom")
    assert job_tests(node_job(), text) == {"state": UNKNOWN, "failed": []}


def test_a_red_test_step_whose_part_has_no_pytest_output_is_unknown():
    red = job("systems (macos-latest, 3.13)", steps=[step(PYTEST_STEP, "failure")])
    assert job_tests(red, built("Killed", error=True)) == {"state": UNKNOWN, "failed": []}


def test_the_real_keyring_timeout_is_still_not_run():
    keyring = job("systems (ubuntu-latest, 3.13)", "failure", [
        step("A keyring on the session bus (Ubuntu)", "failure"), step(PYTEST_STEP, "skipped")])
    assert failed_tests(log("keyring-4-dec")) == ([], False)
    assert job_tests(keyring, log("keyring-4-dec")) == {"state": NOT_RUN, "failed": []}


def test_a_red_job_of_the_newest_dependencies_is_a_step_whose_tests_were_not_read():
    deps = record("latest-deps.yml", run(20, "2026-12-01", workflow="latest-deps.yml"),
                  [bench_job("test", "failure", 1, None, 20)], "0.9.2", {})
    found = night_tests([line(7, "2026-12-01"), deps], INDEX, NOW)
    assert found["failed"] == [] and found["unread"] == []
    assert found["steps"] == [{"leg": "Newest dependencies", "step": "Run uv run pytest -q",
                               "ran": None, "url": JOB_URL.format(20, 1)}]


def test_an_old_red_line_of_the_newest_dependencies_is_no_step():
    deps = record("latest-deps.yml", run(20, "2026-11-29", workflow="latest-deps.yml"),
                  [bench_job("test", "failure", 1, None, 20)], "0.9.2", {})
    assert night_tests([line(7, "2026-12-01"), deps], INDEX, NOW)["steps"] == []


def test_tests_of_another_shape_in_the_history_are_unknown():
    for odd in ("known", {"state": "known"}, {"state": "fine", "failed": []},
                known("../etc::x"), known(CHROME, 7)):
        found = night_tests([line(7, "2026-12-01", {"engines (chrome)": odd})], INDEX, NOW)
        assert found["failed"] == [] and found["steps"] == []
        assert found["unread"] == [{"leg": "Chrome", "url": JOB_URL.format(7, 10)}]


def test_a_cut_of_another_shape_in_the_history_is_unknown():
    for odd in (1, 0, "yes", None):
        red = {"engines (chrome)": {**known(CHROME), "cut": odd}}
        found = night_tests([line(7, "2026-12-01", red)], INDEX, NOW)
        assert found["failed"] == [] and found["count"]["least"] is True


def test_fifty_tests_in_four_browsers_give_ten_entries_and_the_rest_counted():
    many = [f"tests/browser/test_many.py::test_{n:02}" for n in range(50)]
    found = night_tests([line(7, "2026-12-01", dict.fromkeys(PAGE_LEGS, known(*many)))], INDEX, NOW)
    assert len(found["failed"]) == 10 and found["more"] == 40
    assert [entry["test"] for entry in found["failed"]] == many[:10]
    assert len(json.dumps(found)) < 40_000


def test_the_cap_leaves_steps_and_unread_after_the_failed_tests():
    many = [f"tests/browser/test_many.py::test_{n:02}" for n in range(9)]
    found = night_tests([line(7, "2026-12-01", {"engines (chrome)": known(*many),
                                          "engines (firefox)": {"state": UNKNOWN, "failed": []}},
                        steps={"systems (macos-latest, 3.13)": "Run node --test tests/js"})],
                  INDEX, NOW)
    assert (len(found["failed"]), len(found["steps"]), found["unread"]) == (9, 1, [])
    assert found["more"] == 1


def test_a_long_title_long_steps_and_a_long_name_are_cut():
    long_name = "tests/browser/test_long.py::test_" + "x" * 300
    case = {**CASE, "title": "t" * 500, "why": "w" * 500,
            "steps": [["s" * 500, "e" * 500]] * 30, "tab": "T" * 300, "feature": "f" * 300}
    index = {"tabs": INDEX["tabs"], "cases": {long_name: case}}
    found = night_tests([line(7, "2026-12-01", {"engines (chrome)": known(long_name)})], index, NOW)
    entry = found["failed"][0]
    assert len(entry["test"]) == 200 and long_name.startswith(entry["test"])
    assert len(entry["case"]["title"]) == 200 and len(entry["case"]["why"]) == 300
    assert len(entry["case"]["steps"]) == 20
    assert entry["case"]["steps"][0] == ["s" * 400, "e" * 400]
    assert len(entry["case"]["tab"]) == 200 and len(entry["case"]["feature"]) == 200


def test_a_newest_line_two_days_old_gives_none():
    old = line(7, "2026-11-30", {"engines (chrome)": known(CHROME)})
    assert night_tests([old], INDEX, NOW) is None
    assert night_tests([], INDEX, NOW) is None


def test_the_cases_of_each_tab_count_the_failed_tests_in_it():
    found = night_tests([DEC_1], INDEX, NOW)
    document = f"https://github.com/{REPO}/blob/{SHA}/docs/test-cases.md"
    failed = failed_cases([DEC_1], INDEX, NOW)
    assert failed == [CHROME]  # the WebKit tests have no case
    assert cases(INDEX, found, REPO, SHA, failed) == {
        "read": True, "sha": SHA, "url": document,
        "tabs": [{"name": "Overview", "tested": 10, "none": 4, "failed": 1,
                  "dots": "r" + "g" * 9, "url": f"{document}#overview"},
                 {"name": "Context", "tested": 76, "none": 2, "failed": 0,
                  "dots": "g" * 76, "url": f"{document}#context"}]}
    assert [tab["failed"] for tab in cases(INDEX, None, REPO, SHA)["tabs"]] == [0, 0]


def test_the_cases_not_read_say_so():
    found = night_tests([DEC_1], INDEX, NOW)
    assert cases(None, found, REPO, SHA) == {"read": False, "url": None, "tabs": []}


# --- The counts the page states: over every failed test, before the cap ---


MANY = [f"tests/browser/test_many.py::test_{n:02}" for n in range(50)]


def test_fifty_tests_with_a_case_each_are_counted_before_the_cap():
    index = {"tabs": INDEX["tabs"],
             "cases": {name: {**CASE, "title": f"Case {name[-2:]}"} for name in MANY}}
    found = night_tests([line(7, "2026-12-01", dict.fromkeys(PAGE_LEGS, known(*MANY)))],
                        index, NOW)
    assert len(found["failed"]) == 10
    assert found["count"] == {"tests": 50, "cases": 50, "least": False}
    assert found["tabs"] == {"Overview": 50}
    assert [tab["failed"] for tab in cases(index, found, REPO, SHA)["tabs"]] == [50, 0]


def test_the_counts_of_1_dec_are_what_failed_shows():
    found = night_tests([DEC_1], INDEX, NOW)
    assert found["count"] == {"tests": len(found["failed"]),
                              "cases": sum(1 for e in found["failed"] if e["case"]),
                              "least": False}  # every leg's tests were read or did not run
    assert found["count"] == {"tests": 3, "cases": 1, "least": False}
    assert found["tabs"] == {"Overview": 1}
    unread = night_tests([line(7, "2026-12-01", {"engines (chrome)": known(CHROME),
                                                 "engines (webkit)": {"state": UNKNOWN,
                                                                      "failed": []}})], INDEX, NOW)
    assert unread["count"]["least"] is True  # WebKit's tests were not read


def test_a_failed_contract_test_is_not_counted():
    contract = "tests/contract/test_codex.py::test_codex_reads_its_skills"
    found = night_tests([line(7, "2026-12-01", {"clients (macos-latest)": known(contract)})],
                        INDEX, NOW)
    assert [entry["kind"] for entry in found["failed"]] == ["clients"]
    assert found["count"] == {"tests": 0, "cases": 0, "least": False} and found["tabs"] == {}


def test_a_unit_test_with_no_case_is_counted_as_a_test_not_a_case():
    found = night_tests([line(7, "2026-12-01", {"systems (macos-latest, 3.13)": known(UNIT)})],
                        INDEX, NOW)
    assert found["count"] == {"tests": 1, "cases": 0, "least": False} and found["tabs"] == {}


def test_the_count_is_at_least_when_a_leg_of_last_night_was_not_read_or_was_cut():
    z = "tests/browser/test_a.py::test_z"
    many = [f"tests/browser/test_many.py::test_{n:03}" for n in range(MAX_TESTS)]
    cut = line(7, "2026-12-01", {"engines (chrome)": known(z),
                                 "engines (webkit)": {"state": KNOWN, "failed": many, "cut": True}})
    assert night_tests([cut], INDEX, NOW)["count"] == {"tests": 51, "cases": 0, "least": True}
    unread = {"state": UNKNOWN, "failed": []}
    for leg in ("engines (firefox)", "systems (ubuntu-latest, 3.14)"):
        red = {"engines (chrome)": known(CHROME), leg: unread}
        found = night_tests([line(7, "2026-12-01", red)], INDEX, NOW)
        assert found["count"]["least"] is True, leg
    old = line(7, "2026-12-01", {"engines (chrome)": known(CHROME)})
    del old["jobs"][-1]["tests"]  # a job read before the tests were kept
    assert night_tests([old], INDEX, NOW)["count"]["least"] is True
    # Contract tests are not counted, so a contract job not read leaves the count whole.
    clients = line(7, "2026-12-01", {"engines (chrome)": known(CHROME),
                                     "clients (macos-latest)": unread})
    assert night_tests([clients], INDEX, NOW)["count"]["least"] is False


# --- The dots of each tab, and the cases' texts for cases.json ---


FIXTURE_INDEX = desk_cases.index(
    (Path(__file__).parent / "fixtures" / "desk_cases" / "test-cases.md").read_text(
        encoding="utf-8"))
THIRD = FIXTURE_INDEX["tabs"][0]["cases"][2]
NIGHT = line(7, "2026-12-01", {"engines (chrome)": known(THIRD)})


def test_the_dots_are_in_the_documents_order_with_the_failed_case_red_in_its_place():
    failed = failed_cases([NIGHT], FIXTURE_INDEX, NOW)
    assert failed == [FIXTURE_INDEX["tabs"][0]["cases"][2]]
    found = cases(FIXTURE_INDEX, night_tests([NIGHT], FIXTURE_INDEX, NOW), REPO, SHA, failed)
    overview = found["tabs"][0]
    assert overview["dots"] == "ggrggggggg" and overview["failed"] == 1
    assert overview["url"] == f"https://github.com/{REPO}/blob/{SHA}/docs/test-cases.md#overview"
    assert found["sha"] == SHA


def test_an_anchor_is_made_as_github_makes_it():
    assert anchor("Catalog and sources") == "catalog-and-sources"
    assert anchor("Apply & Undo (new)") == "apply--undo-new"
    assert anchor("Hooks_and rules-2") == "hooks_and-rules-2"


def test_the_number_of_red_dots_is_the_tabs_failed_on_a_real_night():
    # Cases failed in two tabs and in two legs, one twice; with a unit test, a contract test
    # and a page test that has no case, which are no dot.
    overview, catalog = FIXTURE_INDEX["tabs"][0]["cases"], FIXTURE_INDEX["tabs"][1]["cases"]
    night = line(7, "2026-12-01", {
        "engines (chrome)": known(overview[0], catalog[3],
                                  "tests/browser/test_none.py::test_no_case"),
        "engines (webkit)": known(overview[0], overview[9]),
        "systems (macos-latest, 3.13)": known(UNIT),
        "clients (macos-latest)": known("tests/contract/test_codex.py::test_codex_reads")})
    found_tests = night_tests([night], FIXTURE_INDEX, NOW)
    failed = failed_cases([night], FIXTURE_INDEX, NOW)
    assert failed == sorted([overview[0], overview[9], catalog[3]])
    found = cases(FIXTURE_INDEX, found_tests, REPO, SHA, failed)
    assert [tab["dots"].count("r") for tab in found["tabs"]] == [
        tab["failed"] for tab in found["tabs"]] == [2, 1, 0]


def test_failed_cases_are_none_with_no_index_or_no_night_of_the_last_day():
    assert failed_cases([NIGHT], None, NOW) == []
    old = line(7, "2026-11-30", {"engines (chrome)": known(THIRD)})
    assert failed_cases([old], FIXTURE_INDEX, NOW) == []
    assert failed_cases([], FIXTURE_INDEX, NOW) == []


def test_with_no_failed_cases_every_dot_is_green():
    found = cases(FIXTURE_INDEX, None, REPO, SHA)
    assert [tab["dots"] for tab in found["tabs"]] == ["g" * 10, "g" * 5, "g"]


def test_with_no_full_commit_the_sha_and_every_url_are_none():
    for sha in (None, "main", "abc1234", "B" * 40):
        found = cases(FIXTURE_INDEX, None, REPO, sha)
        assert found["sha"] is None and found["url"] is None, sha
        assert all(tab["url"] is None for tab in found["tabs"]), sha


def test_the_book_holds_each_tabs_cases_and_lines_with_no_test_yet():
    found = book(FIXTURE_INDEX, REPO, SHA)
    assert found["sha"] == SHA
    assert [tab["name"] for tab in found["tabs"]] == [
        "Overview", "Catalog and sources", "Context"]
    overview = found["tabs"][0]
    assert len(overview["cases"]) == 10 and len(overview["none"]) == 4
    assert overview["none"][1] == "**Connect** on a card for a client the gateway does not reach"
    first = overview["cases"][0]
    key = FIXTURE_INDEX["tabs"][0]["cases"][0]
    assert list(first) == ["test", "feature", "title", "why", "steps", "url"]
    assert first["test"] == key
    assert first["url"] == (f"https://github.com/{REPO}/blob/{SHA}"
                            "/tests/browser/test_context_numbers.py")
    assert first["title"] == FIXTURE_INDEX["cases"][key]["title"]
    assert first["steps"] == FIXTURE_INDEX["cases"][key]["steps"]
    assert [len(tab["cases"]) for tab in found["tabs"]] == [10, 5, 1]


def _book_with(case=None, none_yet=None, name=None):
    """The fixture's book with its first case and its first tab's lines changed."""
    key = FIXTURE_INDEX["tabs"][0]["cases"][0]
    first = {**FIXTURE_INDEX["tabs"][0]}
    if none_yet is not None:
        first["none_yet"] = none_yet
    if name is not None:
        first["name"] = name
    changed = {**FIXTURE_INDEX["cases"][key], **(case or {})}
    index = {"tabs": [first, *FIXTURE_INDEX["tabs"][1:]],
             "cases": {**FIXTURE_INDEX["cases"], key: changed}}
    return book(index, REPO, SHA)["tabs"][0]


def test_the_books_texts_are_cut_with_a_mark():
    first_tab = _book_with({"title": "t" * 500, "why": "w" * 500, "feature": "f" * 300,
                            "steps": [["s" * 1500, "e" * 1001]]},
                           none_yet=["x" * 500] * 4, name="N" * 300)
    first = first_tab["cases"][0]
    assert first["title"] == "t" * 199 + "…" and first["why"] == "w" * 299 + "…"
    assert first["feature"] == "f" * 199 + "…"
    assert first["steps"] == [["s" * 999 + "…", "e" * 999 + "…"]]
    assert first_tab["none"] == ["x" * 399 + "…"] * 4
    # The tab's name is cut as desk.json cuts it, with no mark: the page compares the two.
    assert first_tab["name"] == "N" * 200
    assert cases(FIXTURE_INDEX, None, REPO, SHA)["tabs"][0]["name"] == "Overview"


def test_a_text_at_its_limit_is_kept_whole():
    first_tab = _book_with({"title": "t" * 200, "steps": [["s" * 1000, "e" * 1000]]},
                           none_yet=["x" * 400] * 4)
    assert first_tab["cases"][0]["title"] == "t" * 200
    assert first_tab["cases"][0]["steps"] == [["s" * 1000, "e" * 1000]]
    assert first_tab["none"] == ["x" * 400] * 4


def test_a_case_with_more_steps_than_the_limit_says_how_many_more():
    steps = [[f"step {n}", f"shows {n}"] for n in range(1, 31)]
    shown = _book_with({"steps": steps})["cases"][0]["steps"]
    assert len(shown) == 20
    assert shown[:19] == steps[:19]
    assert shown[19] == ["and 11 more steps", "See the document."]
    assert _book_with({"steps": steps[:21]})["cases"][0]["steps"][19] == [
        "and 2 more steps", "See the document."]
    assert _book_with({"steps": steps[:20]})["cases"][0]["steps"] == steps[:20]


def test_desk_json_keeps_its_own_cuts():
    key = FIXTURE_INDEX["tabs"][0]["cases"][0]
    long_case = {**FIXTURE_INDEX["cases"][key], "title": "t" * 500,
                 "steps": [["s" * 500, "e" * 500]] * 30}
    index = {**FIXTURE_INDEX, "cases": {**FIXTURE_INDEX["cases"], key: long_case}}
    found = night_tests([line(7, "2026-12-01", {"engines (chrome)": known(key)})], index, NOW)
    entry = found["failed"][0]
    assert entry["case"]["title"] == "t" * 200
    assert len(entry["case"]["steps"]) == 20 and entry["case"]["steps"][0] == ["s" * 400, "e" * 400]


def test_a_link_in_a_line_with_no_test_yet_keeps_its_text():
    lines = ["**Add to this project…** (what it writes: [check 12](development.md#x))",
             "[a](b) and [c d](e.md#f-g)", "a [bracket] stays", "[" + "x" * 450 + "](y.md)"]
    assert _book_with(none_yet=lines)["none"] == [
        "**Add to this project…** (what it writes: check 12)", "a and c d", "a [bracket] stays",
        "x" * 399 + "…"]


def test_kitdens_whole_document_makes_a_book_with_nothing_cut():
    # Kitden's docs/test-cases.md at origin/main 76bc022.
    index = desk_cases.index((Path(__file__).parent / "fixtures" / "desk_check" /
                              "test-cases.md").read_text(encoding="utf-8"))
    found = book(index, REPO, SHA)
    assert found["sha"] == SHA and len(found["tabs"]) == 9
    assert sum(len(tab["cases"]) for tab in found["tabs"]) == 166
    texts = [tab["name"] for tab in found["tabs"]] + [
        line for tab in found["tabs"] for line in tab["none"]] + [
        text for tab in found["tabs"] for case in tab["cases"]
        for text in (case["test"], case["feature"], case["title"], case["why"],
                     *(part for step in case["steps"] for part in step))]
    assert not [text for text in texts if text.endswith("…")]
    assert not [line for tab in found["tabs"] for line in tab["none"] if "](" in line]
    assert sum(len(tab["none"]) for tab in found["tabs"]) == 30


def test_the_book_is_empty_with_no_index_or_no_full_commit():
    empty = {"sha": None, "tabs": []}
    assert book(None, REPO, SHA) == empty
    assert book(FIXTURE_INDEX, REPO, None) == empty
    assert book(FIXTURE_INDEX, REPO, "abc1234") == empty


def test_a_book_over_two_million_characters_is_empty():
    keys = [f"tests/browser/test_big.py::test_{n:04}" for n in range(2000)]
    big = {"tab": "Overview", "feature": "f" * 200, "title": "t" * 200, "why": "w" * 300,
           "steps": [["s" * 400, "e" * 400]] * 20}
    index = {"tabs": [{"name": "Overview", "tested": 2000, "none": 0, "cases": keys,
                       "none_yet": []}],
             "cases": dict.fromkeys(keys, big)}
    assert MAX_BOOK == 2_000_000
    assert book(index, REPO, SHA) == {"sha": None, "tabs": []}
    small = {"tabs": [{**index["tabs"][0], "cases": keys[:50], "tested": 50}],
             "cases": index["cases"]}
    assert len(book(small, REPO, SHA)["tabs"][0]["cases"]) == 50


# --- Where a failed test stopped: its line and the text it expected, and the case's step ---

FIX = "tests/browser/test_worst_first.py::test_context_shows_the_fix_under_the_problem"
FIX_CASE = {"tab": "Context", "feature": "The verdict", "title": "Context shows the fix",
            "why": "The fix would hide.",
            "steps": [["Setup: the medium sample", "—"],
                      ["Open Context", 'The fix says "1.1%: all 24 skills fit"'],
                      ["Press **Set to 1.1%** in the fix",
                       'The button shows as pressed; the picture says "not measured (system '
                       'prompt, MCP tools"']]}
ONE_CASE = {"tab": "Library", "feature": "Details", "title": "The Library's line follows",
            "why": "The Library would show the old state.",
            "steps": [["Open **Context**", "The **Skill list limit** handle shows"],
                      ["Click **Apply**", "**Undo** shows"],
                      ["Open Details", "Details say \"In Claude Code's skill list: Off\""],
                      ["Click **Undo**", "Details say \"In Claude Code's skill list: 2 skills\"; "
                                         'no "Off"']]}
BOTH_INDEX = {"tabs": [], "cases": {FIX: FIX_CASE, ONE: ONE_CASE}}
RED_STEP = [step(BROWSER_STEP, "failure")]


def test_the_log_of_8_dec_says_where_each_test_stopped():
    found = job_tests(job("engines (chrome)", steps=RED_STEP), log("chromium-8-dec"))
    assert found["state"] == KNOWN and found["failed"] == [ONE, FIX]
    assert found["at"] == {
        ONE: {"line": 99, "expect": "In Claude Code's skill list: 2 skills"},
        FIX: {"line": 69, "expect": "not measured (system prompt, MCP tools"}}


def test_webkit_on_8_dec_stopped_at_the_same_line():
    found = job_tests(job("engines (webkit)", steps=RED_STEP), log("webkit-8-dec"))
    assert found["at"] == {FIX: {"line": 69, "expect": "not measured (system prompt, MCP tools"}}


def test_a_test_with_no_text_expected_keeps_its_line_only():
    text = built("___________ test_the_library_line_follows_an_apply[chrome] ___________",
                 ">       expect(box).to_be_focused()",
                 "E       AssertionError: Locator expected to be focused",
                 "tests/browser/test_one_state.py:76: AssertionError",
                 "======== short test summary info ========",
                 f"FAILED {ONE}[chrome] - AssertionError: Locator expected to be focused",
                 totals())
    found = job_tests(job("engines (chrome)", steps=RED_STEP), text)
    assert found["at"] == {ONE: {"line": 76, "expect": None}}


def test_an_error_at_teardown_and_a_frame_in_conftest_give_no_place():
    text = built("___ ERROR at teardown of test_the_library_line_follows_an_apply ___",
                 "tests/browser/conftest.py:317: Failed",
                 "E       AssertionError: Locator expected to contain text 'Off'",
                 "======== short test summary info ========",
                 f"ERROR {ONE} - Failed: The page had errors:",
                 totals("1 passed, 1 error in 3.10s"))
    found = job_tests(job("engines (chrome)", steps=RED_STEP), text)
    assert found == {"state": KNOWN, "failed": [ONE]}


def test_a_negated_or_long_expectation_is_not_kept():
    lines = ["___________ test_the_library_line_follows_an_apply ___________",
             "E       AssertionError: Locator expected not to contain text 'Off'",
             "tests/browser/test_one_state.py:100: AssertionError",
             f"FAILED {ONE} - AssertionError", totals()]
    found = job_tests(job("engines (chrome)", steps=RED_STEP), built(*lines))
    assert found["at"] == {ONE: {"line": 100, "expect": None}}
    long = "E       AssertionError: Locator expected to contain text '" + "x" * 300 + "'"
    found = job_tests(job("engines (chrome)", steps=RED_STEP), built(*lines[:1], long, *lines[2:]))
    assert found["at"][ONE]["expect"] == "x" * 200


def test_each_leg_says_the_step_of_the_case_where_the_test_stopped():
    at = {ONE: {"line": 99, "expect": "In Claude Code's skill list: 2 skills"},
          FIX: {"line": 69, "expect": "not measured (system prompt, MCP tools"}}
    red = {"engines (chrome)": {**known(ONE, FIX), "at": at},
           "engines (webkit)": {**known(FIX), "at": {FIX: at[FIX]}},
           "engines (firefox)": known(FIX)}  # a line read before `at` was kept
    found = night_tests([line(7, "2026-12-01", red)], BOTH_INDEX, NOW)
    by = {entry["test"]: entry for entry in found["failed"]}
    assert [(leg["label"], leg["step"], leg["line"]) for leg in by[FIX]["legs"]] == [
        ("Chrome", 3, 69), ("Firefox", None, None), ("WebKit", 3, 69)]
    assert [(leg["step"], leg["line"]) for leg in by[ONE]["legs"]] == [
        (4, 99), (None, None), (None, None)]


def test_a_text_in_two_steps_or_in_none_names_no_step_but_keeps_the_line():
    for expect in ("In Claude Code's skill list", "Nothing like this", None):
        red = {"engines (chrome)": {**known(ONE), "at": {ONE: {"line": 99, "expect": expect}}}}
        found = night_tests([line(7, "2026-12-01", red)], BOTH_INDEX, NOW)
        assert (found["failed"][0]["legs"][0]["step"], found["failed"][0]["legs"][0]["line"]) \
            == (None, 99)


def test_a_step_is_matched_without_its_marks_and_extra_spaces():
    red = {"engines (chrome)": {**known(ONE),
                                "at": {ONE: {"line": 9, "expect": "Skill  list limit"}}}}
    found = night_tests([line(7, "2026-12-01", red)], BOTH_INDEX, NOW)
    assert found["failed"][0]["legs"][0]["step"] == 1


def test_a_place_of_another_shape_is_left_out_and_the_tests_stay_known():
    for at in ([1], {ONE: {"line": "99", "expect": None}}, {ONE: {"line": 99, "expect": 5}},
               {ONE: {"line": 99, "expect": "x" * 201}}, {"not a test": {"line": 1}},
               {ONE: {"line": 0, "expect": None}}, {ONE: {"line": True, "expect": None}}):
        red = {"engines (chrome)": {**known(ONE), "at": at}}
        found = night_tests([line(7, "2026-12-01", red)], BOTH_INDEX, NOW)
        leg = found["failed"][0]["legs"][0]
        assert (leg["state"], leg["step"], leg["line"]) == ("red", None, None), at
