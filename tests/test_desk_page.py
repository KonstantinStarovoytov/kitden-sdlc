"""The desk page (docs/desk): its words match the ci-failure issues', its headline follows the
bench, every text goes in as text, and a link goes only to GitHub or a store Kitden is published in.
view.js runs in Node; without Node those tests are skipped."""
import json
import re
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest

import count_reviews
import desk_bench
import desk_post
import desk_tests
from tests.test_desk_bench import JOB_URL, night_line, use_chart, use_line, use_point
from tests.test_desk_post import DESK
from tests.test_desk_tests import (
    CASE,
    CHROME,
    DEC_1,
    FIXTURE_INDEX,
    INDEX,
    NIGHT,
    PAGE_LEGS,
    REPO,
    SHA,
    WEBKIT,
    known,
)
from tests.test_desk_tests import NOW as DEC_2
from tests.test_desk_tests import line as nightly_line

ROOT = Path(__file__).resolve().parent.parent
VIEW = ROOT / "docs/desk/view.js"
PAGE = (ROOT / "docs/desk/index.html").read_text()
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="Node is not installed")
NOW = datetime(2026, 11, 17, 7, tzinfo=UTC)
ALLOWED = re.compile(r"^https://(github\.com|pypi\.org|registry\.modelcontextprotocol\.io|"
                     r"glama\.ai|mcprush\.com)/")

# Reads {call, desk, file, now} as JSON on stdin and prints what view.js gives back, as JSON.
RUNNER = """
const m = await import(process.argv[1]);
let text = '';
for await (const chunk of process.stdin) text += chunk;
const input = JSON.parse(text);
// For 'release', `desk` is {url: body} of saved GitHub answers; 404 is a missing file.
const get = async url => {
  if (!Object.hasOwn(input.desk, url)) throw new Error(`no answer for ${url}`);
  const body = input.desk[url];
  return body === 404 ? null : typeof body === 'string' ? body : JSON.stringify(body);
};
const out = input.call === 'consts'
  ? Object.fromEntries(Object.entries(m).filter(([, v]) => typeof v !== 'function'))
  : input.call === 'release'
    ? await m.releaseNow(get, new Date(input.now)).catch(e => ({ error: e.message }))
    : input.call === 'marks' ? m.marks(input.desk)
      : input.call === 'caseBook'
        ? m.caseBook(m.view(input.desk, new Date(input.now)).cases, input.file)
        : m.view(input.desk, new Date(input.now));
process.stdout.write(JSON.stringify(out));
"""


def node(call: str, desk: dict | None = None, now: datetime = NOW, file=None):
    result = subprocess.run(
        [NODE, "--input-type=module", "-e", RUNNER, VIEW.as_uri()],
        input=json.dumps({"call": call, "desk": desk, "file": file, "now": now.isoformat()}),
        capture_output=True, text=True, check=True, timeout=30,
    )
    return json.loads(result.stdout)


def pieces(value):
    """Every piece in a view, however deep: strings, {code}, {b} and {text, href}."""
    if isinstance(value, list):
        for item in value:
            yield from pieces(item)
    elif isinstance(value, dict) and not ({"text", "href"} >= value.keys() or "code" in value
                                          or "b" in value):
        for item in value.values():
            yield from pieces(item)
    else:
        yield value


def hrefs(view) -> list[str]:
    found = [p["href"] for p in pieces(view) if isinstance(p, dict) and "href" in p]
    for key in ("url", "run"):
        found += [v for v in _values(view, key) if isinstance(v, str)]
    return found


def _values(value, key):
    if isinstance(value, dict):
        for k, v in value.items():
            if k == key:
                yield v
            yield from _values(v, key)
    elif isinstance(value, list):
        for item in value:
            yield from _values(item, key)


GREEN_LIGHTS = [{"id": i, "name": i.capitalize(), "state": "green", "why": ""}
                for i in ("works", "clients", "bugs", "agents", "queue")]
NEWEST = {"version": "0.9.2", "at": "2026-11-14T17:20:54Z",
          "url": "https://github.com/KonstantinStarovoytov/kitden/releases/tag/v0.9.2"}
SEEN = {"pypi": {"version": "0.9.2", "at": "2026-11-14T17:20:42Z",
                 "url": "https://pypi.org/project/kitden/0.9.2/"},
        "homebrew": {"version": "0.9.2", "at": None,
                     "url": "https://github.com/konstantinstarovoytov/homebrew-tap"},
        "registry": {"version": "0.9.2", "at": "2026-11-14T17:21:14Z",
                     "url": "https://registry.modelcontextprotocol.io/v0/servers?search="
                            "io.github.KonstantinStarovoytov/kitden"},
        "glama": {"version": None, "listed": True, "note": "Listed",
                  "url": "https://glama.ai/mcp/servers/KonstantinStarovoytov/kitden"},
        "mcprush": {"version": "0.9.2", "at": None,
                    "url": "https://mcprush.com/konstantinstarovoytov/kitden-mcp"}}
GATE = {"sha": "f" * 40, "at": "2026-11-16T18:29:27Z", "state": "green",
        "url": "https://github.com/KonstantinStarovoytov/kitden/actions/runs/5",
        "steps": [{"name": "Lint", "state": "green", "url": None}]}
MAC = "systems (macos-latest, 3.14)"


def desk(history=None, lights=GREEN_LIGHTS, seen=SEEN, gate=GATE, use_chart=None, now=NOW,
         tests=None, cases=None, **changes):
    """A desk.json the way desk_gather writes it, with a bench from `history`."""
    history = history if history is not None else [night_line(1, "2026-11-16"),
                                                   use_line(2, "2026-11-16")]
    bench = desk_bench.bench(history, now, gate_read=gate, newest=NEWEST, seen=seen,
                             issues=[], watch_days=0.5, repo="KonstantinStarovoytov/kitden",
                             use_chart=use_chart, tests=tests, cases=cases)
    return {**DESK, "updated": "2026-11-17T06:41:00Z", "lights": lights, "waiting": [],
            "bench": bench, **changes}


@needs_node
def test_the_page_says_what_the_ci_failure_issues_say():
    consts = node("consts")
    assert consts["MEANS"] == desk_post.MEANS and consts["MEANS_ELSE"] == desk_post.MEANS_ELSE
    assert consts["REPO"] == count_reviews.REPO and consts["NIGHTS"] == desk_bench.NIGHTS
    assert "CHECKS" not in consts and "OVERALL" not in consts  # the issue's, gone with it


@needs_node
def test_all_green_reads_all_good_and_every_store_has_the_release():
    view = node("view", desk())
    assert view["head"] == {"state": "green", "text": "All good."}
    assert view["says"] == "Kitden 0.9.2 is the newest release, and every store has it."
    assert [t["name"] for t in view["stores"]["tiles"]] == [
        "PyPI", "Homebrew", "MCP Registry", "Glama", "MCP Rush", "Claude plugin"]
    assert [t["version"] for t in view["stores"]["tiles"][3:]] == ["Listed", "0.9.2", "Planned"]
    assert view["updated"] == "Updated 19 minutes ago"


