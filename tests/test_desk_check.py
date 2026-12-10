"""The check Kitden's pull requests run: can the desk read docs/test-cases.md and nightly.yml?
The fixtures nightly.yml and test-cases.md are Kitden's own files (origin/main 76bc022), kept as
they are."""
import copy
from pathlib import Path

import yaml

import desk
import desk_cases
import desk_post
import desk_tests
from desk_check import escape, main, nightly_problems

FIXTURES = Path(__file__).parent / "fixtures"
CASES = FIXTURES / "desk_cases" / "test-cases.md"
NIGHTLY = FIXTURES / "desk_check" / "nightly.yml"
WHOLE = FIXTURES / "desk_check" / "test-cases.md"  # Kitden's whole document at 76bc022
FIRST = "in kitden-sdlc's scripts/"


def workflow():
    return copy.deepcopy(yaml.safe_load(NIGHTLY.read_text(encoding="utf-8")))


def matrix(wf, job):
    return wf["jobs"][job]["strategy"]["matrix"]


def step(wf, job, name):
    return next(s for s in wf["jobs"][job]["steps"]
                if s.get("name") == name or "name" not in s and f"Run {s.get('run')}" == name)


def test_kitdens_own_files_pass(capsys):
    assert main(["--cases", str(CASES), "--nightly", str(NIGHTLY)]) == 0
    out = capsys.readouterr().out
    assert "3 tabs, 16 cases with a test, 4 with none." in out
    assert "nightly.yml: 3 jobs, as the desk reads them." in out
    assert "::error" not in out


def test_the_fixture_has_no_problem():
    assert nightly_problems(workflow()) == []


def test_a_new_engine_is_named_with_what_to_do_first():
    wf = workflow()
    matrix(wf, "engines")["leg"].append("edge")
    assert nightly_problems(wf) == [
        'the desk does not know the engine "edge". Add it to ENGINES in kitden-sdlc\'s '
        "scripts/desk_bench.py first."]


def test_two_new_engines_are_two_sentences():
    wf = workflow()
    matrix(wf, "engines")["leg"] += ["edge", "opera"]
    assert nightly_problems(wf) == [
        f'the desk does not know the engine "edge". Add it to ENGINES {FIRST}desk_bench.py first.',
        f'the desk does not know the engine "opera". Add it to ENGINES {FIRST}desk_bench.py '
        "first."]


def test_an_engine_taken_out_of_the_workflow():
    wf = workflow()
    matrix(wf, "engines")["leg"].remove("webkit")
    assert nightly_problems(wf) == [
        'the desk expects the engine "webkit" and the workflow does not have it. Take it out '
        f"of ENGINES {FIRST}desk_bench.py first."]


def test_a_job_renamed_is_missing_and_unknown():
    wf = workflow()
    wf["jobs"]["web"] = wf["jobs"].pop("clients")
    assert nightly_problems(wf) == [
        'the desk expects the job "clients" and the workflow does not have it. Take it out '
        f"of NIGHTLY {FIRST}desk.py first.",
        'the desk does not know the job "web". Add it to NIGHTLY '
        f"{FIRST}desk.py first."]


def test_a_new_job_is_unknown():
    wf = workflow()
    wf["jobs"]["extra"] = {"runs-on": "ubuntu-latest", "steps": []}
    assert nightly_problems(wf) == [
        f'the desk does not know the job "extra". Add it to NIGHTLY {FIRST}desk.py first.']


def test_a_job_with_a_name():
    wf = workflow()
    wf["jobs"]["clients"]["name"] = "Clients"
    assert nightly_problems(wf) == [
        'the job "clients" has a name. The desk reads its runs by the job\'s id: take the '
        "name out."]


def test_a_system_taken_out_and_one_added():
    wf = workflow()
    os = matrix(wf, "systems")["os"]
    os.remove("ubuntu-24.04-arm")
    os.append("windows-latest")
    assert nightly_problems(wf) == [
        f'the desk does not know the system "windows-latest". Add it to SYSTEMS {FIRST}'
        "desk_bench.py first.",
        'the desk expects the system "ubuntu-24.04-arm" and the workflow does not have it. '
        f"Take it out of SYSTEMS {FIRST}desk_bench.py first."]


