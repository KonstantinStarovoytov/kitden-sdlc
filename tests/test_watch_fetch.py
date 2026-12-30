import copy
import hashlib
import itertools
import json
from datetime import date, timedelta

import pytest

import watch_fetch
from doc_address import load_hosts, page_of
from watch_feed import ADDRESS_MAX, COUNTS, KEEP_DAYS, Entry, page_key
from watch_fetch import (
    DOC_FORMAT,
    FAIL_DAYS,
    FEED_PAGES_MAX,
    FEED_PIECES_MAX,
    HEADING_CHARS,
    HEADINGS_MAX,
    PIECE_CHARS,
    PIECES_MAX,
    TAKEN_MAX,
    WAIT_MAX,
    _moved_item,
    build_input,
    plan_feed,
    plan_moved,
    plan_run,
    read_or_none,
)
from watch_pages import Section, sections
from watch_route import week_of

META = {"s": {"client": "codex", "kind": "release", "url": "https://x/s"}}
EMPTY = {"fails": {}, "kept": [], "urgent": {"week": "", "count": 0}, "doc_format": DOC_FORMAT}
DOC_META = {
    "https://d": {"client": "cursor", "kind": "doc", "url": "https://d"},
    "r": {"client": "codex", "kind": "release", "url": "https://x/r"},
}


def old(sources, **extra):
    return {"sources": sources, **EMPTY, **extra}


def test_first_run_fills_and_makes_no_pieces():
    pieces, state = plan_run(None, {"s": [Section("1.0", "t", "h")]}, META)
    assert pieces == [] and state["sources"]["s"] == {"1.0": "h"}
    assert state["summary_week"] == "" and state["tries"] == {}
    assert state["doc_format"] == DOC_FORMAT == 2


def test_source_new_to_memory_makes_no_pieces():
    pieces, state = plan_run(old({"o": {}}), {"s": [Section("1.0", "t", "h")]}, META)
    assert pieces == [] and state["sources"]["s"] == {"1.0": "h"}


def test_new_section_is_a_piece_and_not_yet_seen():
    pieces, state = plan_run(
        old({"s": {"1.0": "h"}}),
        {"s": [Section("1.1", "t2", "h2"), Section("1.0", "t", "h")]},
        META,
    )
    assert [p["id"] for p in pieces] == ["s#1.1"]
    assert pieces[0]["version"] == "1.1" and pieces[0]["client"] == "codex"
    assert "1.1" not in state["sources"]["s"]


def test_changed_hash_is_a_piece_and_text_is_cut():
    long = "x" * (PIECE_CHARS + 5)
    pieces, state = plan_run(old({"s": {"1.0": "h"}}), {"s": [Section("1.0", long, "new")]}, META)
    assert len(pieces) == 1 and len(pieces[0]["text"]) == PIECE_CHARS
    assert state["sources"]["s"]["1.0"] == "h"


def test_vanished_section_stays_in_state():
    got = {"s": [Section("1.0", "t", "h")]}
    _, state = plan_run(old({"s": {"1.0": "h", "0.9": "g"}}), got, META)
    assert state["sources"]["s"] == {"1.0": "h", "0.9": "g"}


def test_pieces_are_capped_releases_first_then_docs():
    meta = {
        "d": {"client": "cursor", "kind": "doc", "url": "https://d"},
        "s": {"client": "codex", "kind": "release", "url": "https://x/s"},
    }
    many = [Section(str(i), "t", "h") for i in range(PIECES_MAX)]
    state = old({"d": {}, "s": {}})
    pieces, _ = plan_run(state, {"d": many[:3], "s": many}, meta)
    assert len(pieces) == PIECES_MAX
    assert all(p["source"] == "s" for p in pieces)
    assert pieces[0]["kind"] == "release"
    doc, _ = plan_run(state, {"d": many[:3], "s": []}, meta)
    assert doc[0]["kind"] == "doc" and doc[0]["version"] == "" and doc[0]["url"] == "https://d"


def test_third_failed_day_is_kept_once():
    _, state = plan_run(old({"s": {}}, fails={"s": 2}), {"s": None}, META)
    assert state["fails"]["s"] == FAIL_DAYS and len(state["kept"]) == 1
    item = state["kept"][0]
    assert item["title"] == "Cannot read s for 3 days"
    assert (item["effect"], item["severity"], item["sure"]) == ("unknown", "medium", True)
    assert item["unread"] is True  # one line of the summary names it, by its site
    _, again = plan_run(state, {"s": None}, META)
    assert len(again["kept"]) == 1


def test_unreadable_source_does_not_stop_others_and_reset_on_success():
    meta = {**META, "t": {"client": "cursor", "kind": "doc", "url": "https://t"}}
    pieces, state = plan_run(
        old({"s": {}, "t": {}}, fails={"t": 2}),
        {"s": None, "t": [Section("a", "t", "h")]},
        meta,
    )
    assert state["fails"] == {"s": 1, "t": 0} and [p["id"] for p in pieces] == ["t#a"]


def test_build_input_reads_files_and_titles(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src/a.py").write_text("hello")
    fake = {"src/a.py": True}
    out = build_input([], tmp_path, "LIST", ["src/a.py", "src/missing.py"],
                      lambda f: fake[f], "v1", ["t1"], {"kept": [{"title": "k"}]})
    assert out["files"] == {"src/a.py": {"text": "hello", "same_in_release": True}}
    assert out["known_titles"] == ["t1", "k"] and out["release"] == "v1"
    json.dumps(out)


def test_build_input_knows_the_titles_a_summary_showed(tmp_path):
    state = {"kept": [{"title": "k"}], "shown": [{"title": "s"}]}
    out = build_input([], tmp_path, "LIST", [], bool, "v1", ["t1"], state)
    assert out["known_titles"] == ["t1", "k", "s"]


def test_failed_source_says_its_id_and_error_type_only(capsys):
    def reader(address):
        raise TimeoutError("secret detail")

    assert read_or_none("https://d", reader, "https://d") is None
    err = capsys.readouterr().err
    assert "https://d" in err and "TimeoutError" in err and "secret detail" not in err


def test_read_passes_the_split_tag_of_a_page_source(monkeypatch):
    html = ("<article><header><h1>A</h1></header>a</article>"
            "<article><header><h1>B</h1></header>b</article>")
    monkeypatch.setattr(watch_fetch, "get", lambda url: (html, "text/html"))
    src = {"id": "c", "kind": "page", "url": "https://c", "level": 2, "split": "article"}
    assert [s.key for s in watch_fetch._read(src)] == ["A", "B"]


def html_era(**extra):
    state = old({
        "https://d": {"Search the docs": "h1", "Suggested": "h2", "Install": "h3"},
        "r": {"1.0": "h"},
    }, **extra)
    del state["doc_format"]
    return state


def test_doc_pages_fill_again_quietly_after_the_switch_to_markdown():
    fetched = {
        "https://d": [Section("Install", "t", "m1"), Section("Remove", "t", "m2")],
        "r": [Section("1.1", "t", "h2"), Section("1.0", "t", "h")],
    }
    pieces, state = plan_run(html_era(), fetched, DOC_META)
    assert [p["id"] for p in pieces] == ["r#1.1"]
    assert state["sources"]["https://d"] == {"Install": "m1", "Remove": "m2"}
    assert state["sources"]["r"] == {"1.0": "h"}
    assert state["fails"]["https://d"] == 0
    assert state["doc_format"] == DOC_FORMAT


def test_a_lower_doc_format_also_fills_again():
    fetched = {"https://d": [Section("Install", "t", "m1")], "r": [Section("1.0", "t", "h")]}
    pieces, state = plan_run(html_era(doc_format=1), fetched, DOC_META)
    assert pieces == [] and state["sources"]["https://d"] == {"Install": "m1"}
    assert state["doc_format"] == DOC_FORMAT


def test_an_unread_doc_page_loses_its_old_hashes_and_fills_on_its_next_read():
    pieces, state = plan_run(html_era(), {"https://d": None, "r": None}, DOC_META)
    assert "https://d" not in state["sources"] and state["sources"]["r"] == {"1.0": "h"}
    assert state["fails"] == {"https://d": 1, "r": 1}
    assert state["doc_format"] == DOC_FORMAT
    pieces, state = plan_run(
        state, {"https://d": [Section("Install", "t", "m1")], "r": None}, DOC_META
    )
    assert pieces == [] and state["sources"]["https://d"] == {"Install": "m1"}


def test_no_html_era_key_survives_for_a_page_that_left_the_list():
    state = html_era()
    state["sources"]["https://gone"] = {"Search the docs": "h9"}
    _, new = plan_run(state, {"https://d": [], "r": []}, DOC_META)
    assert set(new["sources"]) == {"https://d", "r"}


def test_after_the_refill_a_changed_doc_section_is_a_piece_again():
    _, state = plan_run(html_era(), {"https://d": [Section("Install", "t", "m1")]}, DOC_META)
    pieces, _ = plan_run(state, {"https://d": [Section("Install", "t", "m9")]}, DOC_META)
    assert [p["id"] for p in pieces] == ["https://d#Install"]


def test_a_doc_page_is_read_through_get_doc_with_the_given_hosts(monkeypatch):
    seen = []

    def fake_get_doc(address, hosts):
        seen.append((address, hosts))
        return "# Install\nmade-up text\n", "text/markdown", address + ".md"

    monkeypatch.setattr(watch_fetch, "get_doc", fake_get_doc)
    hosts = [("docs.example.com", "/a/")]
    got = watch_fetch._read_doc("https://docs.example.com/a/b", hosts)
    assert [s.key for s in got] == ["Install"]
    assert seen == [("https://docs.example.com/a/b", hosts)]


def test_a_failed_doc_read_counts_as_an_unread_source(monkeypatch):
    def fake_get_doc(address, hosts):
        raise TimeoutError("timed out")

    monkeypatch.setattr(watch_fetch, "get_doc", fake_get_doc)
    address = "https://docs.example.com/a/b"

    def reader(u):
        return watch_fetch._read_doc(u, [])

    assert watch_fetch.read_or_none(address, reader, address) is None


MANIFEST_META = {
    **META,
    "m": {"kind": "manifest", "url": "https://raw.example.com/manifest.json"},
}


def test_a_read_manifest_makes_no_piece_and_no_sources_entry():
    fetched = {"s": [Section("1.0", "t", "h")], "m": {"https://docs.example.com/a/b.md"}}
    pieces, state = plan_run(old({"s": {"1.0": "h"}}, fails={"m": 2}), fetched, MANIFEST_META)
    assert pieces == [] and "m" not in state["sources"]
    assert state["fails"] == {"s": 0, "m": 0}


def test_an_unread_manifest_counts_in_fails_and_its_third_day_has_no_client():
    _, state = plan_run(old({"s": {}}, fails={"m": 2}), {"s": [], "m": None}, MANIFEST_META)
    assert state["fails"]["m"] == FAIL_DAYS and "m" not in state["sources"]
    [item] = state["kept"]
    assert item["title"] == "Cannot read m for 3 days" and item["client"] == ""
    assert item["url"] == "https://raw.example.com/manifest.json"


HOSTS = [("docs.example.com", "/a/")]
WEEK = "2026-W46"
GONE = "https://docs.example.com/a/gone"
LOST = "https://docs.example.com/a/lost"
NEAR = "https://docs.example.com/a/old/near"
HERE = "https://docs.example.com/a/here"
NEW_NEAR = "https://docs.example.com/a/new/near"
PAGES = {GONE: "codex", LOST: "cursor", NEAR: "claude-code",
         "https://docs.example.com/a/kept": "codex"}
MANIFEST = {"https://docs.example.com/a/kept.md", NEW_NEAR + ".md"}


def locate(address):
    return HERE if address == GONE else None


def week_state(**extra):
    return {"kept": [], "fails": {}, "sources": {}, **extra}


def test_a_new_week_puts_each_verdict_into_kept_once():
    state = plan_moved(week_state(), MANIFEST, PAGES, HOSTS, locate, WEEK)
    titles = [k["title"] for k in state["kept"]]
    assert titles == [f"{GONE} moved", f"{LOST} was not found", f"{NEAR} may have moved"]
    for item, client in zip(state["kept"], ["codex", "cursor", "claude-code"], strict=True):
        assert (item["effect"], item["severity"]) == ("outdated", "minor")
        assert item["client"] == client and item["version"] == "" and item["files"] == []
        assert item["url"] in PAGES
        assert "not in Agent Docs" in item["changed"]
    gone, lost, near = state["kept"]
    assert HERE in gone["changed"] and HERE in gone["fix"]
    assert NEW_NEAR in near["changed"] and NEW_NEAR in near["fix"]
    assert state["moved"] == {"week": WEEK, "told": {LOST: "", NEAR: NEW_NEAR}}


def test_each_title_is_under_80_characters_for_a_60_character_address():
    address = "https://docs.example.com/a/" + "x" * 33
    assert len(address) == 60
    for verdict, to in (("moved", HERE), ("maybe", NEW_NEAR), ("absent", "")):
        item = _moved_item({"address": address, "client": "codex", "verdict": verdict,
                            "to": to})
        assert len(item["title"]) < 80 and item["title"].startswith(address)


def test_absent_and_maybe_already_told_are_not_said_again():
    told = {LOST: "", NEAR: NEW_NEAR}
    state = plan_moved(week_state(moved={"week": "2026-W45", "told": told}),
                       MANIFEST, PAGES, HOSTS, locate, WEEK)
    assert [k["title"] for k in state["kept"]] == [f"{GONE} moved"]
    assert state["moved"] == {"week": WEEK, "told": told}


def test_a_maybe_is_said_again_when_its_new_address_differs():
    told = {LOST: "", NEAR: "https://docs.example.com/a/other/near"}
    state = plan_moved(week_state(moved={"week": "2026-W45", "told": told}),
                       MANIFEST, PAGES, HOSTS, locate, WEEK)
    assert [k["url"] for k in state["kept"]] == [GONE, NEAR]
    assert state["moved"]["told"] == {LOST: "", NEAR: NEW_NEAR}


def test_moved_is_said_again_in_a_new_week():
    first = plan_moved(week_state(), MANIFEST, PAGES, HOSTS, locate, "2026-W45")
    again = plan_moved({**first, "kept": []}, MANIFEST, PAGES, HOSTS, locate, WEEK)
    assert [k["url"] for k in again["kept"]] == [GONE]


def test_an_address_that_left_the_list_is_forgotten():
    told = {LOST: "", "https://docs.example.com/a/left": ""}
    state = plan_moved(week_state(moved={"week": "2026-W45", "told": told}),
                       MANIFEST, PAGES, HOSTS, locate, WEEK)
    assert state["moved"]["told"] == {LOST: "", NEAR: NEW_NEAR}


def test_the_same_week_twice_makes_nothing_and_asks_nothing():
    calls = []

    def counting(address):
        calls.append(address)
        return locate(address)

    state = plan_moved(week_state(moved={"week": WEEK, "told": {}}),
                       MANIFEST, PAGES, HOSTS, counting, WEEK)
    assert state["kept"] == [] and calls == []
    assert state["moved"] == {"week": WEEK, "told": {}}


def test_a_title_already_kept_is_not_added_again():
    title = f"{GONE} moved"
    state = plan_moved(week_state(kept=[{"title": title}]), MANIFEST, PAGES, HOSTS, locate, WEEK)
    assert [k["title"] for k in state["kept"]].count(title) == 1


def test_an_unread_manifest_makes_no_moved_items_and_leaves_the_week_open():
    before = {"week": "2026-W45", "told": {LOST: ""}}
    state = plan_moved(week_state(moved=before), None, PAGES, HOSTS, locate, WEEK)
    assert state["kept"] == [] and state["moved"] == before


def test_one_failed_locate_does_not_stop_the_check():
    def broken(address):
        if address == GONE:
            raise TimeoutError("timed out")
        return None

    state = plan_moved(week_state(), MANIFEST, PAGES, HOSTS, broken, WEEK)
    assert len(state["kept"]) == 3
    assert f"{GONE} was not found" in [k["title"] for k in state["kept"]]


def test_plan_moved_does_not_change_its_input():
    before = week_state()
    plan_moved(before, MANIFEST, PAGES, HOSTS, locate, WEEK)
    assert before == week_state()


def test_an_item_of_each_verdict_renders_in_the_summary():
    from datetime import date

    from watch_post import render_summary

    state = plan_moved(week_state(), MANIFEST, PAGES, HOSTS, locate, WEEK)
    _, body, full = render_summary(state["kept"], date(2026, 11, 16))
    assert full == [] and body.count("· outdated ·") == 3
    for item in state["kept"]:
        assert item["title"] in body
    assert "Update the row in `docs/clients.md`" in body


def test_the_manifest_is_read_with_get_and_gives_its_addresses(monkeypatch):
    seen = []

    def fake_get(url, limit=None):
        seen.append((url, limit))
        return '{"documents": {"https://docs.example.com/a/b.md": {}}}', "text/plain"

    monkeypatch.setattr(watch_fetch, "get", fake_get)
    src = {"id": "m", "kind": "manifest", "url": "https://raw.example.com/m.json"}
    assert watch_fetch.read_manifest(src) == {"https://docs.example.com/a/b.md"}
    assert seen == [("https://raw.example.com/m.json", watch_fetch.MANIFEST_MAX)]
    assert watch_fetch.MANIFEST_MAX == 5 * 1024 * 1024


def test_a_manifest_of_the_wrong_shape_counts_as_unread(monkeypatch):
    monkeypatch.setattr(watch_fetch, "get", lambda url, limit=None: ("[]", "text/plain"))
    src = {"id": "m", "kind": "manifest", "url": "https://raw.example.com/m.json"}
    assert read_or_none("m", watch_fetch.read_manifest, src) is None


def test_the_config_has_the_manifest_with_no_client():
    from pathlib import Path

    from watch_pages import load_sources

    config = Path(__file__).parents[1] / "config/watch-sources.yml"
    [src] = [s for s in load_sources(config) if s["kind"] == "manifest"]
    assert src == {"id": "agent-docs-manifest", "kind": "manifest", "url": (
        "https://raw.githubusercontent.com/KonstantinStarovoytov/agent-docs/main/"
        "data/manifests/agent_docs_hybrid_v1.json")}


def test_a_manifest_over_the_cap_counts_as_unread(monkeypatch):
    def too_big(url, limit=None):
        raise ValueError(f"the body is over {limit} bytes")

    monkeypatch.setattr(watch_fetch, "get", too_big)
    src = {"id": "m", "kind": "manifest", "url": "https://raw.example.com/m.json"}
    assert read_or_none("m", watch_fetch.read_manifest, src) is None


# One time budget for the doc pages of a run (Review Focus 10)

DOCS = [f"https://docs.example.com/a/page{n}" for n in range(1, 6)]
# Made-up rows: no fact about a real client.
BUDGET_LIST = "## Codex\n\n| What | Kind | Files | Seen in | macOS and Linux | Source |\n" + \
    "|---|---|---|---|---|---|\n" + "".join(
        f"| `zork{n}` | key | `src/a.py` | scan | same | {page} |\n"
        for n, page in enumerate(DOCS, 1))
BUDGET_SOURCES = "- {id: r, client: codex, kind: github-releases, repo: o/r}\n"


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def budget_state():
    return old({"r": {"1.0": "h"}, **{page: {"Install": f"old-{page}"} for page in DOCS}},
               fails={DOCS[4]: 2})


def rule_text(address, n=0):
    """A made-up rule page: one section, its hash fixed by the address and `n`."""
    return [Section("Rule", "made-up rule text planted-rule", f"rule-{address}-{n}")]


def fetch_run(tmp_path, monkeypatch, capsys, release_seconds=0, slow_after=None, state=None,
              sources=BUDGET_SOURCES, release=None, entries=None, feed_pages=None,
              feed_mode="live", ended_at=None, rules="", rule_page=None, list_text=None):
    """main() on a list of five doc pages, every read a fake, with `state` as the memory
    (budget_state() when None) and WATCH_FEED set to `feed_mode` (unset when None). The
    release read takes `release_seconds` and gives `release` (one known section when None);
    the clock jumps past the budget during page read number `slow_after`, doc, rule and feed
    pages counted together. The feed gives `entries`, or raises it when it is an exception; a
    feed page gives its sections in `feed_pages`, read from the address in `ended_at` (itself
    when not there). `rules` is the text of docs/platform-rules.md, and `rule_page(address)`
    gives a rule page's sections (rule_text when None), or raises. `list_text` is Kitden's list
    (BUDGET_LIST when None). Gives the output, stderr (without the line of facts, which is
    under "facts"), the pages read, and the meta and fetched plan_run got (and the weeks
    plan_moved was called for, under "moved"; the `pieces` output, under "output"; the shadow
    file's rows, under "shadow", when there is one)."""
    clock = Clock()
    (tmp_path / "kitden/docs").mkdir(parents=True, exist_ok=True)
    (tmp_path / "kitden/docs/clients.md").write_text(list_text or BUDGET_LIST)
    (tmp_path / "platform-rules.md").write_text(rules)
    monkeypatch.setattr(watch_fetch, "RULES_FILE", tmp_path / "platform-rules.md")
    (tmp_path / "sources.yml").write_text(sources)
    (tmp_path / "titles.json").write_text("[]")
    (tmp_path / "feed-shadow.json").unlink(missing_ok=True)
    (tmp_path / "github-output").write_text("")
    if feed_mode is None:
        monkeypatch.delenv("WATCH_FEED", raising=False)
    else:
        monkeypatch.setenv("WATCH_FEED", feed_mode)
    state = budget_state() if state is None else state
    (tmp_path / "state.json").write_text(json.dumps(state))
    read = []
    feed_pages = feed_pages or {}

    def fake_read(source):
        clock.now += release_seconds
        return [Section("1.0", "t", "h")] if release is None else release

    def fake_read_doc(address, hosts):
        read.append(address)
        if len(read) == slow_after:
            clock.now += watch_fetch.PAGES_SECONDS + 1
        if address in feed_pages:
            return feed_pages[address]
        return [Section("Install", "t", f"old-{address}")]

    def fake_read_rule_page(address, hosts):
        read.append(address)
        if len(read) == slow_after:
            clock.now += watch_fetch.PAGES_SECONDS + 1
        return (rule_page or rule_text)(address)

    def fake_read_feed(source, today):
        planned["feed_day"] = today
        if isinstance(entries, Exception):
            raise entries
        return entries or []

    planned = {"moved": []}

    def spy(state, fetched, meta):
        planned.update(fetched=dict(fetched), meta=dict(meta))
        return plan_run(state, fetched, meta)

    def moved_spy(state, manifest, pages, hosts, locate, week):
        planned["moved"].append(week)
        return plan_moved(state, manifest, pages, hosts, lambda address: None, week)

    class Done:
        stdout, returncode = "v1", 0

    monkeypatch.setattr(watch_fetch, "_read", fake_read)
    monkeypatch.setattr(watch_fetch, "_read_doc", fake_read_doc)
    monkeypatch.setattr(watch_fetch, "read_rule_page", fake_read_rule_page)
    monkeypatch.setattr(watch_fetch, "_read_feed_page", lambda address, hosts: (
        fake_read_doc(address, hosts), (ended_at or {}).get(address, address)))
    monkeypatch.setattr(watch_fetch, "read_feed", fake_read_feed)
    monkeypatch.setattr(watch_fetch, "read_manifest", lambda source: set())
    monkeypatch.setattr(watch_fetch, "plan_run", spy)
    monkeypatch.setattr(watch_fetch, "plan_moved", moved_spy)
    monkeypatch.setattr(watch_fetch, "_git", lambda kitden, *args: Done())
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "github-output"))
    watch_fetch.main([
        "--sources", str(tmp_path / "sources.yml"), "--kitden", str(tmp_path / "kitden"),
        "--state", str(tmp_path / "state.json"), "--titles", str(tmp_path / "titles.json"),
        "--out", str(tmp_path / "out.json")], clock=clock)
    out = json.loads((tmp_path / "out.json").read_text())
    planned["output"] = (tmp_path / "github-output").read_text()
    if (tmp_path / "feed-shadow.json").exists():
        planned["shadow"] = json.loads((tmp_path / "feed-shadow.json").read_text())
    lines = capsys.readouterr().err.splitlines(keepends=True)
    planned["facts"] = [line for line in lines if line.startswith(FACTS_LINE)]
    planned["out_text"] = (tmp_path / "out.json").read_text()
    err = "".join(line for line in lines if not line.startswith(FACTS_LINE))
    return out, err, read, planned


