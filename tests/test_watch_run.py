import json
import logging
import subprocess
import sys
import types
from datetime import UTC, datetime

import pytest

import watch_run
import watch_trace
from watch_run import run_name, run_tasks
from watch_score import load_tasks
from watch_texts import TextsError, dataset_items, split_task, write_folder

LIST_TEXT = (
    "## Claude Code\n\n| What | Kind | Files | Seen in | macOS and Linux | Source |\n"
    "|---|---|---|---|---|---|\n"
    "| the `skillOverrides` key | key | `src/skills.py` | skills | same | guess |\n"
)
PIECE = {"id": "s#1", "client": "claude-code", "kind": "release", "version": "1",
         "url": "https://example.com", "text": "text", "source": "s", "key": "1", "hash": "h"}


class Fake:
    def __init__(self):
        self.pieces, self.texts = [], []

    def screen(self, piece, list_text, known_titles):
        self.pieces.append(piece["id"])
        self.texts.append(piece["text"])
        return [{"row": "the `skillOverrides` key", "title": "t", "changed": "c",
                 "user_gets": "u", "sure": False, "why": "w", "quote": piece["text"]}]

    def assess(self, change, row, files):
        self.files = sorted(files)
        return {"effect": "outdated", "severity": "minor", "sure": False, "user_gets": "u",
                "systems": "s",
                "why": "w", "title": "t"}

    def refute(self, finding, row, files):
        return False


def test_each_task_gets_its_own_input_and_a_findings_file(tmp_path):
    kitden, tasks, out = tmp_path / "kitden", tmp_path / "tasks", tmp_path / "out"
    (kitden / "docs").mkdir(parents=True)
    (kitden / "src").mkdir()
    (kitden / "docs/clients.md").write_text(LIST_TEXT)
    (kitden / "src/skills.py").write_text("x = 1\n")
    (tasks / "001-a").mkdir(parents=True)
    task = {"id": "001-a", "kind": "touched", "source": "s", "piece": PIECE,
            "expect": {"row": "the `skillOverrides` key", "effect": "outdated",
                      "severity": "minor"}}
    (tasks / "001-a/task.json").write_text(json.dumps(task))
    model = Fake()
    run_tasks(tasks, kitden, out, model, 10)
    found = json.loads((out / "001-a/findings.json").read_text())
    assert found["judged"] == ["s#1"]
    assert [f["row"] for f in found["findings"]] == ["the `skillOverrides` key"]
    assert model.files == ["src/skills.py"]


def setup(tmp_path, *tasks):
    kitden, folder, out = tmp_path / "kitden", tmp_path / "tasks", tmp_path / "out"
    (kitden / "docs").mkdir(parents=True)
    (kitden / "src").mkdir()
    (kitden / "docs/clients.md").write_text(LIST_TEXT)
    (kitden / "src/skills.py").write_text("x = 1\n")
    for t in tasks:
        (folder / t["id"]).mkdir(parents=True)
        (folder / t["id"] / "task.json").write_text(json.dumps(t))
    return kitden, folder, out


TOUCHED = {"id": "001-a", "kind": "touched", "source": "s", "piece": PIECE,
           "expect": {"row": "the `skillOverrides` key", "effect": "outdated",
                      "severity": "minor"}}
UNTOUCHED = {"id": "002-b", "kind": "untouched", "source": "s",
             "piece": {**PIECE, "id": "s#2"},
             "expect": {"row": None, "effect": None, "severity": None}}


class FakeLangfuse:
    """Records what the eval sends; runs the experiment the way the SDK does, in order."""

    def __init__(self, fail=None):
        self.fail, self.items, self.scores, self.created = fail, {}, [], []
        self.api = types.SimpleNamespace(datasets=types.SimpleNamespace(get=self.get))

    def get(self, dataset_name):
        if self.fail:
            raise self.fail
        raise LookupError("no dataset yet")

    def create_dataset(self, name, description):
        if self.fail:
            raise self.fail
        self.created.append(name)

    def create_dataset_item(self, dataset_name, id, input, expected_output, metadata):
        self.items[id] = types.SimpleNamespace(id=id, input=input,
                                               expected_output=expected_output,
                                               metadata=metadata)

    def get_dataset(self, name):
        if self.fail:
            raise self.fail
        return types.SimpleNamespace(items=[*self.items.values(),
                                            types.SimpleNamespace(id="gone")])

    def run_experiment(self, *, name, run_name, data, task, evaluators, max_concurrency,
                       metadata):
        self.run = (name, run_name, metadata, [i.id for i in data])
        for i, item in enumerate(data):
            try:
                out = task(item=item)
            except Exception as e:  # the SDK logs a failed item and goes on
                logging.getLogger("langfuse").error("Item %s failed: %s", i, e)
                continue
            for ev in evaluators:
                for e in ev(input=item.input, output=out, expected_output=item.expected_output,
                            metadata=item.metadata):
                    self.scores.append((item.id, e.name, e.value, e.data_type))

    def flush(self):
        pass


