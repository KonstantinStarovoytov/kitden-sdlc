"""The failed tests of a nightly job: read from pytest's summary lines in the job's log, and
what a job's state says about its tests."""
from pathlib import Path

from desk_tests import KNOWN, MAX_TESTS, NOT_RUN, UNKNOWN, failed_tests, job_tests, needs_log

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
    text = built(f"FAILED {ONE}[chromium] - AssertionError: x", totals())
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
    text = built(f"FAILED {ONE}[firefox] - boom", f"FAILED {ONE}[chromium] - boom", totals())
    assert failed_tests(text) == ([ONE], True)


def test_sixty_names_give_fifty():
    lines = [f"FAILED tests/test_x.py::test_{n:02} - boom" for n in range(60)]
    names, complete = failed_tests(built(*lines, totals("60 failed in 9.00s")))
    assert names == [f"tests/test_x.py::test_{n:02}" for n in range(MAX_TESTS)]
    assert complete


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


def test_a_green_test_step_in_a_red_job_without_a_log_is_known_with_no_failure():
    red = job("systems (macos-latest, 3.13)", steps=[
        step(PYTEST_STEP, "success"), step(STARTUP_STEP, "failure")])
    assert job_tests(red, None) == {"state": KNOWN, "failed": []}


def test_a_red_test_step_with_a_log_that_has_totals_is_known():
    red = job("browser", steps=[step(BROWSER_STEP, "failure")])
    assert job_tests(red, log("firefox-4-dec")) == {"state": KNOWN, "failed": [ONE]}


def test_a_red_test_step_with_a_log_cut_before_the_totals_is_unknown():
    red = job("browser", steps=[step(BROWSER_STEP, "failure")])
    assert job_tests(red, built(f"FAILED {ONE}")) == {"state": UNKNOWN, "failed": []}


def test_a_red_test_step_without_a_log_is_unknown():
    red = job("engines (firefox)", steps=[step(BROWSER_STEP, "failure")])
    assert job_tests(red, None) == {"state": UNKNOWN, "failed": []}


def test_a_test_step_that_did_not_run_in_a_red_job_is_not_run():
    install = job("engines (firefox)", steps=[step("Install Firefox", "failure")])
    assert job_tests(install, None) == {"state": NOT_RUN, "failed": []}
    assert job_tests(install, built(f"FAILED {ONE}", totals())) == {"state": NOT_RUN, "failed": []}


def test_a_skipped_or_cancelled_test_step_in_a_red_job_is_not_run():
    for conclusion in ("skipped", "cancelled"):
        red = job("browser", steps=[step(BROWSER_STEP, conclusion)])
        assert job_tests(red, None) == {"state": NOT_RUN, "failed": []}


def test_a_test_step_that_did_not_run_in_a_job_that_is_not_red_is_unknown():
    for conclusion in ("cancelled", "skipped", None):
        other = job("clients (macos-latest)", conclusion, [step("The contract tests", conclusion)])
        assert job_tests(other, None) == {"state": UNKNOWN, "failed": []}
    assert job_tests(job("clients (macos-latest)", "success"), None) \
        == {"state": UNKNOWN, "failed": []}


def test_the_real_install_failure_is_not_run():
    install_failed = [step("Run uv sync --locked", "success"),
                      step("Install Firefox", "failure")]
    got = job_tests(job("engines (firefox)", "failure", steps=install_failed),
                    log("install-firefox-1-dec"))
    assert got == {"state": NOT_RUN, "failed": []}


def test_a_part_that_has_no_test_step_gives_none():
    assert job_tests(job("use", "failure"), None) is None
    assert job_tests(job("test", "success"), None) is None


def test_a_job_needs_its_log_when_it_has_a_test_step_and_is_red():
    assert needs_log(job("systems (macos-latest, 3.13)"))
    assert needs_log(job("browser", "timed_out"))
    assert needs_log(job("engines (webkit)", "startup_failure"))
    assert needs_log(job("clients (ubuntu-latest)", "action_required"))
    assert not needs_log(job("browser", "success"))
    assert not needs_log(job("browser", "cancelled"))
    assert not needs_log(job("browser", None))
    assert not needs_log(job("use", "failure"))