@needs_node
def test_a_red_platform_blocks_and_says_which():
    red = "systems (ubuntu-24.04-arm, 3.14)"
    view = node("view", desk([night_line(1, "2026-11-15", {red: "failure"}),
                              night_line(2, "2026-11-16", {red: "failure"})]))
    assert view["head"] == {"state": "red", "text": "Blocked: Linux · arm64 is red."}
    arm = next(r for r in view["bench"]["platforms"] if r["name"] == "Linux · arm64")
    assert arm["since"] == "Red since 15 Nov" and arm["means"] == desk_post.MEANS["systems"]
    assert "failed" not in arm  # What failed says it


def reads(start: str, end: str, name: str) -> set[str]:
    """The keys the page's code reads from `name` (as in `name.key`) between `start` and `end`;
    a `//` comment is not code."""
    assert start in PAGE, f"index.html has no {start!r} any more: point this test at its code"
    part = PAGE.split(start, 1)[1].split(end, 1)[0]
    code = re.sub(r"(^|\s)//.*$", "", part, flags=re.M)
    return set(re.findall(rf"\b{name}\.(\w+)", code))


@needs_node
def test_the_page_reads_only_keys_the_view_gives():
    red = "systems (ubuntu-24.04-arm, 3.14)"
    bench = node("view", desk([night_line(1, "2026-11-16", {red: "failure"})]))["bench"]
    row = next(r for r in bench["platforms"] if r["state"] == "red")
    assert reads("const row = r => {", "return el;", "r") <= row.keys()  # a red row has no `failed`
    view = seen(night(bug_and_flake()))
    failed, entry = view["failed"], view["failed"]["entries"][0]
    panel = ("function failedPanel(f) {", "\n}\n")
    assert reads(*panel, "f") <= failed.keys() and reads(*panel, "e") <= entry.keys()
    assert reads(*panel, "l") <= entry["legs"][0].keys()
    assert reads(*panel, "s") <= entry["steps"][0].keys()
    cases = view["cases"]
    panel = ("function casesPanel(c) {", "\n}\n")
    assert reads(*panel, "c") <= cases.keys() and reads(*panel, "t") <= cases["totals"].keys()
    assert reads(*panel, "tab") <= cases["tabs"][0].keys()
    steps = ("function stepsTable(steps) {", "\n}\n")
    assert reads(*steps, "s") <= entry["steps"][0].keys()
    # An open case: what caseBook gives for one dot, and its tab.
    cases, book = seen(fixture_night())["cases"], case_book()
    first, tab = book[0][0], cases["tabs"][0]
    assert {"sha", "url"} <= cases.keys() and "url" in tab
    panel = ("function caseView(e, tab, nav) {", "\n}\n")
    assert reads(*panel, "e") <= first.keys() and reads(*panel, "tab") <= tab.keys()
    assert reads(*panel, "test") <= first["test"].keys()
    assert reads(*steps, "s") <= first["steps"][0].keys()
    assert reads("function casesPanel(c) {", "\n}\n", "e") <= first.keys()


def test_the_page_names_cases_json_once_beside_desk_json_and_fetches_it_the_same_way():
    assert PAGE.count("cases.json") == 1
    assert "const CASES = new URL('cases.json', DATA).href;" in PAGE
    assert "fetch(DATA, GET)" in PAGE and "fetch(CASES, GET)" in PAGE
    assert ("const GET = { cache: 'no-cache', credentials: 'omit', "
            "referrerPolicy: 'no-referrer' };") in PAGE
    assert "const MAX_BOOK_BYTES = 4_000_000;" in PAGE
    assert "window.renderDesk = (desk, now = new Date(), file) => {" in PAGE


def test_no_script_on_the_page_puts_text_in_as_html():
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML", PAGE)


@needs_node
def test_a_red_browser_engine_blocks_and_says_what_it_means():
    view = node("view", desk([night_line(1, "2026-11-16", {"engines (firefox)": "failure"})]))
    assert view["head"] == {"state": "red", "text": "Blocked: End-to-end in three browsers is red."}
    row = next(r for r in view["bench"]["platforms"] if r["name"] == "End-to-end in three browsers")
    assert [c["label"] for c in row["cells"]] == ["Chrome", "Firefox", "WebKit"]
    assert row["means"] == desk_post.MEANS["engines"]


@needs_node
def test_a_failed_check_on_main_blocks():
    view = node("view", desk(gate={**GATE, "state": "red"}))
    assert view["head"] == {"state": "red", "text": "A check on main failed."}


@needs_node
def test_a_red_cpu_and_memory_night_blocks_and_says_what_it_means():
    view = node("view", desk([night_line(1, "2026-11-16"), use_line(2, "2026-11-16", "failure")]))
    assert view["head"] == {"state": "red", "text": "Blocked: CPU and memory is red."}
    row = next(r for r in view["bench"]["platforms"] if r["name"] == "CPU and memory")
    assert row["means"] == desk_post.MEANS["use"]


@needs_node
def test_compatibility_and_a_store_behind_only_need_a_look():
    red = "clients (ubuntu-latest)"
    view = node("view", desk([night_line(1, "2026-11-16", {red: "failure"})]))
    assert view["head"]["state"] == "amber"
    behind = node("view", desk(seen={**SEEN, "homebrew": {**SEEN["homebrew"], "version": "0.9.1"}}))
    assert behind["head"]["state"] == "amber"
    assert behind["says"] == "Kitden 0.9.2 is the newest release; Homebrew is on 0.9.1."


@needs_node
def test_without_a_bench_the_page_says_parts_were_not_read():
    view = node("view", {**DESK, "lights": GREEN_LIGHTS})
    assert view["head"]["state"] == "grey" and view["bench"] is None and view["gate"] is None


@needs_node
def test_every_strip_has_the_same_length():
    view = node("view", desk())
    strips = [r["nights"] for r in view["bench"]["platforms"] + view["bench"]["compatibility"]]
    assert {len(s) for s in strips} == {desk_bench.NIGHTS}
    assert strips[0][-1]["state"] == "green" and strips[0][0]["state"] == "empty"


def release(run_id, version, first, complete):
    return desk_bench.record(
        "release.yml", {"id": run_id, "created_at": "2026-11-10T00:00:00Z",
                        "head_branch": f"v{version}", "head_sha": f"{run_id:040d}"},
        [{"name": "build (macos-latest)"}], version,
        {"build (macos-latest)": {"first": first, "complete": complete}})


@needs_node
def test_start_up_marks_a_point_only_when_it_is_clearly_slower():
    linux = {"systems (ubuntu-latest, 3.14)": {"first": 0.35, "complete": 0.4}}
    history = [release(1, "0.9.0", 0.5, 0.5), release(2, "0.9.1", 0.5, 0.5),
               release(3, "0.9.2", 0.7, 0.6),
               night_line(9, "2026-11-16", times=linux, version="0.9.2")]
    view = node("view", desk(history))
    s = view["startup"]
    assert s["versions"] == ["0.9.0", "0.9.1", "0.9.2", "main"] and s["newest"] == "main"
    assert s["mainNight"] == "16 Nov"
    mac, intel, lin, _arm = s["rows"]
    assert mac["first"] == "—"  # main's night measured only Linux
    assert lin["first"] == "350 ms" and lin["fastest"] == "fastest"
    assert intel["slower"] is False
    releases = node("view", desk([release(1, "0.9.1", 0.5, 0.5), release(2, "0.9.2", 0.7, 0.6)]))
    first = releases["startup"]["rows"][0]
    assert first["slower"] is True and first["change"] == "+40% vs 0.9.1"  # 0.2 s and 40%
    noise = node("view", desk([release(1, "0.9.1", 0.5, 0.5), release(2, "0.9.2", 0.6, 0.5)]))
    assert noise["startup"]["rows"][0]["slower"] is False  # 0.1 s is within one run's noise
    slow = node("view", desk([release(1, "0.9.1", 3.0, 3.0), release(2, "0.9.2", 3.3, 3.3)]))
    assert slow["startup"]["rows"][0]["slower"] is False  # 0.3 s, but only 10%