def fake_langfuse(monkeypatch, client):
    for name in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"):
        monkeypatch.setenv(name, "test")
    monkeypatch.setenv("GITHUB_SHA", "abc1234def")
    lf = types.ModuleType("langfuse")
    lf.get_client = lambda: client
    lf.Evaluation = lambda **kw: types.SimpleNamespace(**kw)
    lc = types.ModuleType("langfuse.langchain")
    lc.CallbackHandler = object
    monkeypatch.setitem(sys.modules, "langfuse", lf)
    monkeypatch.setitem(sys.modules, "langfuse.langchain", lc)
    watch_trace._handler.cache_clear()


def test_the_eval_asks_the_judge_for_the_rows_of_a_merged_finding(tmp_path, monkeypatch):
    asked = {}

    def judge(inp, model, max_calls, **kw):
        asked.update(kw)
        return {"judged": ["s#1"], "findings": [], "failed": []}

    monkeypatch.setattr(watch_run, "judge", judge)
    monkeypatch.setattr(watch_run, "build_task_input", lambda *a: {})
    watch_run.run_task({"id": "001-a", "piece": PIECE}, tmp_path, tmp_path / "out", None, 10)
    assert asked == {"merged_rows": True}


def test_dataset_items_come_from_the_task_files(tmp_path):
    _, folder, _ = setup(tmp_path, TOUCHED, UNTOUCHED)
    items = dataset_items(load_tasks(folder))
    assert items == [
        {"id": "001-a", "input": PIECE, "expected_output": TOUCHED["expect"],
         "metadata": {"id": "001-a", "kind": "touched", "source": "s"}},
        {"id": "002-b", "input": UNTOUCHED["piece"], "expected_output": UNTOUCHED["expect"],
         "metadata": {"id": "002-b", "kind": "untouched", "source": "s"}},
    ]


def test_the_run_name_has_the_model_the_short_commit_and_the_utc_time(monkeypatch):
    monkeypatch.setenv("GITHUB_SHA", "abc1234def")
    when = datetime(2026, 11, 11, 9, 5, tzinfo=UTC)
    assert run_name("gpt-6-luna", when) == "gpt-6-luna abc1234 2026-11-11T09:05Z"
    assert run_name("gpt-6-luna", when, 2) == "gpt-6-luna abc1234 2026-11-11T09:05Z run 2"


def test_with_keys_the_run_is_an_experiment_with_scores(tmp_path, monkeypatch):
    kitden, folder, out = setup(tmp_path, TOUCHED, UNTOUCHED)
    client = FakeLangfuse()
    fake_langfuse(monkeypatch, client)
    run_tasks(folder, kitden, out, Fake(), 10, "gpt-test")
    assert client.created == ["watch-eval"] and sorted(client.items) == ["001-a", "002-b"]
    name, rname, meta, ids = client.run
    assert name == "watch-eval" and rname.startswith("gpt-test abc1234 ")
    assert meta == {"model": "gpt-test", "commit": "abc1234def"} and ids == ["001-a", "002-b"]
    assert client.scores == [
        ("001-a", "found", 1, "BOOLEAN"), ("001-a", "severity_right", 1, "BOOLEAN"),
        ("001-a", "other_findings", 0, "NUMERIC"), ("001-a", "judge_failed", 0, "BOOLEAN"),
        ("002-b", "false_alarm", 1, "BOOLEAN"), ("002-b", "judge_failed", 0, "BOOLEAN"),
    ]
    assert (out / "001-a/findings.json").exists() and (out / "002-b/findings.json").exists()


def test_a_langfuse_failure_does_not_fail_the_run(tmp_path, monkeypatch, capsys):
    kitden, folder, out = setup(tmp_path, TOUCHED, UNTOUCHED)
    fake_langfuse(monkeypatch, FakeLangfuse(fail=ConnectionError("sk-test")))
    model = Fake()
    run_tasks(folder, kitden, out, model, 10, "gpt-test")
    assert model.pieces == ["s#1", "s#2"]
    assert (out / "002-b/findings.json").exists()
    err = capsys.readouterr().err
    assert "Langfuse failed: ConnectionError\n" in err and "sk-test" not in err


def test_without_keys_nothing_of_langfuse_is_imported(tmp_path, monkeypatch, capsys):
    for name in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setitem(sys.modules, "langfuse", None)
    kitden, folder, out = setup(tmp_path, TOUCHED)
    run_tasks(folder, kitden, out, Fake(), 10, "gpt-test")
    assert (out / "001-a/findings.json").exists()
    assert "langfuse" not in capsys.readouterr().err


def test_a_task_that_raises_runs_twice_at_most_and_still_fails_the_run(tmp_path, monkeypatch,
                                                                         capsys):
    kitden, folder, out = setup(tmp_path, TOUCHED, UNTOUCHED)
    fake_langfuse(monkeypatch, FakeLangfuse())
    real, tries = watch_run.build_task_input, []

    def build(piece, kitden, commit=None):
        tries.append(piece["id"])
        if piece["id"] == "s#2":
            raise RuntimeError("clone text sk-test")
        return real(piece, kitden, commit)

    monkeypatch.setattr(watch_run, "build_task_input", build)
    model = Fake()
    with pytest.raises(RuntimeError):
        run_tasks(folder, kitden, out, model, 10, "gpt-test")
    assert tries == ["s#1", "s#2", "s#2"] and model.pieces == ["s#1"]
    assert (out / "001-a/findings.json").exists()
    assert "sk-test" not in capsys.readouterr().err