def test_a_python_added():
    wf = workflow()
    matrix(wf, "systems")["python"].append("3.15")
    assert nightly_problems(wf) == [
        f'the desk does not know the Python "3.15". Add it to PYTHONS {FIRST}desk_bench.py '
        "first."]


def test_a_client_system_added_and_one_taken_out():
    wf = workflow()
    os = matrix(wf, "clients")["os"]
    os.append("windows-latest")
    assert nightly_problems(wf) == [
        'the desk does not know the client system "windows-latest". Add it to '
        f"CLIENT_SYSTEMS {FIRST}desk_bench.py first."]
    os.remove("windows-latest")
    os.remove("macos-latest")
    assert nightly_problems(wf) == [
        'the desk expects the client system "macos-latest" and the workflow does not have it. '
        f"Take it out of CLIENT_SYSTEMS {FIRST}desk_bench.py first."]


def test_a_test_step_renamed():
    wf = workflow()
    step(wf, "engines", "The browser tests")["name"] = "Browser tests"
    assert nightly_problems(wf) == [
        'the job "engines" has no step named "The browser tests". The desk reads that step: '
        f"keep its name, or change TEST_STEPS {FIRST}desk_tests.py first."]


def test_the_pytest_step_given_a_name():
    wf = workflow()
    step(wf, "systems", "Run uv run pytest -q")["name"] = "Unit tests"
    assert nightly_problems(wf) == [
        'the job "systems" has no step named "Run uv run pytest -q". The desk reads that '
        f"step: keep its name, or change TEST_STEPS {FIRST}desk_tests.py first."]


def test_the_measure_start_step_taken_out():
    wf = workflow()
    wf["jobs"]["systems"]["steps"].remove(
        step(wf, "systems", "Run uv run python scripts/measure-start.py"))
    assert nightly_problems(wf) == [
        'the job "systems" has no step named "Run uv run python scripts/measure-start.py". '
        f"The desk reads that step: keep its name, or change STARTUP_STEP {FIRST}"
        "desk_bench.py first."]


NO_CONTRACT_STEP = ('the job "clients" has no step named "The contract tests". The desk reads '
                    f"that step: keep its name, or change TEST_STEPS {FIRST}desk_tests.py first.")


def test_a_step_that_uses_an_action_never_matches():
    wf = workflow()
    wf["jobs"]["clients"]["steps"] = [{"uses": "actions/checkout@v1"}, "text", None]
    assert nightly_problems(wf) == [NO_CONTRACT_STEP]


def test_a_job_with_no_steps():
    wf = workflow()
    del wf["jobs"]["clients"]["steps"]
    assert nightly_problems(wf) == [NO_CONTRACT_STEP]


def test_a_run_block_is_named_by_its_first_line():
    text = NIGHTLY.read_text(encoding="utf-8")
    assert "      - run: uv run pytest -q\n" in text
    text = text.replace("      - run: uv run pytest -q\n",
                        "      - run: |\n          uv run pytest -q\n", 1)
    wf = yaml.safe_load(text)
    assert step(wf, "systems", "Run uv run pytest -q\n")
    assert nightly_problems(wf) == []


def keys_sentence(job, found, wanted):
    return (f'the job "{job}" has the matrix keys {found}. The desk reads its runs by the keys '
            f"{wanted}, in that order: keep them, with no include or exclude.")


def test_the_matrix_keys_swapped():
    wf = workflow()
    m = matrix(wf, "systems")
    wf["jobs"]["systems"]["strategy"]["matrix"] = {"python": m["python"], "os": m["os"]}
    assert nightly_problems(wf) == [keys_sentence("systems", "python, os", "os, python")]


def test_a_matrix_with_include():
    wf = workflow()
    matrix(wf, "systems")["include"] = [{"os": "windows-latest", "python": "3.13"}]
    assert nightly_problems(wf) == [keys_sentence("systems", "os, python, include", "os, python")]


def test_a_matrix_with_exclude():
    wf = workflow()
    matrix(wf, "clients")["exclude"] = [{"os": "macos-latest"}]
    assert nightly_problems(wf) == [keys_sentence("clients", "os, exclude", "os")]


def test_a_new_first_key_in_engines():
    wf = workflow()
    leg = matrix(wf, "engines")["leg"]
    wf["jobs"]["engines"]["strategy"]["matrix"] = {"size": ["small"], "leg": leg}
    assert nightly_problems(wf) == [keys_sentence("engines", "size, leg", "leg")]