FACTS_LINE = "Facts with a page and a date:"


def test_the_page_budget_is_seven_minutes():
    assert watch_fetch.PAGES_SECONDS == 420


def test_a_budget_is_left_until_its_seconds_have_passed():
    clock = Clock()
    budget = watch_fetch.Budget(10, clock=clock)
    assert budget.left()
    clock.now += 9.9
    assert budget.left()
    clock.now += 0.1
    assert not budget.left()
    assert not watch_fetch.Budget(0, clock=clock).left()


def test_a_budget_counts_from_when_it_is_made():
    clock = Clock()
    clock.now = 5000.0
    budget = watch_fetch.Budget(10, clock=clock)
    clock.now += 5
    assert budget.left()


def test_on_time_every_doc_page_is_read_and_nothing_is_said(tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys)
    assert read == DOCS
    assert set(DOCS) <= set(planned["meta"]) and set(DOCS) <= set(planned["fetched"])
    assert err == ""


def test_pages_after_the_budget_are_not_read_and_keep_their_hashes(
        tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, slow_after=3)
    assert read == DOCS[:3]
    for page in DOCS[3:]:
        assert page not in planned["meta"] and page not in planned["fetched"]
    state = out["state"]
    # Not failed reads: no fail is counted, no "Cannot read" item, the hashes stay.
    assert state["fails"] == {"r": 0, **{page: 0 for page in DOCS[:3]}, DOCS[4]: 2}
    assert not [k for k in state["kept"] if k["title"].startswith("Cannot read")]
    assert state["sources"] == {"r": {"1.0": "h"},
                                **{page: {"Install": f"old-{page}"} for page in DOCS}}
    assert out["pieces"] == []


def test_a_read_already_started_is_not_cut_short(tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, slow_after=3)
    # The clock jumped during the third read: that read still counts.
    assert planned["fetched"][DOCS[2]] == [Section("Install", "t", f"old-{DOCS[2]}")]
    assert out["state"]["fails"][DOCS[2]] == 0


def test_one_line_says_how_many_pages_wait_for_tomorrow(tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, slow_after=3)
    [line] = err.splitlines()
    assert "420 seconds" in line and line.endswith("left for tomorrow: 2.")
    assert not [page for page in DOCS if page in err]


def test_the_budget_starts_at_the_first_doc_page(tmp_path, monkeypatch, capsys):
    seconds = 2 * watch_fetch.PAGES_SECONDS
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, release_seconds=seconds)
    assert read == DOCS and err == ""


# Where the pages start, and pages left unread for lack of time


def runs(tmp_path, monkeypatch, capsys, count, slow_after):
    """`count` runs of main(), each on the memory the one before wrote."""
    state, done = None, []
    for _ in range(count):
        out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys,
                                            slow_after=slow_after, state=state)
        state = out["state"]
        done.append((read, state))
    return done


def test_a_run_starts_where_the_last_one_ran_out_of_time(tmp_path, monkeypatch, capsys):
    done = runs(tmp_path, monkeypatch, capsys, 3, slow_after=2)
    assert [read for read, _ in done] == [DOCS[0:2], DOCS[2:4], [DOCS[4], DOCS[0]]]
    assert [state["page_start"] for _, state in done] == [2, 4, 1]
    assert {page for read, _ in done for page in read} == set(DOCS)


def test_on_time_the_start_stays_and_nothing_is_skipped(tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys,
                                        state={**budget_state(), "page_start": 3})
    assert read == DOCS[3:] + DOCS[:3]
    assert out["state"]["page_start"] == 3 and out["state"]["skips"] == {}


def test_the_pages_are_read_in_sorted_order_from_the_start():
    pages = {"https://d/b": "codex", "https://d/c": "cursor", "https://d/a": "codex"}
    assert watch_fetch.page_order(None, pages) == ["https://d/a", "https://d/b", "https://d/c"]
    assert watch_fetch.page_order({"page_start": 1}, pages) == [
        "https://d/b", "https://d/c", "https://d/a"]
    assert watch_fetch.page_order({"page_start": 7}, pages)[0] == "https://d/b"  # 7 % 3


@pytest.mark.parametrize("start", ["2", None, 1.5, True, [1]])
def test_a_start_that_is_not_a_whole_number_starts_at_the_first_page(start):
    pages = {"https://d/b": "codex", "https://d/a": "codex"}
    assert watch_fetch.page_order({"page_start": start}, pages)[0] == "https://d/a"


def test_no_doc_page_reads_nothing_and_starts_at_0():
    assert watch_fetch.page_order({"page_start": 4}, {}) == []
    state = watch_fetch.plan_skips(old({}, page_start=4), {}, 0)
    assert state["page_start"] == 0 and state["skips"] == {}


def out_of_time(count):
    pages = "1 doc page was" if count == 1 else f"{count} doc pages were"
    return f"{pages} not read for {FAIL_DAYS} runs: out of time"


def test_the_third_skipped_run_in_a_row_makes_one_item_for_its_pages(
        tmp_path, monkeypatch, capsys):
    # One page a run: DOCS[3] and DOCS[4] are left out of the first three runs.
    done = runs(tmp_path, monkeypatch, capsys, 4, slow_after=1)
    _, third = done[2]
    assert third["skips"] == {DOCS[3]: 3, DOCS[4]: 3, DOCS[0]: 2, DOCS[1]: 1}
    [item] = third["kept"]
    assert item["title"] == out_of_time(2)
    assert (item["effect"], item["severity"], item["sure"]) == ("unknown", "medium", True)
    assert item["client"] == "codex" and item["url"] == ""
    assert f"`{DOCS[3]}`, `{DOCS[4]}`" in item["changed"]
    assert DOCS[0] not in item["changed"]
    _, fourth = done[3]
    # DOCS[4] is on its fourth run: not said again. DOCS[0] reaches its third.
    assert [k["title"] for k in fourth["kept"]] == [out_of_time(2), out_of_time(1)]
    new = fourth["kept"][1]
    assert DOCS[0] in new["changed"] and DOCS[4] not in new["changed"]
    assert all(fourth["fails"].get(page, 0) == 0 for page in DOCS[:4])


def test_a_page_read_resets_its_skips(tmp_path, monkeypatch, capsys):
    out, *_ = fetch_run(tmp_path, monkeypatch, capsys, slow_after=3)
    assert out["state"]["skips"] == {DOCS[3]: 1, DOCS[4]: 1}
    again, *_ = fetch_run(tmp_path, monkeypatch, capsys, state=out["state"])
    assert again["state"]["skips"] == {}


def test_a_page_whose_read_was_started_is_not_skipped_even_if_the_read_failed():
    # `read` counts the reads started; plan_run counts a failed one in `fails`.
    pages = {"https://d/a": "codex", "https://d/b": "codex"}
    state = old({}, skips={"https://d/a": 2, "https://d/b": 2})
    new = watch_fetch.plan_skips(state, pages, 1)
    assert new["skips"] == {"https://d/b": 3}
    [item] = new["kept"]
    assert item["title"] == out_of_time(1) and "https://d/a" not in item["changed"]
    assert new["page_start"] == 1