def test_several_runs_go_to_their_own_folders_and_experiments(tmp_path, monkeypatch):
    kitden, folder, out = setup(tmp_path, TOUCHED, UNTOUCHED)
    client = FakeLangfuse()
    fake_langfuse(monkeypatch, client)
    model = Fake()
    run_tasks(folder, kitden, out, model, 10, "gpt-test", runs=2)
    assert model.pieces == ["s#1", "s#2", "s#1", "s#2"]
    for n in (1, 2):
        assert (out / f"run-{n}/001-a/findings.json").exists()
    assert not (out / "001-a").exists() and client.run[1].endswith(" run 2")


def git(folder, *args):
    subprocess.run(["git", "-C", str(folder), *args], check=True, capture_output=True)


def test_a_pinned_task_reads_kitden_as_it_was_at_its_commit(tmp_path):
    kitden = tmp_path / "kitden"
    (kitden / "docs").mkdir(parents=True)
    (kitden / "src").mkdir()
    (kitden / "docs/clients.md").write_text(LIST_TEXT)
    (kitden / "src/skills.py").write_text("old = 1\n")
    git(kitden, "init", "-q")
    git(kitden, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "a", "--allow-empty")
    git(kitden, "add", "-A")
    git(kitden, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "b")
    git(kitden, "tag", "v1")
    pinned = subprocess.run(["git", "-C", str(kitden), "rev-parse", "HEAD"], check=True,
                            capture_output=True, text=True).stdout.strip()
    (kitden / "src/skills.py").write_text("new = 2\n")
    git(kitden, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "c")
    inp = watch_run.build_task_input(PIECE, kitden, pinned)
    assert inp["files"]["src/skills.py"] == {"text": "old = 1\n", "same_in_release": True}
    assert inp["release"] == "v1" and inp["list"] == LIST_TEXT
    unpinned = watch_run.build_task_input(PIECE, kitden)
    assert unpinned["files"]["src/skills.py"]["text"] == "new = 2\n"


def split_setup(tmp_path, *tasks):
    """The tasks written without their text; the texts in their own folder."""
    kitden, folder, out = setup(tmp_path, *(split_task(t)[0] for t in tasks))
    texts = tmp_path / "texts"
    write_folder(texts, {t["id"]: t["piece"]["text"] for t in tasks})
    return kitden, folder, out, texts


ONE = {**TOUCHED, "piece": {**PIECE, "text": "one note"}}
TWO = {**UNTOUCHED, "piece": {**UNTOUCHED["piece"], "text": "two note"}}


def test_run_reads_the_texts_from_the_folder_before_any_model_call(tmp_path):
    kitden, folder, out, texts = split_setup(tmp_path, ONE, TWO)
    assert "text" not in load_tasks(folder)[0]["piece"]
    model = Fake()
    run_tasks(folder, kitden, out, model, 10, texts=str(texts))
    assert model.pieces == ["s#1", "s#2"] and model.texts == ["one note", "two note"]
    assert (out / "001-a/findings.json").exists() and (out / "002-b/findings.json").exists()


def test_a_missing_text_stops_the_run_before_any_model_call(tmp_path):
    kitden, folder, out, texts = split_setup(tmp_path, ONE, TWO)
    (texts / "002-b.json").unlink()
    model = Fake()
    with pytest.raises(TextsError, match="no text for 002-b"):
        run_tasks(folder, kitden, out, model, 10, texts=str(texts))
    assert model.pieces == [] and not list(tmp_path.rglob("findings.json"))


def test_main_with_langfuse_texts_and_no_keys_exits_1_with_one_line(tmp_path, monkeypatch,
                                                                     capsys):
    kitden, folder, out, _ = split_setup(tmp_path, ONE)
    model = Fake()
    model.name = "gpt-test"
    monkeypatch.setenv("WATCH_MODEL", "gpt-test")
    monkeypatch.setattr(watch_run, "chat_model", lambda name: model)
    monkeypatch.setattr(sys, "argv", ["watch_run.py", "--kitden", str(kitden), "--tasks",
                                      str(folder), "--out", str(out), "--texts", "langfuse"])
    with pytest.raises(SystemExit) as stop:
        watch_run.main()
    assert stop.value.code == 1 and model.pieces == []
    assert capsys.readouterr().err == "Langfuse keys are not set\n"


def test_a_changed_text_stops_the_run_before_any_model_call(tmp_path):
    kitden, folder, out, texts = split_setup(tmp_path, ONE, TWO)
    write_folder(texts, {"002-b": "two note, edited"})
    model = Fake()
    with pytest.raises(TextsError, match="a text other than its text_sha256 for 002-b"):
        run_tasks(folder, kitden, out, model, 10, texts=str(texts))
    assert model.pieces == [] and not list(tmp_path.rglob("findings.json"))