def test_the_order_is_jobs_matrices_steps():
    wf = workflow()
    del wf["jobs"]["clients"]
    wf["jobs"]["engines"]["name"] = "E"
    matrix(wf, "engines")["leg"].append("edge")
    matrix(wf, "systems")["python"].append("3.15")
    step(wf, "engines", "The browser tests")["name"] = "x"
    problems = nightly_problems(wf)
    assert [p.split('"')[0] for p in problems] == [
        "the desk expects the job ", "the job ", "the desk does not know the Python ",
        "the desk does not know the engine ", "the job "]
    assert 'has a name' in problems[1] and "no step" in problems[4]


def test_another_shape_is_a_sentence_not_an_error():
    none = ["the workflow has no jobs that the desk can read."]
    for bad in (None, [], "text", 3, {}, {"jobs": {}}, {"jobs": None}, {"jobs": []}):
        assert nightly_problems(bad) == none, bad


def test_a_matrix_of_another_shape():
    shapes = ({"include": [{"os": "macos-latest"}]}, "${{ fromJSON(x) }}", None,
              {"os": "macos-latest"}, {"os": {"a": 1}}, [])
    for shape in shapes:
        wf = workflow()
        wf["jobs"]["systems"]["strategy"]["matrix"] = shape
        problems = nightly_problems(wf)
        assert 'the job "systems" has no matrix list "os" that the desk can read.' in problems
        assert 'the job "systems" has no matrix list "python" that the desk can read.' in problems


def test_a_job_or_steps_of_another_shape():
    wf = workflow()
    wf["jobs"]["systems"] = "x"
    wf["jobs"]["clients"] = ["x"]
    wf["jobs"]["engines"]["steps"] = "run it"
    wf["jobs"]["engines"]["strategy"] = "x"
    assert nightly_problems(wf) == [
        'the job "systems" has no matrix list "os" that the desk can read.',
        'the job "systems" has no matrix list "python" that the desk can read.',
        'the job "clients" has no matrix list "os" that the desk can read.',
        'the job "engines" has no matrix list "leg" that the desk can read.',
        'the job "systems" has no step named "Run uv run pytest -q". The desk reads that step: '
        f"keep its name, or change TEST_STEPS {FIRST}desk_tests.py first.",
        'the job "engines" has no step named "The browser tests". The desk reads that step: '
        f"keep its name, or change TEST_STEPS {FIRST}desk_tests.py first.",
        'the job "clients" has no step named "The contract tests". The desk reads that step: '
        f"keep its name, or change TEST_STEPS {FIRST}desk_tests.py first.",
        'the job "systems" has no step named "Run uv run python scripts/measure-start.py". The '
        f"desk reads that step: keep its name, or change STARTUP_STEP {FIRST}desk_bench.py "
        "first."]


def test_matrix_values_that_are_numbers_are_read_as_text():
    wf = workflow()
    matrix(wf, "systems")["python"] = [3.13, 3.14]
    assert nightly_problems(wf) == []


# --- main ---

def test_a_cases_file_with_a_wrong_number(tmp_path, capsys):
    text = CASES.read_text(encoding="utf-8").replace("10 cases with a test", "11 cases with a test")
    path = tmp_path / "cases.md"
    path.write_text(text, encoding="utf-8")
    assert main(["--cases", str(path)]) == 1
    out = capsys.readouterr().out
    assert out.startswith("::error file=docs/test-cases.md,line=")
    assert "the line says 11 cases with a test, the tab has 10." in out
    assert out.rstrip().endswith("The desk could not read this. See the lines above.")


def test_an_empty_cases_file(tmp_path, capsys):
    path = tmp_path / "cases.md"
    path.write_text("", encoding="utf-8")
    assert main(["--cases", str(path)]) == 1
    assert "No tab was found." in capsys.readouterr().out


def test_a_missing_file(tmp_path, capsys):
    assert main(["--cases", str(tmp_path / "none.md")]) == 1
    assert "::error file=docs/test-cases.md::the file could not be read." in \
        capsys.readouterr().out
    assert main(["--nightly", str(tmp_path / "none.yml")]) == 1
    assert "::error file=.github/workflows/nightly.yml::the file could not be read." in \
        capsys.readouterr().out