def test_a_page_past_its_third_run_adds_nothing():
    pages = {"https://d/a": "codex"}
    new = watch_fetch.plan_skips(old({}, skips={"https://d/a": 3}), pages, 0)
    assert new["kept"] == [] and new["skips"] == {"https://d/a": 4}


def test_many_pages_on_their_third_run_make_one_short_item():
    pages = {f"https://docs.example.com/a/{'x' * 40}{n:02d}": "codex" for n in range(19)}
    state = old({}, skips=dict.fromkeys(pages, 2))
    [item] = watch_fetch.plan_skips(state, pages, 0)["kept"]
    assert item["title"] == out_of_time(19) and len(item["title"]) <= 80
    assert all(f"`{page}`" in item["changed"] for page in pages)


def test_pages_of_several_clients_make_an_item_of_no_one_client():
    pages = {"https://d/a": "codex", "https://d/b": "cursor"}
    state = old({}, skips=dict.fromkeys(pages, 2))
    [item] = watch_fetch.plan_skips(state, pages, 0)["kept"]
    assert item["client"] == "" and item["title"] == out_of_time(2)


def test_the_grouped_item_renders_in_the_summary():
    from datetime import date

    from watch_post import render_summary

    pages = {"https://d/a": "codex", "https://d/b": "cursor"}
    state = old({}, skips=dict.fromkeys(pages, 2))
    kept = watch_fetch.plan_skips(state, pages, 0)["kept"]
    _, body, full = render_summary(kept, date(2026, 11, 16))
    assert full == kept and out_of_time(2) in body and "`https://d/b`" in body


def test_a_page_that_left_the_list_is_forgotten_from_skips():
    new = watch_fetch.plan_skips(old({}, skips={"https://d/gone": 2}),
                                 {"https://d/a": "codex"}, 1)
    assert new["skips"] == {}


def test_plan_skips_does_not_change_its_input():
    before = old({}, skips={"https://d/a": 2})
    watch_fetch.plan_skips(before, {"https://d/a": "codex"}, 0)
    assert before == old({}, skips={"https://d/a": 2})


def test_the_skip_item_is_built_only_when_a_page_reaches_its_third_run(monkeypatch):
    built = []
    real = watch_fetch._out_of_time

    def counting(addresses, pages, noun="doc page"):
        built.append(list(addresses))
        return real(addresses, pages, noun)

    monkeypatch.setattr(watch_fetch, "_out_of_time", counting)
    pages = {"https://d/a": "codex", "https://d/b": "codex", "https://d/c": "codex"}
    watch_fetch.plan_skips(old({}, skips={"https://d/c": 3}), pages, 0)
    assert built == []
    new = watch_fetch.plan_skips(old({}, skips={"https://d/b": 2, "https://d/c": 3}), pages, 0)
    assert built == [["https://d/b"]]
    assert [k["title"] for k in new["kept"]] == [out_of_time(1)]


# Feed pieces: a cap, a queue and the page budget (Task 6.5, Review Focus 2 and 10)

FEED_ID = "agent-docs-feed"
FEED_HOSTS = load_hosts()
FEED_TODAY = date(2026, 11, 16)
DAY = "2026-11-15"
LAST = "2026-11-14"
CC = "https://code.claude.com/docs/en/"
CX = "https://learn.chatgpt.com/docs/"
CU = "https://cursor.com/docs/"
PRODUCT = {CC: "claude-code", CX: "codex", CU: "cursor"}
# Made-up list words: no fact about a real client.
FEED_WORDS = {"claude-code": ["zorkSetting"], "codex": [], "cursor": []}


def md(*parts):
    """A made-up markdown page cut as fetch cuts it; each part is (heading, text)."""
    return sections("".join(f"## {h}\n{t}\n" for h, t in parts), "text/markdown")


HOOK_PAGE = md(("Hooks", "A planted hook runs here."))


def at(n, base=CC):
    return f"{base}planted-{n}"


def fentry(n, day=DAY, kind="added", headings=(), base=CC):
    return Entry(day, kind, at(n, base) + ".md", PRODUCT[base], tuple(headings))


def stored(e):
    return {**e._asdict(), "sections": list(e.sections)}


def feed_state(**feed):
    _, state = plan_run(None, {}, {})
    return {**state, "feed": {"day": LAST, "wait": [], "dropped": 0, "held": 0, "gone": 0,
                              **feed}}


class Pages:
    """read_page: the page of `pages`, or HOOK_PAGE, read from the address asked; raises for
    an address in `fail`."""

    def __init__(self, pages=None, fail=()):
        self.pages, self.fail, self.read = pages or {}, set(fail), []

    def __call__(self, address):
        self.read.append(address)
        if address in self.fail:
            raise TimeoutError(f"made-up detail {address}")
        return self.pages.get(address, HOOK_PAGE), address


def feed_plan(state, entries, reader=None, room=PIECES_MAX, in_time=lambda: True, listed=(),
              today=FEED_TODAY):
    reader = reader or Pages()
    pieces, new = plan_feed(state, entries, set(listed), FEED_HOSTS, reader, FEED_WORDS, today,
                            room, in_time)
    return pieces, new, reader


def judged(state, pieces):
    """The memory after route marked `pieces` judged: sources[<source>][<key>] = hash."""
    new = copy.deepcopy(state)
    for p in pieces:
        new["sources"].setdefault(p["source"], {})[p["key"]] = p["hash"]
    return new


def waiting(state):
    return [w["url"] for w in state["feed"]["wait"]]


def test_feed_constants():
    assert (FEED_PIECES_MAX, FEED_PAGES_MAX) == (5, 10)
    assert WAIT_MAX == FEED_PAGES_MAX * KEEP_DAYS


def test_plan_run_counts_a_failed_feed_read_and_says_so_on_the_third_day():
    meta = {**META, FEED_ID: {"kind": "feed", "url": "https://raw.example.com/feed.json"}}
    _, state = plan_run(old({"s": {}}, fails={FEED_ID: 2}), {"s": [], FEED_ID: None}, meta)
    assert state["fails"][FEED_ID] == FAIL_DAYS and FEED_ID not in state["sources"]
    [item] = state["kept"]
    assert item["title"] == f"Cannot read {FEED_ID} for 3 days" and item["client"] == ""
    assert item["url"] == "https://raw.example.com/feed.json"


def test_plan_run_never_hash_compares_the_feed_and_makes_no_piece_of_it():
    meta = {**META, FEED_ID: {"kind": "feed", "url": "https://raw.example.com/feed.json"}}
    recorded = {"https://code.claude.com/docs/en/a@2026-11-15": "h"}
    state = old({"s": {"1.0": "h"}, FEED_ID: recorded}, fails={FEED_ID: 2})
    pieces, new = plan_run(state, {"s": [Section("1.0", "t", "h")], FEED_ID: [fentry(1)]}, meta)
    assert pieces == [] and new["sources"][FEED_ID] == recorded
    assert new["fails"][FEED_ID] == 0


def test_an_unread_feed_leaves_the_memory_as_it_was_and_reads_no_page():
    state = feed_state(wait=[stored(fentry(1))])
    state["sources"][FEED_ID] = {f"{at(1)}@{DAY}": "h"}
    pieces, new, reader = feed_plan(state, None)
    assert pieces == [] and new == state and reader.read == []


def test_with_no_feed_in_the_memory_the_newest_day_is_taken_and_nothing_is_read():
    _, state = plan_run(None, {}, {})
    pieces, new, reader = feed_plan(state, [fentry(1, day="2026-11-13"), fentry(2)])
    assert pieces == [] and reader.read == []
    assert new["feed"] == {"day": DAY, "wait": [], "dropped": 0, "held": 0, "gone": 0,
                           "taken": [page_key(at(2))]}


def test_with_no_feed_in_the_memory_and_an_empty_feed_every_later_day_is_new():
    _, state = plan_run(None, {}, {})
    _, new, _ = feed_plan(state, [])
    assert new["feed"]["day"] == "" and new["feed"]["taken"] == []
    pieces, _, _ = feed_plan(new, [fentry(1)])
    assert [p["url"] for p in pieces] == [at(1)]


@pytest.mark.parametrize("feed", ["x", [], {"wait": []}, {"day": 7}, {"day": "soon"}])
def test_a_feed_memory_of_another_shape_starts_again(feed):
    state = {**feed_state(), "feed": feed}
    pieces, new, reader = feed_plan(state, [fentry(1)])
    assert pieces == [] and reader.read == []
    assert new["feed"] == {"day": DAY, "wait": [], "dropped": 0, "held": 0, "gone": 0,
                           "taken": [page_key(at(1))]}


def test_eight_pages_make_five_pieces_and_three_wait_and_come_first_the_next_day():
    eight = [fentry(n) for n in range(8)]
    pieces, state, reader = feed_plan(feed_state(), eight)
    assert len(pieces) == FEED_PIECES_MAX
    assert [p["url"] for p in pieces] == [at(n) for n in range(5)] == reader.read
    # A page made into a piece waits too, until route marks it judged.
    assert waiting(state) == [e.url for e in eight]
    assert state["feed"]["day"] == DAY
    tomorrow = [fentry(n, day="2026-11-16") for n in (8, 9, 10)]
    pieces, state, _ = feed_plan(judged(state, pieces), tomorrow, today=date(2026, 11, 17))
    assert [p["url"] for p in pieces] == [at(n) for n in (5, 6, 7, 8, 9)]
    assert state["feed"]["day"] == "2026-11-16" and FEED_ID not in state["sources"]
    assert waiting(state) == [fentry(n, day="2026-11-16").url for n in (5, 6, 7, 8, 9, 10)]


def test_a_piece_not_judged_is_offered_again_first():
    pieces, state, _ = feed_plan(feed_state(), [fentry(n) for n in range(8)])
    again, _, _ = feed_plan(state, [])
    assert [p["id"] for p in again] == [p["id"] for p in pieces]


def test_only_the_room_left_is_used_and_with_no_room_no_page_is_read():
    eight = [fentry(n) for n in range(8)]
    two, _, reader = feed_plan(feed_state(), eight, room=2)
    assert len(two) == 2 and len(reader.read) == 2
    none, state, reader = feed_plan(feed_state(), eight, room=0)
    assert none == [] and reader.read == []
    assert waiting(state) == [e.url for e in eight]


def test_an_entry_more_than_keep_days_old_is_dropped_and_counted():
    too_old = fentry(1, day=(FEED_TODAY - timedelta(days=KEEP_DAYS + 1)).isoformat())
    oldest = fentry(2, day=(FEED_TODAY - timedelta(days=KEEP_DAYS)).isoformat())
    state = feed_state(wait=[stored(too_old), stored(oldest)], dropped=3)
    pieces, new, reader = feed_plan(state, [])
    assert reader.read == [at(2)] and [p["url"] for p in pieces] == [at(2)]
    assert new["feed"]["dropped"] == 4 and waiting(new) == [oldest.url]


def test_a_page_whose_read_fails_waits_and_is_not_a_failed_read(capsys):
    reader = Pages(fail={at(1)})
    pieces, state, _ = feed_plan(feed_state(), [fentry(1), fentry(2)], reader=reader)
    assert [p["url"] for p in pieces] == [at(2)]
    assert waiting(state) == [fentry(2).url, fentry(1).url]
    assert state["fails"] == {} and state["kept"] == []
    err = capsys.readouterr().err
    assert "TimeoutError" in err and "planted" not in err and "made-up" not in err


def test_a_page_with_no_kept_section_makes_no_piece_and_leaves_the_queue():
    reader = Pages({at(1): md(("Pricing", "It costs money."))})
    pieces, state, _ = feed_plan(feed_state(), [fentry(1), fentry(2)], reader=reader)
    assert [p["url"] for p in pieces] == [at(2)] and waiting(state) == [fentry(2).url]


def test_after_feed_pages_max_reads_the_rest_wait_and_are_not_failed_reads():
    twelve = [fentry(n) for n in range(12)]
    reader = Pages({at(n): md(("Pricing", "None.")) for n in range(12)})
    pieces, state, _ = feed_plan(feed_state(), twelve, reader=reader)
    assert pieces == [] and reader.read == [at(n) for n in range(FEED_PAGES_MAX)]
    assert waiting(state) == [e.url for e in twelve[FEED_PAGES_MAX:]]
    assert state["fails"] == {}


def test_a_failed_read_counts_toward_feed_pages_max():
    twelve = [fentry(n) for n in range(12)]
    reader = Pages(fail={at(n) for n in range(12)})
    _, state, _ = feed_plan(feed_state(), twelve, reader=reader)
    assert len(reader.read) == FEED_PAGES_MAX
    assert waiting(state) == [e.url for e in twelve[FEED_PAGES_MAX:] + twelve[:FEED_PAGES_MAX]]


def test_once_the_budget_is_spent_no_page_is_read_and_the_rest_wait():
    reader = Pages()
    five = [fentry(n) for n in range(5)]
    pieces, state, _ = feed_plan(feed_state(), five, reader=reader,
                                 in_time=lambda: len(reader.read) < 2)
    assert reader.read == [at(0), at(1)] and len(pieces) == 2
    assert waiting(state) == [e.url for e in five] and state["fails"] == {}


def test_a_page_found_on_two_days_is_read_once_and_makes_one_piece_of_the_later_day():
    reader = Pages()
    both = [fentry(1, day=LAST), fentry(1)]
    pieces, state, _ = feed_plan(feed_state(day="2026-11-13"), both, reader=reader)
    assert reader.read == [at(1)]
    assert [p["key"] for p in pieces] == [f"{at(1)}@{DAY}"]
    # The earlier day's entry is taken into the later one and leaves the queue.
    assert [(w["url"], w["day"]) for w in state["feed"]["wait"]] == [(fentry(1).url, DAY)]


def test_one_page_waiting_from_two_days_keeps_the_new_headings_of_both():
    page = md(("Hooks", "A hook."), ("Plugins", "A plugin."), ("Skills", "A skill."))
    state = feed_state(wait=[stored(fentry(1, day=LAST, kind="changed", headings=["Hooks"]))])
    later = fentry(1, kind="changed", headings=["Skills"])
    [piece], new, _ = feed_plan(state, [later], reader=Pages({at(1): page}))
    assert piece["key"] == f"{at(1)}@{DAY}"
    assert piece["text"] == "## Hooks\nA hook.\n\n## Skills\nA skill."
    [entry] = new["feed"]["wait"]
    assert (entry["day"], entry["kind"], entry["sections"]) == (DAY, "changed", ["Hooks", "Skills"])


def test_an_added_entry_and_a_changed_one_of_a_page_make_it_added():
    state = feed_state(wait=[stored(fentry(1, day=LAST))])
    _, new, _ = feed_plan(state, [fentry(1, kind="changed", headings=["Hooks"])], room=0)
    [entry] = new["feed"]["wait"]
    assert (entry["day"], entry["kind"], entry["sections"]) == (DAY, "added", [])


def test_a_judged_earlier_day_is_not_taken_into_the_later_one():
    page = md(("Hooks", "A hook."), ("Skills", "A skill."))
    state = feed_state(wait=[stored(fentry(1, day=LAST, kind="changed", headings=["Hooks"]))])
    state["sources"][FEED_ID] = {f"{at(1)}@{LAST}": "h"}
    later = fentry(1, kind="changed", headings=["Skills"])
    [piece], _, _ = feed_plan(state, [later], reader=Pages({at(1): page}))
    assert piece["text"] == "## Skills\nA skill."