@needs_node
def test_the_cpu_and_memory_charts_show_one_backfill_run_and_say_where():
    chart = use_chart(use_point("0.9.1"), use_point("0.9.2"), use_point("main", "abc1234"))
    use = node("view", desk(use_chart=chart))["use"]
    assert use["versions"] == ["0.9.1", "0.9.2", "main"]
    cpu, memory = use["charts"]
    assert (cpu["title"], memory["title"]) == ("CPU to ready by release", "Peak memory by release")
    assert cpu["points"][-1] == {"median": 0.7, "text": "700 ms", "range": "660 ms–770 ms"}
    assert memory["points"][0] == {"median": 58, "text": "58 MB", "range": "57.4 MB–58.9 MB"}
    assert memory["change"] == "0% vs 0.9.2"
    assert use["note"] == (
        "Measured 19 Nov on AMD EPYC 7763; main = abc1234. Each dot is the median of 5 runs; "
        "point at a dot for its lowest and highest run.")
    assert node("view", desk())["use"] is None


@needs_node
def test_a_red_light_that_does_not_block_needs_a_look_and_a_red_works_blocks():
    lights = [dict(light) for light in GREEN_LIGHTS]
    lights[1] = {**lights[1], "state": "red", "why": "The client tests are red."}
    assert node("view", desk(lights=lights))["head"]["state"] == "amber"
    lights = [dict(light) for light in GREEN_LIGHTS]
    lights[0] = {**lights[0], "state": "red", "why": "A required check failed."}
    assert node("view", desk(lights=lights))["head"] == {"state": "red",
                                                         "text": "A check on main failed."}


@needs_node
def test_an_unfinished_gate_or_a_missing_platform_job_is_grey_not_green():
    assert node("view", desk(gate={**GATE, "state": "grey"}))["head"]["state"] == "grey"
    line = night_line(1, "2026-11-16")
    line["jobs"] = [j for j in line["jobs"] if j["name"] != "engines (chrome)"]
    assert node("view", desk([line]))["head"]["state"] == "grey"


@needs_node
def test_text_stays_text_and_links_go_only_to_github_or_a_store():
    hostile = desk(waiting=[{"kind": "<b>x</b>", "title": "[x](https://evil.example)",
                             "url": "javascript:alert(1)", "do": "Do it."}],
                   seen={**SEEN, "pypi": {**SEEN["pypi"], "url": "https://evil.example/p"}},
                   gate={**GATE, "url": "https://evil.example/run"})
    hostile["bench"]["rows"][0]["url"] = "https://evil.example/r"
    view = node("view", hostile)
    assert view["waiting"][0]["kind"] == "<b>x</b>"
    assert view["waiting"][0]["title"] == ["[x](https://evil.example)"]  # text, no link
    assert view["stores"]["tiles"][0]["url"] is None and view["gate"]["url"] is None
    assert view["bench"]["platforms"][0]["run"] is None
    assert all(ALLOWED.match(h) for h in hrefs(view) if h)


@needs_node
def test_a_key_from_the_data_never_reaches_an_objects_own_properties():
    view = node("view", desk(waiting=[{"kind": "constructor", "title": "t"}]))
    assert view["waiting"][0]["kind"] == "constructor"