def test_a_folder_and_a_file_that_is_not_utf8(tmp_path, capsys):
    assert main(["--cases", str(tmp_path)]) == 1
    assert "the file could not be read." in capsys.readouterr().out
    bad = tmp_path / "bad.md"
    bad.write_bytes(b"\xff\xfe\x00bad")
    assert main(["--nightly", str(bad)]) == 1
    assert "the file could not be read." in capsys.readouterr().out


def test_a_nightly_file_that_is_not_yaml(tmp_path, capsys):
    path = tmp_path / "nightly.yml"
    path.write_text("jobs: [unclosed\n  - : :", encoding="utf-8")
    assert main(["--nightly", str(path)]) == 1
    out = capsys.readouterr().out
    assert "::error file=.github/workflows/nightly.yml::the file is not YAML." in out
    assert "Traceback" not in out


def test_an_empty_nightly_file(tmp_path, capsys):
    path = tmp_path / "nightly.yml"
    path.write_text("", encoding="utf-8")
    assert main(["--nightly", str(path)]) == 1
    assert "the workflow has no jobs that the desk can read." in capsys.readouterr().out


def test_a_nightly_problem_is_an_annotation(tmp_path, capsys):
    wf = workflow()
    matrix(wf, "engines")["leg"].append("edge")
    path = tmp_path / "nightly.yml"
    path.write_text(yaml.safe_dump(wf), encoding="utf-8")
    assert main(["--nightly", str(path)]) == 1
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("::error file=.github/workflows/nightly.yml::the desk does not know")
    assert out[-1] == "The desk could not read this. See the lines above."


def test_percent_and_line_breaks_in_a_name_are_escaped(tmp_path, capsys):
    text = CASES.read_text(encoding="utf-8").replace("## Context", "## 100% Context", 1)
    text = text.replace("1 cases with a test", "2 cases with a test")
    path = tmp_path / "cases.md"
    path.write_text(text, encoding="utf-8")
    assert main(["--cases", str(path)]) == 1
    out = capsys.readouterr().out
    assert "100%25 Context" in out and "100% Context" not in out
    assert escape("a%b\r\nc\nd") == "a%25b%0D%0Ac%0Ad"


def test_each_file_alone_and_none(capsys):
    assert main(["--cases", str(CASES)]) == 0
    out = capsys.readouterr().out
    assert "3 tabs, 16 cases with a test, 4 with none." in out and "nightly.yml" not in out
    assert main(["--nightly", str(NIGHTLY)]) == 0
    out = capsys.readouterr().out
    assert out == "nightly.yml: 3 jobs, as the desk reads them.\n"



def test_no_file_given_is_an_error(capsys):
    assert main([]) == 1
    assert capsys.readouterr().out == "::error::no file was given to check.\n"


def test_kitdens_whole_document_and_nightly_pass(capsys):
    assert main(["--cases", str(WHOLE), "--nightly", str(NIGHTLY)]) == 0
    assert capsys.readouterr().out == ("9 tabs, 166 cases with a test, 30 with none.\n"
                                       "nightly.yml: 3 jobs, as the desk reads them.\n")


def test_windows_line_ends_read_as_the_desk_reads_them(tmp_path, capsys):
    data = WHOLE.read_bytes().replace(b"\n", b"\r\n")
    path = tmp_path / "cases.md"
    path.write_bytes(data)
    found, problems = desk_cases.read(data.decode())
    assert problems == [] and len(found["tabs"]) == 9
    assert main(["--cases", str(path)]) == 0
    assert capsys.readouterr().out == "9 tabs, 166 cases with a test, 30 with none.\n"


def test_old_mac_line_ends_are_red_as_on_the_desk(tmp_path, capsys):
    data = WHOLE.read_bytes().replace(b"\n", b"\r")
    path = tmp_path / "cases.md"
    path.write_bytes(data)
    assert desk_cases.index(data.decode()) is None
    assert main(["--cases", str(path)]) == 1
    assert capsys.readouterr().out == ("::error file=docs/test-cases.md,line=1::No tab was found.\n"
                                       "The desk could not read this. See the lines above.\n")


# --- the lists held together ---

def test_the_desks_lists_name_the_same_nightly_jobs():
    jobs = set(dict(desk.NIGHTLY)["nightly.yml"])
    assert set(desk_tests.TEST_STEPS) == jobs
    assert set(desk_tests.KINDS) == jobs
    assert jobs <= set(desk_post.MEANS)