def test_in_shadow_a_page_from_two_days_makes_one_row():
    rows, state, _ = shadow_plan(feed_state(day="2026-11-13"), [fentry(1, day=LAST), fentry(1)])
    assert [(r["page"], r["day"]) for r in rows] == [(at(1), DAY)] and waiting(state) == []


def test_an_added_page_offers_every_section_and_a_changed_page_only_its_new_ones():
    page = md(("Hooks", "A hook."), ("Plugins", "A plugin."))
    reader = Pages({at(1): page, at(2): page})
    entries = [fentry(1), fentry(2, kind="changed", headings=["Plugins"])]
    added, changed = feed_plan(feed_state(), entries, reader=reader)[0]
    assert added["text"] == "## Hooks\nA hook.\n\n## Plugins\nA plugin."
    assert changed["text"] == "## Plugins\nA plugin."


def test_a_changed_page_whose_new_section_holds_no_word_makes_no_piece():
    reader = Pages({at(1): md(("Hooks", "A hook."), ("Pricing", "None."))})
    entry = fentry(1, kind="changed", headings=["Pricing"])
    pieces, state, _ = feed_plan(feed_state(), [entry], reader=reader)
    assert pieces == [] and waiting(state) == []


def test_the_text_is_the_kept_sections_in_page_order_cut_to_piece_chars():
    page = md(("Skills", "A skill."), ("Pricing", "None."), ("Hooks", "A hook."))
    [piece], _, _ = feed_plan(feed_state(), [fentry(1)], reader=Pages({at(1): page}))
    assert piece["text"] == "## Skills\nA skill.\n\n## Hooks\nA hook."
    long = md(("Hooks", "a hook " * PIECE_CHARS))
    [piece], _, _ = feed_plan(feed_state(), [fentry(1)], reader=Pages({at(1): long}))
    assert len(piece["text"]) == PIECE_CHARS
    assert piece["hash"] == hashlib.sha256(piece["text"].encode()).hexdigest()


def test_a_feed_piece_has_the_shape_of_a_doc_piece():
    entry = fentry(1, base=CX)
    [piece], _, reader = feed_plan(feed_state(), [entry])
    page = at(1, CX)
    key = f"{page}@{DAY}"
    assert reader.read == [page]  # page_of: no .md, read through read_page (get_doc)
    assert piece == {"id": f"{FEED_ID}#{key}", "kind": "doc", "client": "codex",
                     "version": "", "url": page, "text": HOOK_PAGE[0].text,
                     "source": FEED_ID, "key": key, "hash": piece["hash"]}


def test_the_page_read_is_page_of_the_entry_address():
    entry = Entry(DAY, "added", at(1) + ".md#part", "claude-code", ())
    [piece], _, reader = feed_plan(feed_state(), [entry])
    assert reader.read == [at(1)] and piece["url"] == at(1)


def test_a_list_word_of_the_page_client_keeps_a_section():
    page = md(("New", "Set zorkSetting to true."))
    reader = Pages({at(1): page, at(1, CX): page})
    pieces, _, _ = feed_plan(feed_state(), [fentry(1), fentry(1, base=CX)], reader=reader)
    assert [p["client"] for p in pieces] == ["claude-code"]


def test_no_page_the_feed_should_not_send_is_read():
    # Review Focus 1: a listed page, another host, a query, a page outside the allowed path.
    bad = [Entry(DAY, "added", url, "claude-code", ()) for url in (
        at(1) + ".md", "https://evil.example/docs/en/x.md", at(2) + ".md?x=1",
        "https://code.claude.com/blog/x.md", "http://code.claude.com/docs/en/x.md")]
    state = feed_state(wait=[stored(e) for e in bad])
    pieces, new, reader = feed_plan(state, bad, listed={at(1)})
    assert pieces == [] and reader.read == [] and waiting(new) == []


def test_a_cursor_entry_is_not_read_makes_no_piece_and_is_counted_as_held(capsys):
    entries = [fentry(1, base=CU), fentry(2), fentry(3, base=CU)]
    pieces, state, reader = feed_plan(feed_state(held=4), entries)
    assert reader.read == [at(2)] and [p["url"] for p in pieces] == [at(2)]
    assert waiting(state) == [fentry(2).url] and state["feed"]["held"] == 6
    assert "2 held back (no text for cursor)" in capsys.readouterr().err


def test_a_cursor_entry_is_held_back_even_with_no_room():
    _, state, _ = feed_plan(feed_state(), [fentry(1, base=CU)], room=0)
    assert waiting(state) == [] and state["feed"]["held"] == 1


def test_a_waiting_page_that_joined_the_list_leaves_the_queue_unread():
    state = feed_state(wait=[stored(fentry(1)), stored(fentry(2))])
    pieces, new, reader = feed_plan(state, [], listed={at(1)})
    assert reader.read == [at(2)] and waiting(new) == [fentry(2).url]


def test_a_waiting_entry_of_another_shape_is_skipped():
    bad = [{"day": DAY}, "x", {**stored(fentry(1)), "sections": "Hooks"},
           {**stored(fentry(2)), "day": "soon"}, {**stored(fentry(3)), "kind": "removed"}]
    state = feed_state(wait=[*bad, stored(fentry(4))])
    pieces, new, _ = feed_plan(state, [])
    assert [p["url"] for p in pieces] == [at(4)] and waiting(new) == [fentry(4).url]


def test_the_queue_is_cut_at_wait_max_and_the_rest_counted_as_dropped():
    many = [fentry(n) for n in range(WAIT_MAX + 10)]
    _, state, _ = feed_plan(feed_state(), many, room=0)
    assert waiting(state) == [e.url for e in many[:WAIT_MAX]]
    assert state["feed"]["dropped"] == 10


def test_a_waiting_entry_keeps_the_writer_caps_on_its_headings():
    headings = [f"{n:02d}" + "x" * 300 for n in range(80)]
    _, state, _ = feed_plan(feed_state(), [fentry(1, kind="changed", headings=headings)],
                            room=0)
    [entry] = state["feed"]["wait"]
    assert entry["sections"] == [h[:HEADING_CHARS] for h in headings[:HEADINGS_MAX]]
    assert (HEADINGS_MAX, HEADING_CHARS) == (50, 200)


def test_the_memory_keeps_entries_as_json():
    _, state, _ = feed_plan(feed_state(), [fentry(1, kind="changed", headings=["Hooks"])],
                            room=0)
    assert json.loads(json.dumps(state))["feed"]["wait"] == [
        {"day": DAY, "kind": "changed", "url": fentry(1).url, "product": "claude-code",
         "sections": ["Hooks"]}]


def test_one_line_of_counts_says_what_the_feed_did(capsys):
    too_old = stored(fentry(9, day="2026-10-01"))
    reader = Pages(fail={at(1)})
    feed_plan(feed_state(wait=[too_old]), [fentry(n) for n in range(8)] + [fentry(1, base=CU)],
              reader=reader)
    [line] = capsys.readouterr().err.splitlines()[-1:]
    assert line == ("feed: 5 pieces, 8 waiting, 6 pages read, 1 failed, 1 dropped, 0 gone, "
                    "1 held back (no text for cursor)")


def test_plan_feed_does_not_change_its_input():
    state = feed_state(wait=[stored(fentry(1))])
    state["sources"][FEED_ID] = {f"{at(1)}@{DAY}": "h"}
    before = copy.deepcopy(state)
    feed_plan(state, [fentry(2)])
    assert state == before


def test_list_words_gives_each_client_its_words_once():
    text = ("## Claude Code\n\n| What | Kind | Files | Seen in | Systems | Source |\n"
            "|---|---|---|---|---|---|\n"
            "| `zorkSetting` key | key | `a.py` | 1 | all | install |\n"
            "| `zorkSetting` and `zork-flag` | key | `a.py` | 1 | all | install |\n"
            "## Codex\n\n| What | Kind | Files | Seen in | Systems | Source |\n"
            "|---|---|---|---|---|---|\n"
            "| `zork_codex` | key | `a.py` | 1 | all | install |\n")
    assert watch_fetch.list_words(text) == {"claude-code": ["zorkSetting", "zork-flag"],
                                            "codex": ["zork_codex"]}


# The feed in main()

FEED_URL = "https://raw.example.com/feed.json"
FEED_SOURCES = BUDGET_SOURCES + f"- {{id: {FEED_ID}, kind: feed, url: {FEED_URL}}}\n"
MANIFEST_SOURCES = BUDGET_SOURCES + "- {id: m, kind: manifest, url: https://raw.example.com/m.json}\n"


def days_ago(n):
    return (date.today() - timedelta(days=n)).isoformat()


def main_state(**feed):
    """budget_state() with a feed memory that took the day before yesterday."""
    return {**budget_state(),
            "feed": {"day": days_ago(2), "wait": [], "dropped": 0, "held": 0, **feed}}


def new_releases(n):
    return [Section(f"2.{i}", "t", f"h{i}") for i in range(n)] + [Section("1.0", "t", "h")]


def eight_today():
    return [fentry(n, day=days_ago(1)) for n in range(8)]


HOOK_PAGES = {at(n): HOOK_PAGE for n in range(8)}


def test_main_reads_the_feed_as_a_source_of_kind_feed(tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, sources=FEED_SOURCES,
                                        state=main_state(), entries=eight_today())
    assert planned["meta"][FEED_ID] == {"kind": "feed", "url": FEED_URL}
    assert planned["fetched"][FEED_ID] == eight_today()
    assert planned["feed_day"] == date.today()
    assert out["state"]["fails"][FEED_ID] == 0 and FEED_ID not in out["state"]["sources"]


def test_feed_pieces_come_after_the_releases_and_use_the_room_left(
        tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, sources=FEED_SOURCES,
                                        state=main_state(), release=new_releases(17),
                                        entries=eight_today(), feed_pages=HOOK_PAGES)
    kinds = [p["source"] for p in out["pieces"]]
    assert kinds == ["r"] * 17 + [FEED_ID] * 3
    assert read == DOCS + [at(n) for n in range(3)]
    assert [w["url"] for w in out["state"]["feed"]["wait"]] == [e.url for e in eight_today()]


def test_with_twenty_release_pieces_no_feed_page_is_read_and_the_old_one_is_dropped(
        tmp_path, monkeypatch, capsys):
    # Review Focus 2: no feed piece pushes out a release or a list page.
    state = main_state(wait=[stored(fentry(9, day=days_ago(KEEP_DAYS + 1)))])
    state["sources"][DOCS[0]] = {"Install": "older"}
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, sources=FEED_SOURCES,
                                        state=state, release=new_releases(19),
                                        entries=eight_today(), feed_pages=HOOK_PAGES)
    assert [p["source"] for p in out["pieces"]] == ["r"] * 19 + [DOCS[0]]
    assert read == DOCS
    feed = out["state"]["feed"]
    assert [w["url"] for w in feed["wait"]] == [e.url for e in eight_today()]
    assert feed["dropped"] == 1 and feed["day"] == days_ago(1)


def test_feed_pages_are_not_read_once_the_page_budget_is_spent(tmp_path, monkeypatch, capsys):
    # Review Focus 10: the list's pages and the feed's share one budget.
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, sources=FEED_SOURCES,
                                        state=main_state(), entries=eight_today(),
                                        slow_after=3, feed_pages=HOOK_PAGES)
    assert read == DOCS[:3] and out["pieces"] == []
    state = out["state"]
    assert [w["url"] for w in state["feed"]["wait"]] == [e.url for e in eight_today()]
    assert not [sid for sid in state["fails"] if "planted" in sid]
    assert not [k for k in state["kept"] if k["title"].startswith("Cannot read")]


def test_the_feed_stops_reading_when_the_budget_runs_out_in_its_pages(
        tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, sources=FEED_SOURCES,
                                        state=main_state(), entries=eight_today(),
                                        slow_after=len(DOCS) + 2, feed_pages=HOOK_PAGES)
    assert read == DOCS + [at(0), at(1)]
    assert [p["url"] for p in out["pieces"]] == [at(0), at(1)]


def test_an_unreadable_feed_is_a_failed_read_and_the_rest_is_judged(
        tmp_path, monkeypatch, capsys):
    state = main_state(wait=[stored(fentry(1, day=days_ago(1)))])
    state["fails"][FEED_ID] = 2
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, sources=FEED_SOURCES,
                                        state=state, release=new_releases(2),
                                        entries=TimeoutError("made-up detail"))
    assert [p["source"] for p in out["pieces"]] == ["r", "r"] and read == DOCS
    assert out["state"]["fails"][FEED_ID] == FAIL_DAYS
    assert [k["title"] for k in out["state"]["kept"]] == [f"Cannot read {FEED_ID} for 3 days"]
    assert out["state"]["feed"] == state["feed"]
    assert f"cannot read {FEED_ID}: TimeoutError" in err and "made-up" not in err


def test_a_run_with_no_feed_source_leaves_the_feed_memory_alone(tmp_path, monkeypatch, capsys):
    state = main_state(wait=[stored(fentry(1, day=days_ago(1)))])
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, state=state)
    assert out["state"]["feed"] == state["feed"] and read == DOCS and err == ""


def test_two_feed_sources_are_refused(tmp_path, monkeypatch, capsys):
    twice = FEED_SOURCES + f"- {{id: other-feed, kind: feed, url: {FEED_URL}}}\n"
    with pytest.raises(ValueError, match="one feed source"):
        fetch_run(tmp_path, monkeypatch, capsys, sources=twice, state=main_state())


def test_the_moved_check_waits_while_the_page_budget_is_spent(tmp_path, monkeypatch, capsys):
    # Carried from Task 6.3's final review.
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys,
                                        sources=MANIFEST_SOURCES, slow_after=3)
    assert planned["moved"] == [] and "moved" not in out["state"]
    assert "the weekly check for moved pages waits for the next run" in err
    again, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys,
                                          sources=MANIFEST_SOURCES, state=out["state"])
    week = watch_fetch.week_of(date.today())
    assert planned["moved"] == [week] and again["state"]["moved"]["week"] == week
    assert "moved pages" not in err


def test_with_time_left_the_moved_check_runs_and_says_nothing(tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, sources=MANIFEST_SOURCES)
    assert planned["moved"] == [watch_fetch.week_of(date.today())] and err == ""


def test_a_spent_budget_says_nothing_of_a_moved_check_already_done_this_week(
        tmp_path, monkeypatch, capsys):
    week = watch_fetch.week_of(date.today())
    state = {**budget_state(), "moved": {"week": week, "told": {}}}
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, state=state,
                                        sources=MANIFEST_SOURCES, slow_after=3)
    assert planned["moved"] == [] and "moved pages" not in err


def test_the_config_has_the_feed_after_the_manifest_with_no_client():
    from pathlib import Path

    from watch_pages import load_sources

    config = load_sources(Path(__file__).parents[1] / "config/watch-sources.yml")
    ids = [s["id"] for s in config]
    assert ids.index(FEED_ID) == ids.index("agent-docs-manifest") + 1
    [src] = [s for s in config if s["kind"] == "feed"]
    assert src == {"id": FEED_ID, "kind": "feed", "url": (
        "https://raw.githubusercontent.com/KonstantinStarovoytov/agent-docs/main/"
        "reports/docs-changes/feed.json")}


# A day of the feed written twice: `taken` (Task 6.5, ruling follow-up)


def keys(*ns, base=CC):
    return [page_key(at(n, base)) for n in ns]