def test_the_page_puts_no_text_in_as_html_and_reads_only_desk_json_and_kitdens_runs():
    script = PAGE.split('<script type="module" blocking="render">', 1)[1]
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(", script)
    assert "connect-src https://raw.githubusercontent.com https://api.github.com;" in PAGE
    view = VIEW.read_text()
    assert re.findall(r"https://raw\.githubusercontent\.com/[^'`]+", view) == [
        "https://raw.githubusercontent.com/KonstantinStarovoytov/kitden-sdlc/numbers/desk.json",
        "https://raw.githubusercontent.com/${REPO}/",
    ]
    assert re.findall(r"https://api\.github\.com/[^'`]+", view) == ["https://api.github.com/repos/${REPO}"]


def test_the_page_loads_this_view_js_and_says_so_when_it_cannot_start():
    import hashlib

    digest = hashlib.sha256(VIEW.read_bytes()).hexdigest()[:12]
    assert f"from './view.js?v={digest}';" in PAGE, "after a change to view.js, set the new ?v="
    assert "document.documentElement.dataset.started = 'yes';" in PAGE
    assert "The page could not start. Reload it." in PAGE


# --- The release strip: GitHub's answers as they were on 14 and 17 Nov, trimmed ---

FIXTURES = ROOT / "tests/fixtures/desk_release"


def release_of(case: str, now: str | None = None):
    saved = json.loads((FIXTURES / f"{case}.json").read_text())
    when = datetime.fromisoformat(now or saved["now"])
    return node("release", saved["answers"], when)


def marks(strip):
    return [(s["name"], s["state"]) for s in strip["steps"]]


def states(strip):
    """The steps' states, after checking the steps are all there, in order."""
    assert [s["name"] for s in strip["steps"]] == STEPS
    return [s["state"] for s in strip["steps"]]


def note(step):
    return "".join(p if isinstance(p, str) else p["text"] for p in step["note"])


STEPS = ["Pull request", "Checks on main", "Tag", "Build", "PyPI", "GitHub release", "Stores"]
RUN = "https://github.com/KonstantinStarovoytov/kitden/actions/runs/44126374060"


@needs_node
def test_a_job_without_a_machine_says_which_machine_it_waits_for_and_how_long():
    strip = release_of("queued")
    assert strip["version"] == "0.10.0" and strip["url"] == RUN
    assert states(strip) == ["done", "done", "done", "now", "ahead", "ahead", "ahead"]
    assert note(strip["steps"][3]) == "waiting for a macOS machine · 12 min"
    assert [note(s) for s in strip["steps"] if s["state"] != "now"] == [""] * 6


@needs_node
def test_a_rerun_is_read_by_its_newest_attempt_and_a_later_step_can_wait_too():
    # Attempt 2: the Ubuntu build was carried from attempt 1, the macOS build passed, PyPI is
    # done and the GitHub release waits for an Ubuntu machine. A main push after the tag, with
    # the same version, carries no release.
    strip = release_of("running")
    assert states(strip) == ["done", "done", "done", "done", "done", "now", "ahead"]
    assert note(strip["steps"][5]) == "waiting for an Ubuntu machine · 4 min"


@needs_node
def test_a_failed_release_says_why_and_links_to_its_run():
    strip = release_of("failed")
    assert states(strip) == ["done", "done", "done", "failed", "ahead", "ahead", "ahead"]
    build = strip["steps"][3]
    assert note(build) == "the macOS build was cancelled: no machine came in 15 min · Open the run"
    assert build["note"][-1] == {"text": "Open the run", "href": RUN}
    stores = release_of("failed_stores")
    assert stores["version"] == "0.9.2"
    assert marks(stores)[-1] == ("Stores", "failed") and marks(stores)[-2][1] == "done"
    assert note(stores["steps"][-1]).startswith('stores / summary failed at "Write the summary"')


@needs_node
def test_a_release_that_is_out_shows_no_strip():
    assert release_of("released") is None


@needs_node
def test_a_push_to_main_with_a_new_version_shows_the_checks_before_the_tag():
    strip = release_of("main_release")
    assert strip["version"] == "0.10.0"
    assert states(strip) == ["done", "now", "ahead", "ahead", "ahead", "ahead", "ahead"]
    assert note(strip["steps"][1]) == "running on macOS · 6 min"


@needs_node
def test_without_an_answer_there_is_no_strip_and_odd_data_stays_text():
    assert "error" in node("release", {}, NOW)
    saved = json.loads((FIXTURES / "failed.json").read_text())
    answers = saved["answers"]
    runs = answers[next(u for u in answers if u.endswith("per_page=30"))]["workflow_runs"]
    tag = next(r for r in runs if r["head_branch"] == "v0.10.0")
    tag.update(html_url="https://evil.example/run", head_branch="v0.10.0<b>")
    strip = node("release", answers, datetime.fromisoformat(saved["now"]))
    assert strip["url"] is None and strip["version"] == "0.10.0<b>"
    assert all(ALLOWED.match(h) for h in hrefs(strip) if h)


PR = "https://github.com/KonstantinStarovoytov/kitden/pull/136"
AHEAD = ["ahead"] * 6


@needs_node
def test_an_open_release_pull_request_shows_its_checks_then_waits_for_the_merge():
    strip = release_of("pr_checks")
    assert strip["version"] == "0.10.1" and strip["url"] == PR
    assert states(strip) == ["now", *AHEAD]
    assert note(strip["steps"][0]) == "checks running · 4 min"
    ready = release_of("pr_ready")["steps"][0]
    assert ready["state"] == "now"
    assert note(ready) == "waiting for your merge · Open the pull request"
    assert ready["note"][-1] == {"text": "Open the pull request", "href": PR}
    draft = release_of("pr_draft")["steps"][0]
    assert note(draft) == "a draft: finish what its body lists · Open the pull request"


@needs_node
def test_a_release_pull_request_whose_checks_failed_says_so_and_a_closed_one_shows_nothing():
    failed = release_of("pr_failed")["steps"][0]
    assert failed["state"] == "failed" and note(failed) == "a check failed · Open the run"
    assert failed["note"][-1]["href"].startswith(
        "https://github.com/KonstantinStarovoytov/kitden/actions/runs/44186760536")
    assert release_of("pr_closed") is None


@needs_node
def test_only_a_strip_where_something_runs_asks_github_every_minute():
    # Checks, a build or a job waiting for a machine change by the minute; a failed release,
    # a draft or a pull request waiting for the merge waits for a person: the page asks every
    # five minutes then, and with no strip at all.
    running = ["queued", "running", "main_release", "pr_checks"]
    waiting = ["failed", "failed_stores", "pr_ready", "pr_draft", "pr_failed"]
    assert [release_of(c)["live"] for c in running] == [True] * len(running)
    assert [release_of(c)["live"] for c in waiting] == [False] * len(waiting)


# --- What failed, and the test cases of each tab: desk_tests.py's two keys, read on 2 Dec ---

OTHER = "tests/browser/test_groups.py::test_a_group_header_opens_and_closes"
OTHER_CASE = {"tab": "Context", "feature": "Groups",
              "title": "A group header opens and closes its group",
              "why": "A person could not fold a group.",
              "steps": [["Open **Context**", "The `group` folds"], ["Press Enter", "It opens"],
                        ["Press Enter again", "It closes"]]}
UNIT_X = "tests/unit/test_x.py::test_a_scan_reads_every_client"
STORES = "Kitden 0.9.2 is the newest release, and every store has it."
MANY = [f"tests/browser/test_many.py::test_{n:02}" for n in range(50)]


def night(history, index=INDEX):
    """A desk whose bench has the rows, the failed tests and the cases of `history`."""
    found = desk_tests.tests(history, index, DEC_2)
    return desk(history, now=DEC_2, tests=found,
                cases=desk_tests.cases(index, found, REPO, SHA))


def seen(d):
    return node("view", d, DEC_2)


def bug_and_flake():
    """CHROME fails in all three browsers last night; OTHER failed in Chrome on 29 Nov and
    1 Dec, not on 30 Nov."""
    return [nightly_line(1, "2026-11-29", {"engines (chrome)": known(OTHER)}),
            nightly_line(2, "2026-11-30"),
            nightly_line(3, "2026-12-01", {"engines (chrome)": known(CHROME, OTHER),
                                         **dict.fromkeys(PAGE_LEGS[1:], known(CHROME))})]


def entry_of(history, index=INDEX):
    return seen(night(history, index))["failed"]["entries"][0]


@needs_node
def test_a_bug_in_the_page_and_one_that_comes_and_goes_are_said_under_the_headline():
    view = seen(night(bug_and_flake(), {"tabs": INDEX["tabs"],
                                        "cases": {CHROME: CASE, OTHER: OTHER_CASE}}))
    assert view["head"] == {"state": "red", "text": "2 test cases failed last night."}
    assert view["says"] == f"One is a bug in the page. One comes and goes. {STORES}"


@needs_node
def test_a_bug_in_the_page_is_bad_and_fails_in_every_browser():
    bug = entry_of(bug_and_flake())
    assert (bug["tone"], bug["label"], bug["note"]) == ("bad", "A bug in the page",
                                                        "Fails in every browser")
    assert (bug["where"], bug["title"]) == ("Overview", "One window says one sentence")
    assert bug["why"] == ["A person would read two answers."]
    assert [(leg["label"], leg["state"]) for leg in bug["legs"]] == [
        ("Chrome", "red"), ("Firefox", "red"), ("WebKit", "red")]
    assert bug["legs"][0]["url"] == JOB_URL.format(3, 10)
    assert bug["nights"] is None
    assert bug["steps"] == [{"step": ["Open Kitden"], "expect": ["The line shows"], "here": ""}]
    assert bug["show"] == "Show the 1 step"


@needs_node
def test_a_test_that_comes_and_goes_is_warn_with_its_own_nights():
    index = {"tabs": INDEX["tabs"], "cases": {CHROME: CASE, OTHER: OTHER_CASE}}
    flake = seen(night(bug_and_flake(), index))["failed"]["entries"][1]
    assert (flake["tone"], flake["label"]) == ("warn", "Comes and goes")
    assert flake["note"] == "Only Chrome, 2 of the last 3 nights"
    assert (flake["where"], flake["title"]) == ("Context", OTHER_CASE["title"])
    assert len(flake["nights"]) == desk_bench.NIGHTS
    assert [n["state"] for n in flake["nights"]][-3:] == ["red", "green", "red"]
    assert flake["show"] == "Show the 3 steps"
    assert flake["steps"][0] == {"step": ["Open ", {"b": "Context"}],
                                 "expect": ["The ", {"code": "group"}, " folds"], "here": ""}


@needs_node
def test_a_test_red_in_some_legs_is_plain_and_names_them():
    def some(*red):
        return entry_of([nightly_line(7, "2026-12-01", dict.fromkeys(red, known(CHROME)))])
    webkit = some("engines (webkit)")
    assert (webkit["tone"], webkit["label"], webkit["note"]) == ("plain", "Only WebKit", "")
    assert some("engines (chrome)", "engines (webkit)")["label"] == "Only Chrome and WebKit"
    systems = [f"systems ({runner}, 3.14)"
               for runner in ("macos-latest", "ubuntu-latest", "ubuntu-24.04-arm")]
    unit = entry_of([nightly_line(7, "2026-12-01", dict.fromkeys(systems, known(UNIT_X)))])
    assert unit["label"] == "On 3 of 8 systems"


@needs_node
def test_a_unit_test_red_on_every_system_fails_everywhere():
    systems = [job["name"] for job in night_line(7, "2026-12-01")["jobs"]
               if job["name"].startswith("systems")]
    view = seen(night([nightly_line(7, "2026-12-01", dict.fromkeys(systems, known(UNIT_X)))]))
    unit = view["failed"]["entries"][0]
    assert (unit["tone"], unit["label"], unit["note"]) == ("bad", "Fails everywhere",
                                                           "Fails on every system")
    assert view["says"] == f"One fails everywhere. {STORES}"
    assert view["head"]["text"] == "1 test failed last night."


@needs_node
def test_a_unit_test_with_no_case_shows_its_file_and_its_name_in_words():
    mac = "systems (macos-latest, 3.13)"
    unit = entry_of([nightly_line(7, "2026-12-01", {mac: known(UNIT_X)})])
    assert unit["where"] == "tests/unit/test_x.py"
    assert unit["title"] == "A scan reads every client"
    assert (unit["why"], unit["steps"], unit["show"]) == ([], [], "")


@needs_node
def test_red_since_is_added_to_the_note():
    from tests.test_desk_tests import chrome_nights

    steady = seen(night(chrome_nights(*"grrr")))
    assert steady["failed"]["entries"][0]["note"] == "red since 29 Nov"
    assert steady["head"]["text"] == "1 test case failed last night."
    assert steady["says"] == f"One fails only in Chrome. {STORES}"
    flake = entry_of(chrome_nights(*"rgrr"))
    assert flake["note"] == "Only Chrome, 3 of the last 4 nights · red since 30 Nov"


@needs_node
def test_a_step_that_failed_says_so_and_whether_the_tests_ran_there():
    view = seen(night([DEC_1]))
    step = next(e for e in view["failed"]["entries"] if e["label"] == "Step failed")
    assert (step["tone"], step["where"], step["title"]) == ("plain", "", "Firefox")
    assert step["why"] == ['"Install Firefox" failed. The tests did not run there.']
    assert step["legs"] == [{"label": "Firefox", "state": "red", "url": JOB_URL.format(7, 11)}]
    ran = night([nightly_line(7, "2026-12-01",
                            steps={"systems (macos-latest, 3.13)": "Run node --test tests/js"})])
    assert seen(ran)["failed"]["entries"][0]["why"] == ['"Run node --test tests/js" failed.']
    ran["bench"]["tests"]["steps"][0]["ran"] = None
    assert seen(ran)["failed"]["entries"][0]["why"] == ['"Run node --test tests/js" failed.']


def unread_night():
    """1 Dec with a leg not read: Chrome failed three tests, Firefox did not install and the
    log of WebKit was not read."""
    return nightly_line(7, "2026-12-01", {"engines (chrome)": known(CHROME, *WEBKIT),
                                          "engines (webkit)": UNREAD,
                                          "engines (firefox)": {"state": "not-run", "failed": []}},
                        steps={"engines (firefox)": "Install Firefox"})


@needs_node
def test_a_job_whose_tests_were_not_read_is_a_grey_entry_with_a_link_to_the_job():
    view = seen(night([unread_night()]))
    unread = view["failed"]["entries"][-1]
    assert (unread["tone"], unread["label"]) == ("grey", "")
    assert unread["title"] == "Could not read which tests failed in WebKit."
    assert unread["legs"] == [{"label": "WebKit", "state": "grey", "url": JOB_URL.format(7, 12)}]
    assert view["failed"]["run"] == "https://github.com/KonstantinStarovoytov/kitden/actions/runs/7"
    assert view["failed"]["more"] == ""
    assert view["head"]["text"] == "At least 3 tests failed last night."  # WebKit not read
    assert view["says"] == f"3 fail in some places. {STORES}"  # WebKit and Firefox not read


@needs_node
def test_nothing_failed_shows_no_what_failed():
    view = seen(night([nightly_line(7, "2026-12-01")]))
    assert view["failed"] is None and view["says"] == STORES
    assert node("view", desk())["failed"] is None  # a desk.json from before: no tests at all


@needs_node
def test_each_tab_has_its_dots_red_first_and_its_count():
    # No failed keys are given to `cases`, so its dots have no "r" for the failed one: they do
    # not agree with `failed`, and the dots are drawn as before.
    cases = seen(night([DEC_1]))["cases"]
    assert cases["read"] is True
    assert cases["url"] == f"https://github.com/{REPO}/blob/{SHA}/docs/test-cases.md"
    assert cases["totals"] == {"tested": 86, "none": 6, "failed": 1}
    overview, context = cases["tabs"]
    assert overview["dots"] == ["red"] + ["green"] * 9 + ["none"] * 4
    assert (overview["name"], overview["count"]) == ("Overview", "10 of 14")
    assert overview["says"] == "10 of 14 cases have a test, 1 failed last night"
    assert context["says"] == "76 of 78 cases have a test"


@needs_node
def test_cases_not_read_give_no_tabs_and_failed_tests_still_show_by_name():
    view = seen(night([DEC_1], index=None))
    assert view["cases"] == {"read": False, "url": None, "sha": None, "totals": None, "tabs": []}
    assert view["failed"]["entries"][0]["where"] == "tests/browser/test_codex_top_limit.py"
    assert node("view", desk())["cases"]["read"] is False  # a desk.json from before


@needs_node
def test_marks_make_bold_and_code_and_leave_every_other_mark_as_typed():
    assert node("marks", "Click **Apply** in `tray`") == [
        "Click ", {"b": "Apply"}, " in ", {"code": "tray"}]
    for typed in ("[x](javascript:alert(1))", "<img src=x onerror=alert(1)>", "a * b",
                  "an **open bold", "an `open tick", "****"):
        assert node("marks", typed) == [typed]


@needs_node
def test_a_case_text_stays_text_and_no_link_is_made_from_it():
    case = {**CASE, "title": "<img src=x onerror=alert(1)>",
            "steps": [["[x](javascript:alert(1))", "<b>ok</b>"]]}
    view = seen(night([DEC_1], {"tabs": INDEX["tabs"], "cases": {CHROME: case}}))
    entry = view["failed"]["entries"][0]
    assert entry["title"] == "<img src=x onerror=alert(1)>"
    assert entry["steps"] == [{"step": ["[x](javascript:alert(1))"], "expect": ["<b>ok</b>"],
                              "here": ""}]
    assert all(ALLOWED.match(h) for h in hrefs(view) if h)


@needs_node
def test_a_job_address_off_github_gives_no_link():
    d = night([unread_night()])
    found = d["bench"]["tests"]
    found["run"] = "https://evil.example/run"
    found["failed"][0]["legs"][0]["url"] = "javascript:alert(1)"
    found["steps"][0]["url"] = "https://evil.example/job"
    found["unread"][0]["url"] = "https://github.com.evil.example/x"
    d["bench"]["cases"]["url"] = "https://evil.example/doc"
    view = seen(d)
    entries = view["failed"]["entries"]
    assert view["failed"]["run"] is None and entries[0]["legs"][0]["url"] is None
    assert [e["legs"][0]["url"] for e in entries[-2:]] == [None, None]
    assert view["cases"]["url"] is None
    assert all(ALLOWED.match(h) for h in hrefs(view) if h)


@needs_node
def test_the_headline_counts_every_failed_test_not_only_the_ten_shown():
    lines = [nightly_line(7, "2026-12-01", dict.fromkeys(PAGE_LEGS, known(*MANY)))]
    view = seen(night(lines, {"tabs": INDEX["tabs"], "cases": dict.fromkeys(MANY, CASE)}))
    assert len(view["failed"]["entries"]) == 10 and view["failed"]["more"] == "and 40 more"
    assert view["head"]["text"] == "50 test cases failed last night."
    assert seen(night(lines))["head"]["text"] == "50 tests failed last night."  # no case


def counted(count, more=0):
    d = night([nightly_line(7, "2026-12-01", {"engines (chrome)": known(CHROME)})])
    d["bench"]["tests"] = {**d["bench"]["tests"], "count": count, "more": more}
    view = seen(d)
    return view["head"]["text"], view["failed"]["more"]


@needs_node
def test_the_headline_says_at_least_when_a_leg_was_not_read_or_its_list_was_cut():
    z = "tests/browser/test_a.py::test_z"
    many = [f"tests/browser/test_many.py::test_{n:03}" for n in range(desk_tests.MAX_TESTS)]
    view = seen(night([nightly_line(7, "2026-12-01", {
        "engines (chrome)": known(z),
        "engines (webkit)": {"state": "known", "failed": many, "cut": True}})]))
    assert view["head"]["text"] == "At least 51 tests failed last night."
    assert view["failed"]["more"] == "and at least 41 more"
    assert counted({"tests": 1, "cases": 0, "least": True}) == (
        "At least 1 test failed last night.", "")
    assert counted({"tests": 2, "cases": 2, "least": True}, 1) == (
        "At least 2 test cases failed last night.", "and at least 1 more")
    assert counted({"tests": 1, "cases": 1, "least": True})[0] == (
        "At least 1 test case failed last night.")
    assert counted({"tests": 2, "cases": 2, "least": False}, 1) == (
        "2 test cases failed last night.", "and 1 more")
    # A desk.json written before `least` was kept says the count as it is.
    assert counted({"tests": 3, "cases": 0})[0] == "3 tests failed last night."


@needs_node
def test_with_tests_left_out_the_line_under_the_headline_counts_no_labels():
    view = seen(night([nightly_line(7, "2026-12-01", dict.fromkeys(PAGE_LEGS, known(*MANY)))]))
    assert view["says"] == STORES


def _broken_tests():
    good = desk_tests.tests([DEC_1], INDEX, DEC_2)
    first, step = good["failed"][0], good["steps"][0]
    return [
        [], "failed", {**good, "failed": {}}, {**good, "failed": [None]},
        {**good, "steps": [*good["steps"], None]},
        {key: value for key, value in good.items() if key != "count"},
        {**good, "count": {"tests": "3", "cases": 1}}, {**good, "more": None},
        {**good, "count": {**good["count"], "least": "yes"}},
        {**good, "failed": [{**first, "legs": [{**first["legs"][0], "label": 7}]}]},
        {**good, "failed": [{**first, "case": {**first["case"], "title": 5}}]},
        {**good, "failed": [{**first, "case": {**first["case"], "steps": [["one"]]}}]},
        {**good, "failed": [{**first, "label": "constructor"}]},
        {**good, "failed": [{**first, "nights": None}]},
        {**good, "steps": [{**step, "ran": "yes"}]},
        {**good, "unread": [{"leg": ["Chrome"], "url": None}]},
        {**good, "failed": [{**first, "since": ""}]},
        {**good, "failed": [{**first, "since": "garbage"}]},
        {**good, "failed": [{**first, "since": "2026-13-01"}]},
        {**good, "failed": [{**first, "legs": []}]},
        {**good, "failed": [{**first, "legs": [{**leg, "state": "grey"}
                                               for leg in first["legs"]]}]},
        {**good, "failed": [{**first, "red_nights": 20}]},
    ]


@needs_node
@pytest.mark.parametrize("odd", _broken_tests())
def test_failed_tests_of_another_shape_show_no_panel_and_change_nothing_else(odd):
    d = night([DEC_1])
    plain = seen({**d, "bench": {**d["bench"], "tests": None}})
    view = seen({**d, "bench": {**d["bench"], "tests": odd}})
    assert view["failed"] is None
    assert view == plain


def _broken_cases():
    good = desk_tests.cases(INDEX, None, REPO, SHA)
    tab = good["tabs"][0]
    return [
        [], {"read": True}, {**good, "read": "yes"}, {**good, "tabs": {}},
        {**good, "tabs": [None]}, {**good, "url": 5},
        {**good, "tabs": [{**tab, "tested": "10"}]}, {**good, "tabs": [{**tab, "none": -1}]},
        {**good, "tabs": [{**tab, "failed": 11}]}, {**good, "tabs": [{**tab, "tested": 10**9}]},
        {**good, "tabs": [{**tab, "name": 5}]},
    ]


@needs_node
@pytest.mark.parametrize("odd", _broken_cases())
def test_cases_of_another_shape_are_not_read_and_change_nothing_else(odd):
    d = night([DEC_1])
    good = seen(d)
    view = seen({**d, "bench": {**d["bench"], "cases": odd}})
    assert view["cases"] == {"read": False, "url": None, "sha": None, "totals": None, "tabs": []}
    assert {k: v for k, v in view.items() if k != "cases"} == {
        k: v for k, v in good.items() if k != "cases"}


# --- Each dot's case: desk.json's dots joined with cases.json, from the fixture's document ---

BOOK = desk_tests.book(FIXTURE_INDEX, REPO, SHA)
FIRST_TITLE = "After Apply the skill list card says the new limit and leaves Needs attention"
LAST_LINE = "**Your setup** map: pointing at a card shows it there"


def fixture_night():
    """A desk of the fixture's document where Overview's third case failed last night."""
    found = desk_tests.tests([NIGHT], FIXTURE_INDEX, DEC_2)
    failed = desk_tests.failed_cases([NIGHT], FIXTURE_INDEX, DEC_2)
    return desk([NIGHT], now=DEC_2, tests=found,
                cases=desk_tests.cases(FIXTURE_INDEX, found, REPO, SHA, failed))


def case_book(d=None, file=BOOK):
    return node("caseBook", d or fixture_night(), DEC_2, file)


def changed(**tab):
    """The book with its first tab changed."""
    return {**BOOK, "tabs": [{**BOOK["tabs"][0], **tab}, *BOOK["tabs"][1:]]}


def changed_case(**case):
    """The book with Overview's first case changed."""
    first = BOOK["tabs"][0]["cases"]
    return changed(cases=[{**first[0], **case}, *first[1:]])


@needs_node
def test_the_dots_are_in_the_documents_order_with_the_failed_case_red_in_its_place():
    cases = seen(fixture_night())["cases"]
    assert cases["sha"] == SHA
    overview = cases["tabs"][0]
    assert overview["dots"] == ["green", "green", "red", *["green"] * 7, *["none"] * 4]
    assert overview["url"] == f"https://github.com/{REPO}/blob/{SHA}/docs/test-cases.md#overview"
    assert overview["says"] == "10 of 14 cases have a test, 1 failed last night"


def _odd_dots():
    good = fixture_night()["bench"]["cases"]
    tabs = good["tabs"]
    first = tabs[0]
    return [
        {**good, "tabs": [{k: v for k, v in tab.items() if k != "dots"} for tab in tabs]},
        {**good, "tabs": [{**first, "dots": first["dots"][:-1]}, *tabs[1:]]},
        {**good, "tabs": [{**first, "dots": "ggxggggggg"}, *tabs[1:]]},
        {**good, "tabs": [{**first, "dots": "ggrrgggggg"}, *tabs[1:]]},
        {**good, "tabs": [{**first, "dots": None}, *tabs[1:]]},
        {**good, "tabs": [first, {**tabs[1], "dots": "g" * 4}, *tabs[2:]]},
    ]


@needs_node
@pytest.mark.parametrize("odd", _odd_dots())
def test_dots_of_another_shape_are_drawn_red_first_and_open_no_case(odd):
    d = fixture_night()
    d["bench"]["cases"] = odd
    cases = seen(d)["cases"]
    assert cases["read"] is True and cases["sha"] is None
    assert cases["tabs"][0]["dots"] == ["red", *["green"] * 9, *["none"] * 4]
    assert case_book(d) is None


@needs_node
def test_each_dot_opens_its_case_in_the_dots_order():
    book = case_book()
    assert [len(tab) for tab in book] == [14, 5, 1]
    first, third, last = book[0][0], book[0][2], book[0][-1]
    assert (third["state"], third["label"]) == ("red", "Failed last night")
    assert third["where"] == "Overview · Cards, worst first" and third["place"] == "3 of 14"
    assert first["state"] == "green" and first["label"] == "Has a test"
    assert first["test"] == {
        "name": "test_context_numbers.py",
        "url": f"https://github.com/{REPO}/blob/{SHA}/tests/browser/test_context_numbers.py"}
    assert first["title"] == [FIRST_TITLE] and first["name"] == FIRST_TITLE
    assert first["says"] == f"{FIRST_TITLE}, Has a test"
    assert first["why"] == ["A fixed limit would still be shown as a problem to a person."]
    assert first["steps"][:2] == [
        {"step": ['Open Kitden; on the "Skill list in Claude Code" card click ',
                  {"b": "Set to 1.1%"}, "."], "expect": ["—"], "here": ""},
        {"step": ["Click ", {"b": "Apply"}, "."], "expect": [{"b": "Undo"}, " shows"], "here": ""}]
    assert (last["state"], last["label"], last["where"]) == ("none", "No test yet", "Overview")
    assert last["title"] == [{"b": "Your setup"}, " map: pointing at a card shows it there"]
    assert last["name"] == "Your setup map: pointing at a card shows it there"
    assert last["says"] == "Your setup map: pointing at a card shows it there, No test yet"
    assert last["place"] == "14 of 14"
    assert last["why"] == [] and last["steps"] == [] and last["test"] is None
    assert book[2][0]["place"] == "1 of 1"


def _odd_books():
    overview = BOOK["tabs"][0]
    return [
        None, "cases", 5, [], [BOOK], {}, {**BOOK, "sha": None}, {**BOOK, "sha": "c" * 40},
        {"sha": None, "tabs": []}, {**BOOK, "tabs": None}, {**BOOK, "tabs": [None]},
        {**BOOK, "tabs": BOOK["tabs"][:-1]}, {**BOOK, "tabs": [*BOOK["tabs"], overview]},
        changed(name="Overview tab"), changed(name=5), changed(cases=overview["cases"][1:]),
        changed(none=overview["none"][1:]), changed(none=[*overview["none"][:-1], 5]),
        changed(cases=None), changed(none="x"), changed(cases=[None, *overview["cases"][1:]]),
        changed_case(title=5), changed_case(why=None), changed_case(feature=["x"]),
        changed_case(test=None), changed_case(url=5), changed_case(steps=[["one"]]),
        changed_case(steps=[["one", 2]]), changed_case(steps="x"),
    ]


@needs_node
@pytest.mark.parametrize("odd", _odd_books())
def test_a_cases_file_that_does_not_fit_the_dots_opens_no_case(odd):
    assert case_book(file=odd) is None


@needs_node
def test_a_desk_json_from_before_the_dots_opens_no_case():
    assert node("caseBook", desk(), NOW, BOOK) is None
    d = fixture_night()
    d["bench"]["cases"] = {k: v for k, v in d["bench"]["cases"].items() if k != "sha"}
    assert case_book(d) is None


@needs_node
def test_a_case_from_the_file_stays_text_and_links_only_to_github():
    hostile = "<img src=x onerror=alert(1)>"
    book = case_book(file=changed_case(title=hostile, url="https://evil.example/x.py"))
    first = case_book()[0][0]
    assert book[0][0]["title"] == [hostile] and book[0][0]["name"] == hostile
    assert book[0][0]["test"] == {"name": "test_context_numbers.py", "url": None}
    assert {k: v for k, v in book[0][0].items() if k not in ("title", "name", "says", "test")} == {
        k: v for k, v in first.items() if k not in ("title", "name", "says", "test")}
    assert book[0][1:] == case_book()[0][1:]
    assert all(ALLOWED.match(h) for h in hrefs(book) if h)
    assert all(ALLOWED.match(h) for h in hrefs(case_book()) if h)


UNREAD = {"state": "unknown", "failed": []}


@needs_node
def test_a_test_red_where_other_legs_were_not_read_says_in_not_only():
    grey = {"engines (firefox)": UNREAD}
    view = seen(night([nightly_line(7, "2026-12-01", {"engines (chrome)": known(CHROME), **grey})]))
    entry = view["failed"]["entries"][0]
    assert (entry["label"], entry["note"]) == ("In Chrome", "")
    assert view["says"] == f"One fails in Chrome. {STORES}"
    read = seen(night([nightly_line(7, "2026-12-01", {"engines (chrome)": known(CHROME)})]))
    assert read["failed"]["entries"][0]["label"] == "Only Chrome"
    assert read["says"] == f"One fails only in Chrome. {STORES}"


@needs_node
def test_a_bug_in_the_page_with_legs_not_read_fails_in_every_browser_that_was_read():
    two = {"engines (chrome)": known(CHROME), "engines (firefox)": known(CHROME),
           "engines (webkit)": UNREAD}
    bug = entry_of([nightly_line(7, "2026-12-01", two)])
    assert bug["label"] == "A bug in the page"
    assert bug["note"] == "Fails in every browser that was read"
    every = entry_of([nightly_line(7, "2026-12-01", dict.fromkeys(PAGE_LEGS, known(CHROME)))])
    assert every["note"] == "Fails in every browser"


@needs_node
def test_a_test_that_comes_and_goes_with_a_leg_not_read_says_in():
    webkit = "engines (webkit)"
    flake = entry_of([nightly_line(1, "2026-11-29", {webkit: known(CHROME)}),
                      nightly_line(2, "2026-11-30"),
                      nightly_line(3, "2026-12-01", {webkit: known(CHROME),
                                                     "engines (chrome)": UNREAD})])
    assert flake["label"] == "Comes and goes"
    assert flake["note"].startswith("In WebKit, ")
    assert flake["note"] == "In WebKit, 2 of the last 3 nights"


# --- Entries written by hand: the words for each mix of red and grey legs ---

PAGE_NAMES = ["Chrome", "Firefox", "WebKit"]


def hand_entry(label, states, kind="page", test="tests/x.py::test_x"):
    """A failed test's entry as desk_tests.py writes it; "r", "g" and "-" are red, green, grey."""
    names = PAGE_NAMES if kind == "page" else [f"System {n}" for n in range(len(states))]
    word = {"r": "red", "g": "green", "-": "grey"}
    nights = [{"night": "2026-11-29", "state": "red"}, {"night": "2026-11-30", "state": "green"},
              {"night": "2026-12-01", "state": "red"}]
    return {"test": test, "kind": kind, "case": None, "label": label,
            "legs": [{"label": name, "state": word[state], "url": None}
                     for name, state in zip(names, states, strict=True)],
            "nights": nights, "red_nights": 2, "since": None}


def by_hand(*entries):
    d = night([nightly_line(7, "2026-12-01", {"engines (chrome)": known(CHROME)})])
    d["bench"]["tests"] = {**d["bench"]["tests"], "failed": list(entries), "steps": [],
                           "unread": [], "more": 0}
    return seen(d)


def said(*entries):
    return by_hand(*entries)["says"].removesuffix(f" {STORES}")


@needs_node
def test_two_of_each_label_are_counted_in_one_sentence_each():
    bug, unit = hand_entry("everywhere", "rrr"), hand_entry("everywhere", "rrrrrrrr", "unit")
    flake = hand_entry("comes-and-goes", "rg-")
    assert said(bug, bug, unit, unit, flake, flake) == (
        "2 are bugs in the page. 2 fail everywhere. 2 come and go.")


@needs_node
def test_a_unit_test_red_on_every_system_that_was_read_says_so():
    unit = hand_entry("everywhere", "rr------", "unit")
    view = by_hand(unit)
    entry = view["failed"]["entries"][0]
    assert (entry["tone"], entry["label"]) == ("bad", "On 2 of 8 systems")
    assert entry["note"] == "Fails on every system that was read"
    assert said(unit) == "One fails on every system that was read."
    assert said(unit, unit) == "2 fail on every system that was read."
    everywhere = hand_entry("everywhere", "rrrrrrrr", "unit")
    assert said(unit, everywhere) == (
        "One fails everywhere. One fails on every system that was read.")


@needs_node
def test_a_bug_in_the_page_with_a_leg_not_read_is_still_a_bug_in_the_page():
    bug = hand_entry("everywhere", "rr-")
    entry = by_hand(bug)["failed"]["entries"][0]
    assert entry["label"] == "A bug in the page"
    assert said(bug) == "One is a bug in the page."


@needs_node
def test_some_places_say_only_when_every_leg_was_read():
    read, grey = hand_entry("some", "rrg"), hand_entry("some", "rr-")
    assert said(read) == "One fails only in some places."
    assert said(grey) == "One fails in some places."
    assert said(read, read, read) == "3 fail only in some places."
    assert said(read, grey, read) == "3 fail in some places."


@needs_node
def test_two_red_browsers_with_one_not_read_say_in():
    entry = by_hand(hand_entry("some", "-rr"))["failed"]["entries"][0]
    assert entry["label"] == "In Firefox and WebKit"


@needs_node
def test_a_step_with_no_name_says_no_failed_step_is_named():
    d = night([DEC_1])
    d["bench"]["tests"]["steps"][0]["step"] = None
    step = next(e for e in seen(d)["failed"]["entries"] if e["label"] == "Step failed")
    assert step["why"] == ["No failed step is named. The tests did not run there."]
    d["bench"]["tests"]["steps"][0]["ran"] = True
    step = next(e for e in seen(d)["failed"]["entries"] if e["label"] == "Step failed")
    assert step["why"] == ["No failed step is named."]


# --- Where a failed test stopped: the step of its case, or the line of its file ---

THREE_STEPS = {**CASE, "steps": [["Open Kitden", "The line shows"],
                                 ["Click **Apply**", "**Undo** shows"],
                                 ["Open Details", 'Details say "2 skills"']]}


def stopped_at(places, index=None):
    """Last night's entry for CHROME, failed in every leg; `places` maps a leg's job to where
    the test stopped in it ({"line", "expect"}), and a leg not in it says nothing."""
    red = {name: {**known(CHROME), **({"at": {CHROME: places[name]}} if name in places
                                        else {})} for name in PAGE_LEGS}
    index = index or {"tabs": INDEX["tabs"], "cases": {CHROME: THREE_STEPS}}
    return entry_of([nightly_line(3, "2026-12-01", red)], index)


@needs_node
def test_the_step_every_browser_failed_at_is_said_marked_and_open():
    place = {"line": 99, "expect": "2 skills"}
    entry = stopped_at(dict.fromkeys(PAGE_LEGS, place))
    assert entry["stopped"] == "Failed at step 3 of 3."
    assert [s["here"] for s in entry["steps"]] == ["", "", "Failed here"]
    assert entry["open"] is True


@needs_node
def test_browsers_that_failed_at_other_places_are_each_named():
    entry = stopped_at({"engines (chrome)": {"line": 99, "expect": "2 skills"},
                        "engines (webkit)": {"line": 40, "expect": "Undo shows"},
                        "engines (firefox)": {"line": 12, "expect": None}})
    # In the legs' order: a place is said where its first browser is.
    assert entry["stopped"] == ("Failed at step 3 of 3 in Chrome, at line 12 of "
                                "test_codex_top_limit.py in Firefox, at step 2 of 3 in WebKit.")
    assert [s["here"] for s in entry["steps"]] == [
        "", "Failed here in WebKit", "Failed here in Chrome"]


@needs_node
def test_with_no_step_found_the_line_is_said_and_the_steps_stay_closed():
    entry = stopped_at(dict.fromkeys(PAGE_LEGS, {"line": 1234, "expect": "nothing like it"}))
    assert entry["stopped"] == "Failed at line 1,234 of test_codex_top_limit.py."
    assert all(s["here"] == "" for s in entry["steps"]) and entry["open"] is False


@needs_node
def test_a_night_read_before_the_places_were_kept_says_nothing_of_them():
    entry = stopped_at({})
    assert (entry["stopped"], entry["open"]) == ("", False)
    assert all(s["here"] == "" for s in entry["steps"])


@needs_node
def test_a_place_of_another_shape_in_desk_json_hides_what_failed():
    d = night([nightly_line(3, "2026-12-01", {"engines (chrome)": known(CHROME)})])
    for bad in (0, -1, 1.5, "3"):
        broken = json.loads(json.dumps(d))
        broken["bench"]["tests"]["failed"][0]["legs"][0]["step"] = bad
        assert seen(broken)["failed"] is None, bad


def test_the_page_draws_the_place_as_text():
    panel = PAGE.split("function failedPanel(f) {", 1)[1].split("\n}\n", 1)[0]
    assert "make('p', { class: 'stopped' }, e.stopped)" in panel
    steps = PAGE.split("function stepsTable(steps) {", 1)[1].split("\n}\n", 1)[0]
    assert "make('span', { class: 'here-tag' }, s.here)" in steps