def test_a_run_between_two_reindex_runs_of_one_day_takes_only_the_second_runs_new_entries():
    first = [fentry(1), fentry(2)]
    pieces, state, reader = feed_plan(feed_state(), first)
    assert reader.read == [at(1), at(2)] and state["feed"]["taken"] == keys(1, 2)
    # Agent Docs merges its second run of the day into that day: 3 is new, 1 and 2 are not.
    merged = [fentry(1), fentry(2), fentry(3)]
    pieces, state, reader = feed_plan(judged(state, pieces), merged)
    assert reader.read == [at(3)] and [p["url"] for p in pieces] == [at(3)]
    assert state["feed"]["day"] == DAY and state["feed"]["taken"] == keys(1, 2, 3)
    pieces, state, reader = feed_plan(judged(state, pieces), merged)
    assert pieces == [] and reader.read == [] and state["feed"]["wait"] == []
    # Every entry of the day has left the queue; the keys stay taken all the same.
    assert state["feed"]["taken"] == keys(1, 2, 3)
    _, _, reader = feed_plan(state, merged)
    assert reader.read == []


def test_a_memory_without_taken_takes_nothing_more_of_its_day():
    state = feed_state(day=DAY)
    pieces, new, reader = feed_plan(state, [fentry(1), fentry(2)])
    assert pieces == [] and reader.read == [] and "taken" not in new["feed"]
    pieces, new, reader = feed_plan(new, [fentry(1), fentry(3, day="2026-11-16")])
    assert reader.read == [at(3)] and new["feed"]["taken"] == keys(3)


@pytest.mark.parametrize("taken", ["x", None, [1], {"a": 1}])
def test_taken_of_another_shape_is_read_as_missing(taken):
    state = feed_state(day=DAY, taken=taken)
    pieces, new, reader = feed_plan(state, [fentry(1)])
    assert pieces == [] and reader.read == [] and "taken" not in new["feed"]


def test_when_the_day_moves_taken_holds_only_the_new_days_keys():
    state = feed_state(day=LAST, taken=keys(7, 8))
    _, new, _ = feed_plan(state, [fentry(1, day=LAST), fentry(2), fentry(3)])
    assert new["feed"]["day"] == DAY and new["feed"]["taken"] == keys(2, 3)


def test_the_first_run_marks_the_newest_days_pages_taken():
    _, state = plan_run(None, {}, {})
    # A changed page with no new section is not wanted, so it is not taken.
    _, new, reader = feed_plan(state, [fentry(1, day=LAST), fentry(2), fentry(4, kind="changed")])
    assert reader.read == [] and new["feed"]["taken"] == keys(2)
    later = [fentry(1, day=LAST), fentry(2), fentry(3),
             fentry(4, kind="changed", headings=["Hooks"])]
    pieces, _, reader = feed_plan(new, later)
    assert reader.read == [at(3), at(4)]


def test_a_held_entry_is_taken_and_not_counted_again():
    entries = [fentry(1, base=CU)]
    _, state, _ = feed_plan(feed_state(), entries)
    assert state["feed"]["held"] == 1 and state["feed"]["taken"] == keys(1, base=CU)
    _, state, _ = feed_plan(state, entries)
    assert state["feed"]["held"] == 1


def test_a_changed_page_that_gains_new_sections_later_that_day_is_taken_then():
    bare = fentry(1, kind="changed")
    pieces, state, reader = feed_plan(feed_state(), [bare, fentry(2)])
    assert reader.read == [at(2)] and state["feed"]["taken"] == keys(2)
    merged = [fentry(1, kind="changed", headings=["Hooks"]), fentry(2)]
    pieces, _, reader = feed_plan(judged(state, pieces), merged)
    assert reader.read == [at(1)] and [p["url"] for p in pieces] == [at(1)]


def test_a_page_key_matches_any_spelling_of_the_page():
    state = feed_state(day=DAY, taken=keys(1))
    spelled = Entry(DAY, "added", at(1).replace("code.claude.com", "CODE.claude.com") + "/",
                    "claude-code", ())
    _, _, reader = feed_plan(state, [spelled])
    assert reader.read == []


def test_taken_is_cut_at_taken_max():
    many = [fentry(n) for n in range(TAKEN_MAX + 10)]
    _, state, _ = feed_plan(feed_state(), many, room=0)
    assert state["feed"]["taken"] == keys(*range(TAKEN_MAX))


# Review fixes: long addresses, gone pages (Task 6.5)


def long_entry(length, day=DAY):
    """An added page whose feed address is `length` characters long."""
    url = CC + "x" * (length - len(CC) - len(".md")) + ".md"
    assert len(url) == length
    return Entry(day, "added", url, "claude-code", ())


LONG_LINE = "feed: 1 entries with an address over 500 characters dropped"


def test_an_entry_with_an_address_over_address_max_is_dropped_never_stored_or_taken(capsys):
    assert ADDRESS_MAX == 500
    too_long, longest = long_entry(ADDRESS_MAX + 1), long_entry(ADDRESS_MAX)
    pieces, state, reader = feed_plan(feed_state(), [too_long, longest])
    assert reader.read == [page_of(longest.url, FEED_HOSTS)] and len(pieces) == 1
    assert waiting(state) == [longest.url] and state["feed"]["dropped"] == 0
    assert state["feed"]["taken"] == [page_key(page_of(longest.url, FEED_HOSTS))]
    assert LONG_LINE in capsys.readouterr().err.splitlines()


def test_a_long_address_is_dropped_with_no_room_too():
    _, state, reader = feed_plan(feed_state(), [long_entry(ADDRESS_MAX + 1)], room=0)
    assert reader.read == [] and waiting(state) == [] and state["feed"]["taken"] == []


def test_a_waiting_entry_with_a_long_address_is_dropped(capsys):
    state = feed_state(wait=[stored(long_entry(ADDRESS_MAX + 1))])
    _, new, reader = feed_plan(state, [])
    assert reader.read == [] and waiting(new) == []
    assert LONG_LINE in capsys.readouterr().err.splitlines()


def test_a_long_address_on_the_newest_day_does_not_grow_dropped_run_after_run(capsys):
    state = feed_state()
    for _ in range(3):
        _, state, _ = feed_plan(state, [long_entry(ADDRESS_MAX + 1), fentry(1)])
        assert state["feed"]["dropped"] == 0 and state["feed"]["day"] == DAY
        assert LONG_LINE in capsys.readouterr().err.splitlines()


def test_the_first_run_takes_no_long_address():
    _, state = plan_run(None, {}, {})
    _, new, _ = feed_plan(state, [long_entry(ADDRESS_MAX + 1), fentry(1)])
    assert new["feed"]["taken"] == keys(1)


def gone_web(pages):
    """read_page through the real get_doc: an address not in `pages` answers 404."""
    from doc_address import make_opener
    from tests.test_doc_address import FakeWeb

    opener = make_opener(FEED_HOSTS, True, FakeWeb(pages))
    return lambda page: watch_fetch._read_feed_page(page, FEED_HOSTS, opener)


MD_HOOK = (200, {"Content-Type": "text/markdown"}, b"## Hooks\nA planted hook.\n")


@pytest.mark.parametrize("status", [404, 410])
def test_a_gone_page_leaves_the_queue_and_is_counted(status):
    read_page = gone_web({at(1) + ".md": (status, {}, b"gone"), at(1): (status, {}, b"gone"),
                          at(2) + ".md": MD_HOOK})
    entries = [fentry(1, day=LAST), fentry(1), fentry(2)]
    pieces, state, _ = feed_plan(feed_state(day="2026-11-13", gone=3), entries,
                                 reader=read_page)
    assert [p["url"] for p in pieces] == [at(2)] and waiting(state) == [fentry(2).url]
    assert state["feed"]["gone"] == 4 and state["fails"] == {}


@pytest.mark.parametrize("status", [500, 429, 403])
def test_a_page_that_fails_another_way_keeps_waiting(status):
    read_page = gone_web({at(1) + ".md": (status, {}, b"busy")})
    _, state, _ = feed_plan(feed_state(), [fentry(1)], reader=read_page)
    assert waiting(state) == [fentry(1).url] and state["feed"]["gone"] == 0


def test_a_timeout_keeps_waiting_and_is_not_gone():
    _, state, _ = feed_plan(feed_state(), [fentry(1)], reader=Pages(fail={at(1)}))
    assert waiting(state) == [fentry(1).url] and state["feed"]["gone"] == 0


# The switch: WATCH_FEED off, shadow or live (Task 6.6)


@pytest.mark.parametrize("value", [None, "", "off"])
def test_unset_empty_or_off_is_off_and_says_nothing(value, capsys):
    assert watch_fetch.feed_mode(value) == "off"
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("value", ["shadow", "live"])
def test_shadow_and_live_are_their_own_modes(value, capsys):
    assert watch_fetch.feed_mode(value) == value
    assert capsys.readouterr().err == ""


def test_an_unknown_word_is_off_and_named_on_one_line(capsys):
    assert watch_fetch.feed_mode("liev") == "off"
    assert capsys.readouterr().err == (
        'WATCH_FEED is "liev", not off, shadow or live: the feed is treated as off.\n')


@pytest.mark.parametrize("value", [
    "Shadow", " live", "live\n", "abcdefghijk", "on1", "::warning::x", "a b", "é", "-"])
def test_any_other_unknown_value_is_off_and_never_shown(value, capsys):
    assert watch_fetch.feed_mode(value) == "off"
    err = capsys.readouterr().err
    assert err == ("WATCH_FEED has an unknown value, not off, shadow or live: the feed is "
                   "treated as off.\n")


def shadow_plan(state, entries, reader=None, room=PIECES_MAX, in_time=lambda: True, listed=(),
                today=FEED_TODAY, words=FEED_WORDS):
    reader = reader or Pages()
    rows, new = watch_fetch.plan_shadow(state, entries, set(listed), FEED_HOSTS, reader, words,
                                        today, room, in_time)
    return rows, new, reader


def test_in_shadow_eight_pages_write_five_rows_and_three_wait():
    eight = [fentry(n) for n in range(8)]
    rows, state, reader = shadow_plan(feed_state(), eight)
    assert reader.read == [at(n) for n in range(5)]
    text = "\n\n".join(s.text for s in HOOK_PAGE)
    assert rows == [{"page": at(n), "day": DAY, "words": ["hook"], "chars": len(text)}
                    for n in range(5)]
    # A row written is done: only the three not reached wait, and the day moves.
    assert waiting(state) == [e.url for e in eight[5:]]
    assert state["feed"]["day"] == DAY and state["feed"]["taken"] == keys(*range(8))


def test_a_shadow_row_holds_no_page_text_and_no_heading():
    page = md(("Planted heading words", "Secret-looking planted body with a hook."))
    rows, _, _ = shadow_plan(feed_state(), [fentry(1, kind="changed",
                                                   headings=["Planted heading words"])],
                             reader=Pages({at(1): page}))
    [row] = rows
    assert set(row) == {"page", "day", "words", "chars"}
    assert "planted" not in json.dumps(rows).replace(at(1), "").lower()


def caps_case(case):
    """The keyword arguments of one case of the caps, made new for each call."""
    reads = itertools.count()
    return {"plain": {}, "room 2": {"room": 2}, "room 0": {"room": 0},
            "out of time": {"in_time": lambda: next(reads) < 2},
            "failed reads": {"reader": Pages(fail={at(0), at(2)})}}[case]


@pytest.mark.parametrize("case", ["plain", "room 2", "room 0", "out of time", "failed reads"])
def test_shadow_uses_the_caps_of_live(case):
    eight = [fentry(n) for n in range(8)]
    live, shadow = {"reader": Pages(), **caps_case(case)}, {"reader": Pages(), **caps_case(case)}
    pieces, _, _ = feed_plan(feed_state(), eight, **live)
    rows, _, _ = shadow_plan(feed_state(), eight, **shadow)
    assert [r["page"] for r in rows] == [p["url"] for p in pieces]
    assert shadow["reader"].read == live["reader"].read


def test_shadow_reads_past_feed_pages_max_no_more_than_live():
    many = [fentry(n) for n in range(FEED_PAGES_MAX + 3)]
    reader = Pages(fail={at(n) for n in range(FEED_PAGES_MAX)})
    rows, state, _ = shadow_plan(feed_state(), many, reader=reader)
    assert rows == [] and len(reader.read) == FEED_PAGES_MAX
    assert waiting(state) == [e.url for e in many[FEED_PAGES_MAX:] + many[:FEED_PAGES_MAX]]


def test_after_a_shadow_week_going_live_does_not_replay_it():
    eight = [fentry(n) for n in range(8)]
    _, state, _ = shadow_plan(feed_state(), eight)
    rows, state, _ = shadow_plan(state, eight + [fentry(n, day="2026-11-16") for n in (8, 9)],
                                 today=date(2026, 11, 17))
    assert [r["page"] for r in rows] == [at(n) for n in (5, 6, 7, 8, 9)]
    assert waiting(state) == [] and state["feed"]["day"] == "2026-11-16"
    # The same feed, now live: every entry of it was shown in shadow, so none comes again.
    pieces, state, reader = feed_plan(state, eight + [fentry(n, day="2026-11-16")
                                                      for n in (8, 9, 10)],
                                      today=date(2026, 11, 17))
    assert [p["url"] for p in pieces] == [at(10)] and reader.read == [at(10)]


def test_live_then_shadow_writes_a_row_for_a_piece_still_waiting_for_route():
    pieces, state, _ = feed_plan(feed_state(), [fentry(1)])
    rows, state, _ = shadow_plan(state, [])
    assert [r["page"] for r in rows] == [p["url"] for p in pieces] and waiting(state) == []


def test_the_row_names_each_word_that_kept_a_section_once_in_first_seen_order():
    page = md(("Intro", "Nothing here."), ("Servers", "Add an MCP server and a hook."),
              ("Hooks", "A hook runs."), ("More", "Another MCP server."),
              ("Settings", "The zorkSetting key and a hook."))
    rows, _, _ = shadow_plan(feed_state(), [fentry(1)], reader=Pages({at(1): page}))
    # One word a section, as kept_sections gives it: a list word before a topic word, and
    # of the topic words the first of TOPIC_WORDS; then each word once.
    assert [r["words"] for r in rows] == [["mcp", "hook", "zorkSetting"]]


def test_a_changed_page_names_only_the_words_of_its_new_sections():
    page = md(("Old", "An old MCP server."), ("New", "A new hook."))
    rows, _, _ = shadow_plan(feed_state(), [fentry(1, kind="changed", headings=["New"])],
                             reader=Pages({at(1): page}))
    assert [r["words"] for r in rows] == [["hook"]]


def test_the_row_counts_the_characters_the_judge_would_get():
    page = md(("Hooks", "a hook " + "x" * PIECE_CHARS))
    rows, _, _ = shadow_plan(feed_state(), [fentry(1)], reader=Pages({at(1): page}))
    assert rows[0]["chars"] == PIECE_CHARS


def test_shadow_holds_cursor_back_and_counts_it():
    rows, state, reader = shadow_plan(feed_state(), [fentry(1, base=CU), fentry(2)])
    assert [r["page"] for r in rows] == [at(2)] and reader.read == [at(2)]
    assert state["feed"]["held"] == 1


def test_the_shadow_count_line_says_shadow(capsys):
    shadow_plan(feed_state(), [fentry(n) for n in range(8)])
    [line] = capsys.readouterr().err.splitlines()[-1:]
    assert line == ("feed (shadow): 5 pieces, 3 waiting, 5 pages read, 0 failed, 0 dropped, "
                    "0 gone, 0 held back (no text for cursor)")


def test_plan_shadow_does_not_change_its_input():
    state = feed_state(wait=[stored(fentry(1))])
    before = copy.deepcopy(state)
    shadow_plan(state, [fentry(2)])
    assert state == before


def test_feed_counts_give_this_runs_pieces_and_waiting_and_the_running_totals():
    state = feed_state(wait=[stored(fentry(1)), stored(fentry(2))], dropped=4, held=2, gone=1)
    state["feed"]["failed"] = 6
    assert watch_fetch.feed_counts("shadow", state, 3) == {
        "mode": "shadow", "pieces": 3, "waiting": 2, "dropped": 4, "held": 2, "gone": 1,
        "failed": 6}


@pytest.mark.parametrize("feed", [None, "x", {"wait": "x", "dropped": -1, "held": True}])
def test_feed_counts_of_a_memory_with_no_feed_of_its_shape_are_zero(feed):
    state = feed_state()
    if feed is None:
        del state["feed"]
    else:
        state["feed"] = feed
    assert watch_fetch.feed_counts("off", state, 0) == {
        "mode": "off", "pieces": 0, "waiting": 0, "dropped": 0, "held": 0, "gone": 0,
        "failed": 0}


# The switch in main()


def test_in_shadow_main_gives_no_feed_piece_to_the_judge_and_writes_the_rows(
        tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, sources=FEED_SOURCES,
                                        state=main_state(), entries=eight_today(),
                                        feed_pages=HOOK_PAGES, feed_mode="shadow")
    assert out["pieces"] == [] and planned["output"] == "pieces=0\n"
    assert read == DOCS + [at(n) for n in range(5)]
    assert [(r["page"], r["day"], r["words"]) for r in planned["shadow"]] == [
        (at(n), days_ago(1), ["hook"]) for n in range(5)]
    assert out["feed"] == {"mode": "shadow", "pieces": 5, "waiting": 3, "dropped": 0,
                           "held": 0, "gone": 0, "failed": 0}
    assert [w["url"] for w in out["state"]["feed"]["wait"]] == [e.url for e in eight_today()[5:]]
    assert "feed (shadow): 5 pieces" in err


def test_in_shadow_the_rows_use_only_the_room_live_would_have(tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, sources=FEED_SOURCES,
                                        state=main_state(), release=new_releases(17),
                                        entries=eight_today(), feed_pages=HOOK_PAGES,
                                        feed_mode="shadow")
    assert [p["source"] for p in out["pieces"]] == ["r"] * 17
    assert planned["output"] == "pieces=17\n"
    assert [r["page"] for r in planned["shadow"]] == [at(n) for n in range(3)]


def test_in_shadow_an_unread_feed_writes_no_row_and_is_a_failed_read(
        tmp_path, monkeypatch, capsys):
    state = main_state()
    state["fails"][FEED_ID] = 2
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, sources=FEED_SOURCES,
                                        state=state, entries=TimeoutError("made-up detail"),
                                        feed_mode="shadow")
    assert planned["shadow"] == [] and out["state"]["feed"] == state["feed"]
    assert [k["title"] for k in out["state"]["kept"]] == [f"Cannot read {FEED_ID} for 3 days"]


def test_live_gives_the_feed_pieces_to_the_judge_and_writes_no_shadow_file(
        tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, sources=FEED_SOURCES,
                                        state=main_state(dropped=2), entries=eight_today(),
                                        feed_pages=HOOK_PAGES, feed_mode="live")
    assert [p["url"] for p in out["pieces"]] == [at(n) for n in range(5)]
    assert planned["output"] == "pieces=5\n" and "shadow" not in planned
    assert out["feed"] == {"mode": "live", "pieces": 5, "waiting": 8, "dropped": 2,
                           "held": 0, "gone": 0, "failed": 0}


@pytest.mark.parametrize("mode", [None, "", "off", "bogus"])
def test_off_never_reads_the_feed_and_leaves_its_memory_alone(
        tmp_path, monkeypatch, capsys, mode):
    state = main_state(wait=[stored(fentry(1, day=days_ago(1)))], dropped=3)
    state["sources"][FEED_ID] = {f"{at(1)}@{days_ago(1)}": "h"}
    for _ in range(FAIL_DAYS):
        out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, sources=FEED_SOURCES,
                                            state=state, entries=TimeoutError("made-up"),
                                            feed_pages=HOOK_PAGES, feed_mode=mode)
        assert "feed_day" not in planned and read == DOCS
        assert FEED_ID not in planned["meta"] and FEED_ID not in planned["fetched"]
        state = out["state"]
    assert FEED_ID not in state["fails"] and state["kept"] == []
    assert state["feed"] == main_state(wait=[stored(fentry(1, day=days_ago(1)))],
                                       dropped=3)["feed"]
    assert state["sources"][FEED_ID] == {f"{at(1)}@{days_ago(1)}": "h"}
    assert "shadow" not in planned and out["pieces"] == []
    assert out["feed"] == {"mode": "off", "pieces": 0, "waiting": 1, "dropped": 3,
                           "held": 0, "gone": 0, "failed": 0}
    assert ("treated as off" in err) == (mode == "bogus") and "feed:" not in err


def test_off_still_refuses_two_feed_sources(tmp_path, monkeypatch, capsys):
    twice = FEED_SOURCES + f"- {{id: other-feed, kind: feed, url: {FEED_URL}}}\n"
    with pytest.raises(ValueError, match="one feed source"):
        fetch_run(tmp_path, monkeypatch, capsys, sources=twice, state=main_state(),
                  feed_mode="off")


def test_a_run_with_no_feed_source_still_gives_the_counts(tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, feed_mode="shadow")
    assert out["feed"] == {"mode": "shadow", "pieces": 0, "waiting": 0, "dropped": 0,
                           "held": 0, "gone": 0, "failed": 0}
    assert planned["shadow"] == []


# Final review fixes: failing pages, the counts, redirects to another client


def test_pages_that_keep_failing_go_to_the_back_and_the_good_ones_get_read():
    # The probe: ten pages answering 403 at the head of the queue, three good ones behind.
    pages = {at(n) + ".md": (403, {}, b"no") for n in range(10)}
    pages.update({at(n) + ".md": MD_HOOK for n in range(10, 13)})
    read_page = gone_web(pages)
    thirteen = [fentry(n) for n in range(13)]
    pieces, state, _ = feed_plan(feed_state(), thirteen, reader=read_page)
    assert pieces == [] and state["feed"]["failed"] == FEED_PAGES_MAX
    assert waiting(state) == [e.url for e in thirteen[10:] + thirteen[:10]]
    pieces, state, _ = feed_plan(state, [], reader=read_page)
    assert [p["url"] for p in pieces] == [at(n) for n in range(10, 13)]
    assert state["feed"]["failed"] == FEED_PAGES_MAX - 3
    pieces, state, _ = feed_plan(judged(state, pieces), [], reader=read_page)
    assert pieces == [] and state["feed"]["failed"] == FEED_PAGES_MAX
    assert waiting(state) == [e.url for e in thirteen[7:10] + thirteen[:7]]


def test_a_failed_entry_goes_after_the_entries_not_reached():
    reader = Pages(fail={at(0)})
    _, state, _ = feed_plan(feed_state(), [fentry(n) for n in range(4)], reader=reader, room=1)
    assert waiting(state) == [fentry(n).url for n in (1, 2, 3, 0)]


def test_the_feed_counts_are_built_from_watch_feed_counts():
    assert "failed" in COUNTS
    assert list(watch_fetch.feed_counts("live", feed_state(), 0)) == ["mode", *COUNTS]


def test_failed_counts_only_this_run():
    _, state, _ = feed_plan(feed_state(), [fentry(1), fentry(2)], reader=Pages(fail={at(1)}))
    assert watch_fetch.feed_counts("live", state, 1)["failed"] == 1
    _, state, _ = feed_plan(state, [], reader=Pages())
    assert watch_fetch.feed_counts("live", state, 1)["failed"] == 0


def test_feed_counts_of_a_run_that_did_not_plan_the_feed_have_no_failed_reads():
    state = feed_state(failed=4)
    assert watch_fetch.feed_counts("live", state, 0, planned=False)["failed"] == 0


def test_main_logs_no_failed_reads_when_the_feed_could_not_be_read(
        tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, sources=FEED_SOURCES,
                                        state=main_state(failed=4), feed_mode="live",
                                        entries=TimeoutError("made-up detail"))
    assert out["feed"]["failed"] == 0 and out["state"]["feed"]["failed"] == 4


def redirect_web(target):
    """read_page through the real get_doc, where at(1).md redirects to `target`."""
    return gone_web({at(1) + ".md": (301, {"Location": target}, b""), target: MD_HOOK})


@pytest.mark.parametrize("target", [CU + "planted-x.md", "https://cursor.com/help/x.md",
                                    CX + "planted-x.md"])
def test_a_page_that_redirects_to_another_client_makes_no_piece_and_is_held(target, capsys):
    read_page = redirect_web(target)
    pieces, state, _ = feed_plan(feed_state(), [fentry(1), fentry(2)], reader=read_page)
    assert [p["url"] for p in pieces] == [] and waiting(state) == []
    assert state["feed"]["held"] == 1
    assert "planted-x" not in capsys.readouterr().err


def test_a_page_that_redirects_within_its_client_makes_its_piece():
    read_page = redirect_web(CC + "planted-moved.md")
    [piece], _, _ = feed_plan(feed_state(), [fentry(1)], reader=read_page)
    assert piece["url"] == at(1) and piece["client"] == "claude-code"


def test_in_shadow_a_redirect_to_cursor_makes_no_row():
    rows, state, _ = shadow_plan(feed_state(), [fentry(1)], reader=redirect_web(CU + "x.md"))
    assert rows == [] and state["feed"]["held"] == 1


def test_a_feed_page_is_read_with_the_address_it_ended_at(monkeypatch):
    seen = []

    def fake_get_doc(address, hosts, opener=None):
        seen.append(address)
        return "## Hooks\nA hook.\n", "text/markdown", CU + "x.md"

    monkeypatch.setattr(watch_fetch, "get_doc", fake_get_doc)
    found, read_from = watch_fetch._read_feed_page(at(1), FEED_HOSTS)
    assert [s.key for s in found] == ["Hooks"] and read_from == CU + "x.md"
    assert seen == [at(1)]


def test_main_holds_back_a_feed_page_whose_read_ended_on_cursor(tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, sources=FEED_SOURCES,
                                        state=main_state(), entries=eight_today()[:2],
                                        feed_pages=HOOK_PAGES, ended_at={at(0): CU + "x.md"})
    assert [p["url"] for p in out["pieces"]] == [at(1)]
    assert out["state"]["feed"]["held"] == 1 and out["feed"]["held"] == 1


# Facts checked before their page changed (Task 7.2, Review Focus 3 and 10)

TODAY = date.today().isoformat()
STORE = [f"https://stores.example.org/rules/r{n:02d}" for n in range(1, 30)]
# Made-up rows: no fact about a real client. The first two pages have a checked date.
STALE_LIST = BUDGET_LIST.replace("| `zork1` | key |", "| `zork1` (2026-10-01) | key |").replace(
    "| `zork2` | key |", "| `zork2` (2026-10-02) | key |")


def rules_md(*addresses, checked="2026-10-01"):
    """A made-up docs/platform-rules.md: one rule a page, in the shape of the real file."""
    return "# Made-up rules\n\n## A made-up store\n\n" + "".join(
        f"- A made-up rule {n}.\n  Source: <{a}>. Checked: {checked}.\n\n"
        for n, a in enumerate(addresses, 1))


def entry(h, changed="", unstable=False):
    return {"hash": h, "changed": changed, "unstable": unstable}


def rule_hash(address, n=0):
    return watch_fetch.page_hash(rule_text(address, n))


def rule_state(**extra):
    """budget_state() whose rule pages STORE[:2] are known, with their hashes."""
    return {**budget_state(), "fact_pages": {a: entry(rule_hash(a)) for a in STORE[:2]},
            **extra}


class Twice:
    """rule_page: each read of an address in `differ` gives other sections (as a page with a
    token in its HTML would); each address in `fail` raises from read number `fail_from`."""

    def __init__(self, differ=(), fail=(), fail_from=1):
        self.differ, self.fail, self.fail_from, self.count = set(differ), set(fail), fail_from, {}

    def __call__(self, address):
        n = self.count[address] = self.count.get(address, 0) + 1
        if address in self.fail and n >= self.fail_from:
            raise ValueError(f"planted-detail {address}")
        return rule_text(address, n if address in self.differ else 0)


def test_rule_pages_max_is_forty():
    assert watch_fetch.RULE_PAGES_MAX == 40


def test_the_rules_file_is_the_one_of_this_checkout():
    from pathlib import Path

    assert Path(__file__).parents[1] / "docs/platform-rules.md" == watch_fetch.RULES_FILE


def test_plan_run_counts_a_failed_rule_page_and_names_store_rules_on_the_third_day():
    meta = {**META, STORE[0]: {"client": "Store rules", "kind": "rule-page", "url": STORE[0]}}
    _, state = plan_run(old({"s": {}}, fails={STORE[0]: 2}), {"s": [], STORE[0]: None}, meta)
    assert state["fails"][STORE[0]] == FAIL_DAYS
    [item] = state["kept"]
    assert item["title"] == f"Cannot read {STORE[0]} for 3 days"
    assert item["client"] == "Store rules" and item["url"] == STORE[0]
    assert item["changed"] == "This page of the store rules could not be read."


def test_plan_run_never_compares_a_rule_page_and_makes_no_piece_of_it():
    meta = {**META, STORE[0]: {"client": "Store rules", "kind": "rule-page", "url": STORE[0]}}
    state = old({"s": {}, STORE[0]: {"Rule": "older"}}, fails={STORE[0]: 2})
    pieces, new = plan_run(state, {"s": [], STORE[0]: rule_text(STORE[0])}, meta)
    assert pieces == [] and new["fails"][STORE[0]] == 0
    assert new["sources"][STORE[0]] == {"Rule": "older"}
    _, first = plan_run(old({}), {STORE[1]: rule_text(STORE[1])},
                        {STORE[1]: {**meta[STORE[0]], "url": STORE[1]}})
    assert STORE[1] not in first["sources"]


def test_main_reads_each_rule_page_as_a_source_of_kind_rule_page(tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys,
                                        rules=rules_md(*STORE[:2]), state=rule_state())
    assert read == DOCS + STORE[:2]
    for address in STORE[:2]:
        assert planned["meta"][address] == {"client": "Store rules", "kind": "rule-page",
                                            "url": address}
        assert planned["fetched"][address] == rule_text(address)
    assert out["pieces"] == [] and err == ""
    assert out["state"]["fact_pages"] == rule_state()["fact_pages"]


def test_a_list_page_is_hashed_from_the_sections_already_read(tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, list_text=STALE_LIST)
    assert read == DOCS
    pages = out["state"]["fact_pages"]
    assert pages == {page: entry(watch_fetch.page_hash(planned["fetched"][page]))
                     for page in DOCS[:2]}


def test_a_page_both_in_the_list_and_the_rules_is_read_once_as_the_list_page(
        tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, list_text=STALE_LIST,
                                        rules=rules_md(DOCS[0], STORE[0]))
    assert read == DOCS + [STORE[0], STORE[0]]
    assert planned["meta"][DOCS[0]]["kind"] == "doc"
    assert out["state"]["fact_pages"][DOCS[0]] == entry(
        watch_fetch.page_hash(planned["fetched"][DOCS[0]]))


def test_a_list_source_with_a_fragment_is_kept_by_its_page(tmp_path, monkeypatch, capsys):
    text = STALE_LIST.replace(f"| {DOCS[0]} |", f"| {DOCS[0]}#a-part |")
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, list_text=text,
                                        rules=rules_md(DOCS[0]))
    assert DOCS[0] in out["state"]["fact_pages"]
    assert DOCS[0] + "#a-part" not in out["state"]["fact_pages"]
    # The rules name the same page: it is not read a second time as a rule page.
    assert read.count(DOCS[0] + "#a-part") == 1 and DOCS[0] not in read


def test_a_new_rule_page_is_read_twice_and_a_known_one_once(tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, state=rule_state(),
                                        rules=rules_md(*STORE[:3]))
    assert read == DOCS + STORE[:2] + [STORE[2], STORE[2]]
    assert out["state"]["fact_pages"][STORE[2]] == entry(rule_hash(STORE[2]))


def test_a_changed_rule_page_is_read_twice_and_its_day_is_today(tmp_path, monkeypatch, capsys):
    state = rule_state()
    state["fact_pages"][STORE[0]] = entry("older", "2026-10-05")
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, state=state,
                                        rules=rules_md(*STORE[:2]))
    assert read == DOCS + [STORE[0], STORE[0], STORE[1]]
    assert out["state"]["fact_pages"][STORE[0]] == entry(rule_hash(STORE[0]), TODAY)


def unstable_title(address):
    """The title for a page of STORE: the whole address does not fit under 80 characters with
    this ending, so the tail of its path stands for it (watch_stale's titles)."""
    return f"{address.removeprefix('https://stores.example.org/')} cannot be watched: it " \
        "reads differently twice"


def test_two_reads_that_differ_mark_the_page_unstable_and_say_so_once(
        tmp_path, monkeypatch, capsys):
    rules = rules_md(*STORE[:2])
    state = rule_state(fact_pages={STORE[0]: entry(rule_hash(STORE[0]))})
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, state=state, rules=rules,
                                        rule_page=Twice(differ={STORE[1]}))
    assert read == DOCS + [STORE[0], STORE[1], STORE[1]]
    assert out["state"]["fact_pages"][STORE[1]] == entry("", "", True)
    [item] = out["state"]["kept"]
    assert item["title"] == unstable_title(STORE[1]) and item["client"] == "Store rules"
    assert (item["effect"], item["severity"], item["sure"]) == ("unknown", "minor", True)
    assert item["url"] == STORE[1] and set(item) == set(_moved_item(
        {"verdict": "moved", "address": "a", "to": "b", "client": ""}))
    assert out["state"]["fails"][STORE[1]] == 0
    # From then on: not read, not in meta, never a failed read, not said again.
    state = out["state"]
    for _ in range(FAIL_DAYS):
        again, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, state=state,
                                              rules=rules, rule_page=Twice(differ={STORE[1]}))
        assert read == DOCS + [STORE[0]] and STORE[1] not in planned["meta"]
        state = again["state"]
    assert state["fails"][STORE[1]] == 0
    assert [k["title"] for k in state["kept"]] == [unstable_title(STORE[1])]
    assert state["fact_pages"][STORE[1]] == entry("", "", True)


def test_a_changed_page_that_then_reads_differently_keeps_its_old_entry_as_unstable():
    facts = [watch_fetch.Fact(STORE[0], "2026-10-01", "A made-up store, line 5", "Store rules")]
    state = old({}, fact_pages={STORE[0]: entry("h1", "2026-10-09")}, stale_week=WEEK)
    new = watch_fetch.plan_stale(state, facts, {STORE[0]: None}, {STORE[0]},
                                 date(2026, 11, 16), WEEK)
    assert new["fact_pages"][STORE[0]] == entry("h1", "2026-10-09", True)
    assert [k["title"] for k in new["kept"]] == [unstable_title(STORE[0])]


def test_the_unstable_title_stays_under_80_for_a_long_address():
    address = "https://stores.example.org/" + "/".join(["long-part-of-a-path"] * 6)
    facts = [watch_fetch.Fact(address, "2026-10-01", "A made-up store, line 5", "Store rules")]
    new = watch_fetch.plan_stale(old({}), facts, {}, {address}, date(2026, 11, 16), WEEK)
    [item] = new["kept"]
    assert len(item["title"]) <= 79
    assert item["title"].endswith(" cannot be watched: it reads differently twice")
    assert item["url"] == address


def test_a_failed_second_read_is_a_failed_read(tmp_path, monkeypatch, capsys):
    rules = rules_md(STORE[0])
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, rules=rules,
                                        rule_page=Twice(fail={STORE[0]}, fail_from=2))
    assert read == DOCS + [STORE[0], STORE[0]] and planned["fetched"][STORE[0]] is None
    assert out["state"]["fails"][STORE[0]] == 1
    assert STORE[0] not in out["state"].get("fact_pages", {})
    assert f"cannot read {STORE[0]}: ValueError" in err and "planted" not in err


def test_a_refused_rule_page_is_a_failed_read_and_cannot_read_on_the_third_day(
        tmp_path, monkeypatch, capsys):
    # Review Focus 3: a redirect off its host or address raises ValueError in the read.
    rules = rules_md(STORE[0])
    state = {**budget_state(), "fact_pages": {STORE[0]: entry("h1", "2026-10-09")}}
    state["fails"][STORE[0]] = 2
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, rules=rules, state=state,
                                        rule_page=Twice(fail={STORE[0]}))
    assert read == DOCS + [STORE[0]]
    assert out["state"]["fails"][STORE[0]] == FAIL_DAYS
    [item] = [k for k in out["state"]["kept"] if k["title"].startswith("Cannot read")]
    assert item["title"] == f"Cannot read {STORE[0]} for 3 days"
    assert item["client"] == "Store rules"
    assert out["state"]["fact_pages"][STORE[0]] == entry("h1", "2026-10-09")
    assert "planted" not in err and "planted" not in planned["out_text"]


def test_at_most_rule_pages_max_reads_and_the_rest_keep_their_entry(
        tmp_path, monkeypatch, capsys):
    # Twenty-five new pages: twenty are read twice; the second read counts.
    known = {a: entry("h-old", "2026-10-09") for a in STORE[20:25]}
    state = {**budget_state(), "fact_pages": known}
    rules = rules_md(*STORE[:25])
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, rules=rules, state=state)
    rule_reads = read[len(DOCS):]
    assert len(rule_reads) == watch_fetch.RULE_PAGES_MAX
    assert rule_reads == [a for a in STORE[:20] for _ in range(2)]
    for address in STORE[20:25]:
        assert address not in planned["meta"] and address not in planned["fetched"]
        assert out["state"]["fact_pages"][address] == known[address]
        assert address not in out["state"]["fails"]
    assert err == "40 reads of rule pages, the most a run, are used; left for tomorrow: 5.\n"
    # The next run starts at the first page left unread.
    again, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, rules=rules,
                                          state=out["state"])
    assert read[len(DOCS):] == [a for a in STORE[20:25] for _ in range(2)] + STORE[:20]
    assert err == ""


def test_rule_pages_wait_once_the_page_budget_is_spent(tmp_path, monkeypatch, capsys):
    # Review Focus 10: the list's pages and the rules' pages share one budget.
    rules = rules_md(*STORE[:2])
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, rules=rules,
                                        state=rule_state(), slow_after=3)
    assert read == DOCS[:3]
    assert not [a for a in STORE if a in planned["meta"] or a in out["state"]["fails"]]
    assert out["state"]["fact_pages"] == rule_state()["fact_pages"]
    assert not [k for k in out["state"]["kept"] if k["title"].startswith("Cannot read")]
    assert err.splitlines()[-1] == ("Out of time for rule pages after 420 seconds; left for "
                                    "tomorrow: 2.")


def test_rule_pages_stop_when_the_budget_runs_out_in_them(tmp_path, monkeypatch, capsys):
    rules = rules_md(*STORE[:4])
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, rules=rules,
                                        state=rule_state(), slow_after=len(DOCS) + 1)
    assert read == DOCS + [STORE[0]]
    assert set(STORE[:4]) & set(planned["meta"]) == {STORE[0]}
    assert out["state"]["rule_start"] == 1


def test_a_new_page_whose_second_read_finds_no_time_comes_first_the_next_run(
        tmp_path, monkeypatch, capsys):
    rules = rules_md(*STORE[:4])
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, rules=rules,
                                        state=rule_state(), slow_after=len(DOCS) + 3)
    # STORE[2] is new: its first read used the last of the time, so no second read.
    assert read == DOCS + STORE[:3]
    assert planned["fetched"][STORE[2]] == rule_text(STORE[2])
    assert out["state"]["fails"][STORE[2]] == 0 and out["state"]["rule_start"] == 2
    assert STORE[2] not in out["state"]["fact_pages"]
    again, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, rules=rules,
                                          state=out["state"])
    assert read[len(DOCS):] == [STORE[2], STORE[2], STORE[3], STORE[3], STORE[0], STORE[1]]


def test_the_rule_pages_are_read_in_sorted_order_from_rule_start():
    pages = dict.fromkeys(STORE[:3])
    assert watch_fetch.page_order({"rule_start": 1}, pages, key="rule_start") == [
        STORE[1], STORE[2], STORE[0]]
    assert watch_fetch.page_order({"page_start": 1}, pages, key="rule_start") == STORE[:3]


def test_no_page_text_is_in_the_output_the_memory_or_the_log(tmp_path, monkeypatch, capsys):
    rules = rules_md(*STORE[:3])
    out, err, read, planned = fetch_run(
        tmp_path, monkeypatch, capsys, list_text=STALE_LIST, rules=rules, state=rule_state(),
        rule_page=Twice(differ={STORE[2]}))
    assert "planted" not in planned["out_text"] and "made-up rule text" not in planned["out_text"]
    assert "planted" not in err and not any("planted" in line for line in planned["facts"])


def test_one_line_says_how_many_facts_and_what_was_skipped(tmp_path, monkeypatch, capsys):
    rules = rules_md(*STORE[:3]) + "- A rule with no date.\n  Source: <https://x.example.org/a>.\n"
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, list_text=STALE_LIST,
                                        rules=rules)
    assert planned["facts"] == [
        "Facts with a page and a date: 5 (2 in the list, 3 in the rules); skipped for want of a "
        "date: 3 rows of the list (CX-03, CX-04, CX-05), 1 in the rules (line 15).\n"]


def test_the_facts_line_names_at_most_twenty_of_each_then_how_many_more(
        tmp_path, monkeypatch, capsys):
    rows = "".join(f"| `zork{n}` | key | `src/a.py` | scan | same | {DOCS[0]} |\n"
                   for n in range(6, 30))
    rules = "".join(f"- A rule with no date {n}.\n  Source: <https://x.example.org/{n}>.\n\n"
                    for n in range(22))
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, rules=rules,
                                        list_text=BUDGET_LIST + rows)
    ids = ", ".join(f"CX-{n:02d}" for n in range(1, 21))
    lines = ", ".join(str(2 + 3 * n) for n in range(20))
    assert planned["facts"] == [
        "Facts with a page and a date: 0 (0 in the list, 0 in the rules); skipped for want of a "
        f"date: 29 rows of the list ({ids} and 9 more), 22 in the rules (lines {lines} and 2 "
        "more).\n"]


def test_with_nothing_skipped_the_facts_line_names_nothing(tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, list_text=STALE_LIST.replace(
        "| `zork3` | key |", "| `zork3` (2026-10-03) | key |").replace(
        "| `zork4` | key |", "| `zork4` (2026-10-04) | key |").replace(
        "| `zork5` | key |", "| `zork5` (2026-10-05) | key |"))
    assert planned["facts"] == [
        "Facts with a page and a date: 5 (5 in the list, 0 in the rules); skipped for want of a "
        "date: 0 rows of the list, 0 in the rules.\n"]


# plan_stale: the last day each page changed, and once a week the stale pages

DAY_ONE = date(2026, 11, 16)
FACTS = [
    watch_fetch.Fact(STORE[0], "2026-10-01", "A made-up store, line 5", "Store rules"),
    watch_fetch.Fact(STORE[0], "2026-10-20", "A made-up store, line 9", "Store rules"),
    watch_fetch.Fact(STORE[1], "2026-10-01", "A made-up store, line 13", "Store rules"),
    watch_fetch.Fact(DOCS[0], "2026-10-01", "CC-01", "claude-code"),
]


def stale_plan(state, hashes, today=DAY_ONE, unstable=(), facts=FACTS):
    return watch_fetch.plan_stale(state, facts, hashes, set(unstable), today,
                                  watch_fetch.week_of(today))


def stale_titles(state):
    return [k["title"] for k in state["kept"] if k["title"].endswith("were checked")]


def test_the_first_run_keeps_each_hash_and_makes_no_item():
    new = stale_plan(old({}), {STORE[0]: "a", STORE[1]: "b", DOCS[0]: "c"})
    assert new["fact_pages"] == {STORE[0]: entry("a"), STORE[1]: entry("b"), DOCS[0]: entry("c")}
    assert new["kept"] == [] and new["stale_week"] == "2026-W47"


def test_a_changed_hash_sets_today_and_a_new_week_tells_it_once():
    first = stale_plan(old({}), {STORE[0]: "a", STORE[1]: "b"})
    tuesday = DAY_ONE + timedelta(days=1)
    changed = stale_plan(first, {STORE[0]: "a2", STORE[1]: "b"}, today=tuesday)
    assert changed["fact_pages"][STORE[0]] == entry("a2", "2026-11-17")
    assert changed["fact_pages"][STORE[1]] == entry("b")
    # Same week: nothing yet.
    assert changed["kept"] == []
    monday = DAY_ONE + timedelta(days=7)
    told = stale_plan(changed, {STORE[0]: "a2", STORE[1]: "b"}, today=monday)
    [item] = told["kept"]
    assert item["title"] == f"{STORE[0]} changed after its facts were checked"
    assert item["changed"] == ("The page changed on 2026-11-17, after these 2 facts were "
                               "checked: A made-up store, line 5; A made-up store, line 9.")
    assert told["fact_pages"][STORE[0]] == entry("a2", "2026-11-17")
    assert told["stale_week"] == "2026-W48"
    # The same week again adds nothing.
    assert stale_plan(told, {STORE[0]: "a2"}, today=monday + timedelta(days=1))["kept"] == \
        told["kept"]


def test_a_stale_page_comes_again_each_week_until_the_file_has_later_dates():
    state = old({}, fact_pages={STORE[0]: entry("a", "2026-11-10")}, stale_week="2026-W46")
    week1 = stale_plan(state, {STORE[0]: "a"})
    assert stale_titles(week1) == [f"{STORE[0]} changed after its facts were checked"]
    route_left = {**week1, "kept": []}
    week2 = stale_plan(route_left, {}, today=DAY_ONE + timedelta(days=7))
    assert stale_titles(week2) == [f"{STORE[0]} changed after its facts were checked"]
    fixed = [f._replace(checked="2026-11-12") for f in FACTS]
    week3 = stale_plan({**week2, "kept": []}, {}, today=DAY_ONE + timedelta(days=14), facts=fixed)
    assert week3["kept"] == []


def test_a_stale_item_already_kept_is_not_added_twice():
    state = old({}, fact_pages={STORE[0]: entry("a", "2026-11-10")}, stale_week="2026-W46")
    week1 = stale_plan(state, {})
    again = stale_plan({**week1, "stale_week": "2026-W46"}, {})
    assert stale_titles(again) == [f"{STORE[0]} changed after its facts were checked"]


def test_a_page_not_read_keeps_its_entry_and_one_no_fact_names_is_dropped():
    state = old({}, fact_pages={STORE[0]: entry("a", "2026-11-10"), STORE[9]: entry("z")})
    new = stale_plan(state, {STORE[0]: None})
    assert new["fact_pages"] == {STORE[0]: entry("a", "2026-11-10")}


def test_a_page_never_read_has_no_entry():
    assert stale_plan(old({}), {})["fact_pages"] == {}


def test_an_unstable_page_is_never_compared_and_its_older_day_still_counts():
    state = old({}, fact_pages={STORE[0]: entry("a", "2026-11-10", True)},
                stale_week="2026-W46")
    new = stale_plan(state, {STORE[0]: "other"}, unstable={STORE[0]})
    assert new["fact_pages"][STORE[0]] == entry("a", "2026-11-10", True)
    assert [k["title"] for k in new["kept"]] == [
        f"{STORE[0]} changed after its facts were checked"]


@pytest.mark.parametrize("bad", [None, "a", 3, [], {"changed": "2026-11-10"},
                                 {"hash": 3, "changed": ""}])
def test_an_entry_of_another_shape_is_read_as_a_new_page(bad):
    new = stale_plan(old({}, fact_pages={STORE[0]: bad}), {STORE[0]: "a"})
    assert new["fact_pages"][STORE[0]] == entry("a")


@pytest.mark.parametrize("pages", [None, [], "x"])
def test_fact_pages_of_another_shape_start_again(pages):
    new = stale_plan(old({}, fact_pages=pages), {STORE[0]: "a"})
    assert new["fact_pages"] == {STORE[0]: entry("a")}


def test_a_changed_day_or_unstable_of_another_shape_is_read_as_none():
    bad = {STORE[0]: {"hash": "a", "changed": "2026-13-01", "unstable": "yes"}}
    new = stale_plan(old({}, fact_pages=bad), {STORE[0]: "a"})
    assert new["fact_pages"][STORE[0]] == entry("a")


def test_plan_stale_does_not_change_its_input():
    state = old({}, fact_pages={STORE[0]: entry("a", "2026-11-10")})
    before = copy.deepcopy(state)
    stale_plan(state, {STORE[0]: "b"}, unstable={STORE[1]})
    assert state == before


def test_the_stale_and_unstable_items_render_in_the_summary_and_are_never_urgent():
    from watch_post import render_summary
    from watch_route import route

    state = old({}, fact_pages={STORE[0]: entry("a", "2026-11-10")}, stale_week="2026-W46",
                urgent={"week": "", "count": 0}, summary_week="2026-W46", tries={})
    kept = stale_plan(state, {}, unstable={STORE[1]})
    assert len(kept["kept"]) == 2
    inp = {"pieces": [], "known_titles": [], "list": "", "files": {}}
    plan = route([], kept, [], inp, DAY_ONE)
    assert plan.urgent == [] and len(plan.summary) == 2
    _, body, full = render_summary(plan.summary, DAY_ONE)
    assert full == [] and unstable_title(STORE[1]) in body
    assert f"{STORE[0]} changed after its facts were checked" in body


# read_rule_page: exactly the address written in the rules file (Review Focus 3)


def rule_web(pages):
    """A fake web of `pages` (address: (status, headers, body)); an address not there is 404."""
    from tests.test_doc_address import FakeWeb

    return FakeWeb(pages)


MD_RULE = (200, {"Content-Type": "text/markdown"}, b"## Rule\nA made-up rule.\n")
HTML_RULE = (200, {"Content-Type": "text/html"}, b"<h2>Rule</h2><p>A made-up rule.</p>")
OFF = "https://stores.example.org/rules/submit"


def asked(web):
    return [r.full_url for r in web.asked]


def test_a_rule_page_on_a_config_host_is_read_through_get_doc():
    address = "https://code.claude.com/docs/en/planted-rules"
    web = rule_web({address + ".md": MD_RULE})
    found = watch_fetch.read_rule_page(address, FEED_HOSTS, handlers=(web,))
    assert [s.key for s in found] == ["Rule"] and asked(web) == [address + ".md"]


def test_a_rule_page_off_the_config_hosts_is_read_at_its_address_only():
    web = rule_web({OFF: HTML_RULE})
    found = watch_fetch.read_rule_page(OFF, FEED_HOSTS, handlers=(web,))
    assert [s.key for s in found] == ["Rule"] and asked(web) == [OFF]


def test_a_redirect_under_the_same_address_is_followed():
    web = rule_web({OFF: (301, {"Location": OFF + "/"}, b""), OFF + "/": HTML_RULE})
    found = watch_fetch.read_rule_page(OFF, FEED_HOSTS, handlers=(web,))
    assert [s.key for s in found] == ["Rule"] and asked(web) == [OFF, OFF + "/"]


@pytest.mark.parametrize("answer, error", [
    ((301, {"Location": "https://planted.example.net/rules/submit"}, b""), ValueError),
    ((302, {"Location": "https://stores.example.org/other/submit"}, b""), ValueError),
    ((301, {"Location": "https://stores.example.org/"}, b""), ValueError),
    ((301, {"Location": "http://stores.example.org/rules/submit"}, b""), ValueError),
    ((200, {"Content-Type": "text/html"}, b"x" * (3 * 1024 * 1024)), OSError),
    ((500, {}, b"planted-detail"), OSError),
])
def test_a_rule_page_that_leaves_its_address_is_too_big_or_fails_raises(answer, error):
    web = rule_web({OFF: answer})
    with pytest.raises(error):
        watch_fetch.read_rule_page(OFF, FEED_HOSTS, handlers=(web,))
    assert asked(web) == [OFF]


def test_the_config_hosts_still_refuse_a_rule_page_after_it_is_read():
    hosts = load_hosts()
    before = list(hosts)
    watch_fetch.read_rule_page(OFF, hosts, handlers=(rule_web({OFF: HTML_RULE}),))
    from doc_address import allowed

    assert hosts == before and not allowed(OFF, hosts) and not allowed(OFF, load_hosts())


def test_a_rule_page_on_a_config_host_follows_no_redirect_off_the_config_hosts():
    address = "https://code.claude.com/docs/en/planted-rules"
    web = rule_web({address + ".md": (301, {"Location": OFF}, b"")})
    with pytest.raises(ValueError):
        watch_fetch.read_rule_page(address, FEED_HOSTS, handlers=(web,))
    assert asked(web) == [address + ".md"]


@pytest.mark.parametrize("address", ["https://me@stores.example.org/rules/submit",
                                     "https://stores.example.org:8443/rules/submit",
                                     "https://stores.example.org/rules/submit?x=1"])
def test_an_address_with_a_user_a_port_or_a_query_is_refused_before_any_request(address):
    web = rule_web({})
    with pytest.raises(ValueError):
        watch_fetch.read_rule_page(address, FEED_HOSTS, handlers=(web,))
    assert asked(web) == []


BLOB = "https://github.com/example-org/rules/blob/main/docs/a-rule.mdx"
RAW = "https://raw.githubusercontent.com/example-org/rules/main/docs/a-rule.mdx"


def test_a_github_blob_address_is_read_from_its_raw_file():
    web = rule_web({RAW: (200, {"Content-Type": "text/plain"}, b"## Rule\nA made-up rule.\n")})
    found = watch_fetch.read_rule_page(BLOB, FEED_HOSTS, handlers=(web,))
    assert [s.key for s in found] == ["Rule"] and asked(web) == [RAW]
    assert watch_fetch.rule_read_address(BLOB) == RAW
    assert watch_fetch.rule_read_address(
        "https://github.com/Example/brew/blob/HEAD/Library/a.rb") == (
        "https://raw.githubusercontent.com/Example/brew/HEAD/Library/a.rb")


@pytest.mark.parametrize("address", [
    "https://github.com/example-org/rules", "https://github.com/example-org/rules/tree/main/x",
    "https://docs.example.org/blob/main/x", "https://github.com/example-org/blob/main"])
def test_an_address_that_is_no_blob_is_read_as_it_is(address):
    assert watch_fetch.rule_read_address(address) == address


@pytest.mark.parametrize("target", [
    "https://raw.githubusercontent.com/example-org/rules/main/docs/other.mdx",
    "https://raw.githubusercontent.com/planted/rules/main/docs/a-rule.mdx",
    BLOB, "https://planted.example.net/a-rule.mdx"])
def test_the_raw_read_follows_no_redirect_off_its_own_path(target):
    web = rule_web({RAW: (301, {"Location": target}, b"")})
    with pytest.raises(ValueError):
        watch_fetch.read_rule_page(BLOB, FEED_HOSTS, handlers=(web,))
    assert asked(web) == [RAW]


def test_main_keeps_the_blob_address_in_meta_and_the_memory(tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, rules=rules_md(BLOB))
    assert read == DOCS + [BLOB, BLOB]
    assert planned["meta"][BLOB]["url"] == BLOB
    assert list(out["state"]["fact_pages"]) == [BLOB]


def test_a_menu_or_a_script_does_not_change_an_html_page_hash():
    one = sections("<nav>Menu one</nav><script>var t='1';</script><h2>Rule</h2><p>Same.</p>",
                   "text/html")
    two = sections("<nav>Menu two</nav><script>var t='2';</script><h2>Rule</h2><p>Same.</p>",
                   "text/html")
    assert watch_fetch.page_hash(one) == watch_fetch.page_hash(two)


def test_the_unstable_item_shows_its_address_only_as_its_url_when_it_may_be_shown():
    for address, url in ((STORE[0], STORE[0]), ("https://stores.example.org/a|b", "")):
        facts = [watch_fetch.Fact(address, "2026-10-01", "line 5", "Store rules")]
        [item] = watch_fetch.plan_stale(old({}), facts, {}, {address}, DAY_ONE, WEEK)["kept"]
        assert item["url"] == url
        assert all(address not in item[k] for k in ("changed", "fix", "why"))



# The final review's fixes (Task 7.2)


def test_a_rule_page_follows_no_redirect_to_a_longer_name_or_out_of_the_root():
    for answer in ((301, {"Location": OFF + "x"}, b""), (301, {"Location": OFF + "-other"}, b"")):
        web = rule_web({OFF: answer})
        with pytest.raises(ValueError):
            watch_fetch.read_rule_page(OFF, FEED_HOSTS, handlers=(web,))
        assert asked(web) == [OFF]
    deeper = OFF + "/part"
    web = rule_web({OFF: (301, {"Location": deeper}, b""), deeper: HTML_RULE})
    assert [s.key for s in watch_fetch.read_rule_page(OFF, FEED_HOSTS, handlers=(web,))] == [
        "Rule"]


@pytest.mark.parametrize("address", ["https://stores.example.org", "https://stores.example.org/"])
def test_a_rule_page_at_the_root_of_its_host_follows_no_redirect_off_the_root(address):
    web = rule_web({address: (301, {"Location": "https://stores.example.org/en/"}, b"")})
    with pytest.raises(ValueError):
        watch_fetch.read_rule_page(address, FEED_HOSTS, handlers=(web,))
    assert asked(web) == [address]


def test_a_raw_read_follows_no_redirect_to_a_longer_name():
    web = rule_web({RAW: (301, {"Location": RAW + "x"}, b"")})
    with pytest.raises(ValueError):
        watch_fetch.read_rule_page(BLOB, FEED_HOSTS, handlers=(web,))
    assert asked(web) == [RAW]


def rule_meta(address):
    return {address: {"client": "Store rules", "kind": "rule-page", "url": address}}


@pytest.mark.parametrize("address, url", [
    ("https://stores.example.org/" + "/".join(["long-part-of-a-path"] * 4) + "/the-rules", True),
    ("https://stores.example.org/a|b", False),
])
def test_a_rule_pages_cannot_read_item_stays_under_80_and_shows_only_a_showable_url(address, url):
    _, state = plan_run(old({}, fails={address: 2}), {address: None}, rule_meta(address))
    [item] = state["kept"]
    assert len(item["title"]) <= 79
    assert item["title"].startswith("Cannot read ") and item["title"].endswith(" for 3 days")
    assert item["url"] == (address if url else "")
    assert address not in item["changed"] and item["client"] == "Store rules"


def test_a_rule_pages_long_cannot_read_title_uses_the_tail_of_its_path():
    address = "https://stores.example.org/" + "x" * 60 + "/the-rules"
    _, state = plan_run(old({}, fails={address: 2}), {address: None}, rule_meta(address))
    assert state["kept"][0]["title"] == "Cannot read the-rules for 3 days"


def test_the_cannot_read_items_of_doc_pages_and_sources_keep_their_titles():
    long = "https://docs.example.com/a/" + "x" * 90
    meta = {**META, long: {"client": "codex", "kind": "doc", "url": long}}
    _, state = plan_run(old({}, fails={"s": 2, long: 2}), {"s": None, long: None}, meta)
    assert [k["title"] for k in state["kept"]] == [
        "Cannot read s for 3 days", f"Cannot read {long} for 3 days"]
    assert state["kept"][1]["changed"] == f"{long} could not be read"


def rule_out_of_time(count):
    pages = "1 rule page was" if count == 1 else f"{count} rule pages were"
    return f"{pages} not read for {FAIL_DAYS} runs: out of time"


def test_rule_pages_left_unread_three_runs_in_a_row_make_one_item(tmp_path, monkeypatch, capsys):
    rules = rules_md(*STORE[:2])
    state = rule_state()
    for run in range(1, 5):
        out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, rules=rules,
                                            state=state, slow_after=3)
        state = out["state"]
        assert state["rule_skips"] == {STORE[0]: run, STORE[1]: run}
        titles = [k["title"] for k in state["kept"] if "not read for" in k["title"]]
        # Said on the third run, once; the doc pages' item is its own.
        assert titles.count(rule_out_of_time(2)) == (0 if run < 3 else 1)
    [item] = [k for k in state["kept"] if k["title"] == rule_out_of_time(2)]
    assert item["client"] == "Store rules" and item["url"] == ""
    assert f"`{STORE[0]}`, `{STORE[1]}`" in item["changed"]
    again, *_ = fetch_run(tmp_path, monkeypatch, capsys, rules=rules, state=state)
    assert again["state"]["rule_skips"] == {}


def test_a_rule_page_whose_read_was_started_is_not_skipped(tmp_path, monkeypatch, capsys):
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, rules=rules_md(*STORE[:4]),
                                        state=rule_state(), slow_after=len(DOCS) + 1)
    assert out["state"]["rule_skips"] == {STORE[1]: 1, STORE[2]: 1, STORE[3]: 1}


def test_the_log_says_why_the_rule_reads_stopped_when_they_stopped(tmp_path, monkeypatch, capsys):
    # The 40th read hits the cap and also uses the last of the time: the cap stopped them.
    rules = rules_md(*STORE[:25])
    out, err, read, planned = fetch_run(tmp_path, monkeypatch, capsys, rules=rules,
                                        slow_after=len(DOCS) + watch_fetch.RULE_PAGES_MAX)
    assert err == "40 reads of rule pages, the most a run, are used; left for tomorrow: 5.\n"
    assert watch_fetch.read_rules(STORE[:2], {}, rule_text, lambda: False).stopped == "time"
    assert watch_fetch.read_rules(STORE[:2], {}, rule_text, lambda: True).stopped == ""


def test_the_summary_names_the_rules_file_when_it_holds_a_store_rule_item():
    from watch_post import render_summary

    state = old({}, fact_pages={STORE[0]: entry("a", "2026-11-10")}, stale_week="2026-W46")
    kept = stale_plan(state, {})["kept"]
    _, body, _ = render_summary(kept, DAY_ONE)
    footer = body.split("**When you fix one:**")[1]
    assert "`docs/clients.md`" in footer and "`docs/platform-rules.md` in kitden-sdlc" in footer
    list_item = {**kept[0], "client": "codex"}
    _, body, _ = render_summary([list_item], DAY_ONE)
    footer = body.split("**When you fix one:**")[1]
    assert "`docs/clients.md`" in footer and "platform-rules.md" not in footer


def test_a_title_shown_over_four_weeks_ago_is_no_longer_known(tmp_path, monkeypatch, capsys):
    today = watch_fetch.date.today()
    shown = [{"title": f"w{n}", "client": "codex", "row": "", "grade": 2,
              "week": week_of(today - timedelta(weeks=n))} for n in (4, 5)]
    out, *_ = fetch_run(tmp_path, monkeypatch, capsys, rules=rules_md(*STORE[:1]),
                        state={**rule_state(), "shown": shown})
    assert "w4" in out["known_titles"] and "w5" not in out["known_titles"]
