import copy
import json
from datetime import date
from pathlib import Path

import pytest

from tests.fakes import KEY_TAIL
from watch_route import (
    SHOWN_WEEKS,
    TEXT_MAX,
    TITLE_MAX,
    TRIES_MAX,
    WORD_HITS_MAX,
    BadFindings,
    check,
    client_name,
    labels,
    remembered,
    route,
    week_of,
    word_hits,
)

URL = "https://example.com/changelog"
PID = "claude-code-changelog#2.1.320"
JUDGED = [PID]
LIST = (
    "## Claude Code\n\n| What | Kind | Files | Seen in | Systems | Source |\n"
    "|---|---|---|---|---|---|\n"
    "| the `skillOverrides` key | setting | `src/kitden/skills.py` | 2.1 | all | https://x |\n"
)


def piece(pid=PID, client="claude-code", text="nothing", url=URL):
    source, key = pid.split("#")
    return {"id": pid, "client": client, "kind": "release", "version": key, "url": url,
            "text": text, "source": source, "key": key, "hash": "h-" + key}


def make_inp(pieces=None):
    return {"pieces": pieces or [piece()], "list": LIST,
            "files": {"src/kitden/skills.py": {"text": "x", "same_in_release": True}},
            "release": "v1", "known_titles": [], "state": {}}


INP = make_inp()


def finding(**kw):
    effect = kw.get("effect", "outdated")
    base = {"piece": PID, "client": "claude-code", "title": "t", "changed": "c",
            "version": "2.1.320", "url": URL, "row": "the `skillOverrides` key",
            "files": ["src/kitden/skills.py"], "effect": "outdated",
            "severity": "minor" if effect in ("outdated", "unknown") else "major", "sure": True,
            "user_gets": "u", "systems": "not checked", "why": "w",
            "fix": "f"}
    return {**base, **kw}


def base_state(**kw):
    return {"sources": {"claude-code-changelog": {}}, "fails": {}, "kept": [],
            "urgent": {"week": "", "count": 0}, "summary_week": "2026-W46", **kw}


def with_text(text):
    return {"judged": JUDGED, "findings": [finding(why=text)], "failed": []}


def ok(**kw):
    return {"judged": JUDGED, "findings": [finding(**kw)], "failed": []}


def inp_piece_text(text, client="claude-code"):
    return make_inp([piece(text=text, client=client)])


def judged_ids(n):
    return [f"claude-code-changelog#v{i}" for i in range(n)]


def inp_pieces_with_word(n):
    return make_inp([piece(pid, text="skillOverrides") for pid in judged_ids(n)])


# check

def test_fixture_is_accepted_and_matches_schema():
    data = json.loads(Path("tests/fixtures/watch_findings_ok.json").read_text())
    inp = make_inp([piece(url=URL)])
    assert check(data, inp) == data["findings"]
    try:
        import jsonschema
    except ImportError:
        return
    jsonschema.validate(data, json.loads(Path("schemas/watch-findings.schema.json").read_text()))


@pytest.mark.parametrize("bad", [
    {"judged": JUDGED, "failed": []},
    {"judged": JUDGED, "findings": []},
    {"judged": JUDGED, "findings": [], "failed": [], "extra": 1},
    {"judged": "x", "findings": [], "failed": []},
    {"judged": [1], "findings": [], "failed": []},
    {"judged": JUDGED, "findings": {}, "failed": []},
    {"judged": JUDGED, "findings": ["x"], "failed": []},
    {"judged": [], "findings": [], "failed": "x"},
    {"judged": [], "findings": [], "failed": ["a#1"]},
    {"judged": JUDGED, "findings": [], "failed": JUDGED},
])
def test_wrong_top_level_is_refused(bad):
    with pytest.raises(BadFindings):
        check(bad, INP)


def test_not_a_dict_is_refused():
    with pytest.raises(BadFindings):
        check([], INP)


@pytest.mark.parametrize("change", [
    {"extra": 1},
    {"sure": "yes"},
    {"files": "a"},
    {"files": [1]},
    {"title": 3},
    {"effect": "bad"},
])
def test_wrong_keys_or_types_are_refused(change):
    data = ok()
    data["findings"][0].update(change)
    with pytest.raises(BadFindings):
        check(data, INP)


def test_missing_key_is_refused():
    data = ok()
    del data["findings"][0]["why"]
    with pytest.raises(BadFindings):
        check(data, INP)


def test_piece_not_in_input_is_refused():
    with pytest.raises(BadFindings):
        check({"judged": ["a#1"], "findings": [finding(piece="a#1")], "failed": []}, INP)


def test_piece_not_judged_is_refused():
    with pytest.raises(BadFindings):
        check({"judged": [], "findings": [finding()], "failed": []}, INP)


def test_judged_not_in_input_is_refused():
    with pytest.raises(BadFindings):
        check({"judged": ["a#1"], "findings": [], "failed": []}, INP)


def test_url_of_another_address_is_refused():
    with pytest.raises(BadFindings):
        check(ok(url="https://evil.example"), INP)


def test_client_of_another_piece_is_refused():
    with pytest.raises(BadFindings):
        check(ok(client="cursor"), INP)


def test_file_not_in_input_is_refused():
    with pytest.raises(BadFindings):
        check(ok(files=["nope.py"]), INP)


def test_secret_like_text_is_refused():
    with pytest.raises(BadFindings):
        check(with_text("ghp_" + "a" * 20), INP)


def test_a_random_string_the_input_lacks_is_refused():
    with pytest.raises(BadFindings, match="not in the input"):
        check(with_text(f"Set it to {KEY_TAIL}."), INP)


def test_a_random_string_a_piece_holds_is_kept():
    [out] = check(with_text(f"Set it to {KEY_TAIL}."), inp_piece_text(f"The key {KEY_TAIL}"))
    assert KEY_TAIL in out["why"]


def test_row_not_in_the_list_of_the_client_is_refused():
    with pytest.raises(BadFindings):
        check(ok(row="a row that is not there"), INP)
    with pytest.raises(BadFindings):
        check(ok(row="the skillOverrides key"), INP)


def test_row_is_kept_exactly_as_the_list_has_it():
    label = "the `@scope/skills` key"
    inp = {**INP, "list": LIST.replace("the `skillOverrides` key", label)}
    assert check(ok(row=label), inp)[0]["row"] == label
    assert check(ok(row=""), inp)[0]["row"] == ""


def test_long_text_is_cut_and_mentions_are_quiet():
    out = check(ok(title="@bob " + "t" * 200, why="w" * 700), INP)[0]
    assert len(out["title"]) == TITLE_MAX and len(out["why"]) == TEXT_MAX
    assert out["title"].startswith("@⁠bob")


# route

NOW = date(2026, 11, 11)  # Wednesday, ISO week 2026-W46


def test_rule1_new_week_resets_urgent_count():
    state = base_state(urgent={"week": "2026-W45", "count": 2})
    plan = route([finding(effect="breaks")], state, JUDGED, INP, NOW)
    assert len(plan.urgent) == 1 and plan.state["urgent"] == {"week": "2026-W46", "count": 1}


def test_rule2_known_or_kept_title_is_dropped():
    inp = {**INP, "known_titles": ["t"]}
    assert route([finding()], base_state(), JUDGED, inp, NOW).state["kept"] == []
    state = base_state(kept=[finding(title="t")])
    assert len(route([finding()], state, JUDGED, INP, NOW).state["kept"]) == 1


def test_rule2_same_title_twice_in_one_run_is_kept_once():
    plan = route([finding(), finding()], base_state(), JUDGED, INP, NOW)
    assert len(plan.state["kept"]) == 1


def test_title_of_an_open_urgent_issue_is_dropped():
    inp = {**INP, "known_titles": ["Claude Code: t"]}
    plan = route([finding(effect="breaks")], base_state(), JUDGED, inp, NOW)
    assert plan.urgent == [] and plan.state["kept"] == []


def test_second_sure_break_of_the_same_row_in_a_run_is_kept():
    two = [finding(effect="breaks", title="a"), finding(effect="wrong-data", title="b")]
    plan = route(two, base_state(), JUDGED, INP, NOW)
    assert [f["title"] for f in plan.urgent] == ["a"]
    assert [f["title"] for f in plan.state["kept"]] == ["b"]
    assert plan.state["urgent"]["count"] == 1


def test_rule3_sure_break_is_urgent():
    plan = route([finding(effect="wrong-data")], base_state(), JUDGED, INP, NOW)
    assert len(plan.urgent) == 1 and plan.state["kept"] == []
    assert plan.state["urgent"]["count"] == 1


def test_third_urgent_in_a_week_goes_to_the_summary():
    state = base_state(urgent={"week": "2026-W46", "count": 2})
    plan = route([finding(effect="breaks", sure=True)], state, JUDGED, INP, NOW)
    assert plan.urgent == [] and plan.state["kept"][0]["overflow"] is True


def test_unsure_break_is_not_urgent():
    plan = route([finding(effect="breaks", sure=False)], base_state(), JUDGED, INP, NOW)
    assert plan.urgent == [] and len(plan.state["kept"]) == 1


def test_rule4_other_effects_are_kept():
    plan = route([finding(effect="gap")], base_state(), JUDGED, INP, NOW)
    assert plan.urgent == [] and "overflow" not in plan.state["kept"][0]


def test_rule5_judged_piece_is_marked_seen():
    plan = route([], base_state(), JUDGED, INP, NOW)
    assert plan.state["sources"]["claude-code-changelog"]["2.1.320"] == "h-2.1.320"


def test_failed_piece_counts_a_try_and_is_not_seen():
    plan = route([], base_state(), [], INP, NOW, failed=JUDGED)
    assert plan.state["tries"] == {PID: 1}
    assert "2.1.320" not in plan.state["sources"]["claude-code-changelog"]


def test_third_try_marks_the_piece_seen_and_keeps_one_item():
    state = base_state(tries={PID: TRIES_MAX - 1})
    plan = route([], state, [], INP, NOW, failed=JUDGED)
    assert plan.state["sources"]["claude-code-changelog"]["2.1.320"] == "h-2.1.320"
    assert plan.state["tries"] == {}
    [item] = plan.state["kept"]
    assert item["title"] == f"Could not judge {PID}"
    assert (item["effect"], item["sure"], item["client"], item["url"], item["version"]) == (
        "unknown", False, "claude-code", URL, "2.1.320")


def test_judged_piece_clears_its_tries():
    plan = route([], base_state(tries={PID: 2}), JUDGED, INP, NOW)
    assert plan.state["tries"] == {}


def test_unjudged_piece_is_not_marked_seen():
    plan = route([], base_state(), [], INP, NOW)
    assert "2.1.320" not in plan.state["sources"]["claude-code-changelog"]


def test_rule6_monday_empties_kept_into_one_summary():
    state = base_state(kept=[finding(effect="outdated"), finding(effect="gap", title="g")])
    plan = route([], state, [], INP, date(2026, 11, 16))
    assert [f["effect"] for f in plan.summary] == ["gap", "outdated"] and plan.state["kept"] == []


def test_summary_order_and_kept_items_without_piece():
    unreadable = {k: v for k, v in finding(title="u").items() if k != "piece"}
    kept = [
        finding(effect="outdated", title="a"), unreadable, finding(effect="gap", title="b"),
        finding(effect="wrong-data", title="c"), finding(effect="breaks", title="d"),
        finding(effect="breaks", sure=False, title="e"),
        finding(effect="outdated", title="f", overflow=True),
    ]
    plan = route([], base_state(kept=kept), [], INP, date(2026, 11, 16))
    assert [f["title"] for f in plan.summary] == ["f", "e", "d", "c", "b", "a", "u"]


def test_no_second_summary_in_a_week_or_when_nothing_kept():
    state = base_state(kept=[finding()], summary_week="2026-W46")
    assert route([], state, [], INP, NOW).summary is None
    assert route([], base_state(), [], INP, date(2026, 11, 16)).summary is None


def test_first_run_of_the_week_posts_the_summary_once():
    state = base_state(kept=[finding()])
    del state["summary_week"]
    plan = route([], state, [], INP, NOW)
    assert len(plan.summary) == 1 and plan.state["summary_week"] == "2026-W46"
    again = route([finding(title="n")], plan.state, JUDGED, INP, date(2026, 11, 12))
    assert again.summary is None and len(again.state["kept"]) == 1
    later = route([], again.state, [], INP, date(2026, 11, 17))
    assert len(later.summary) == 1 and later.state["summary_week"] == "2026-W47"


def test_route_does_not_change_its_inputs():
    state = base_state(kept=[finding(title="k")])
    args = ([finding(effect="breaks")], state, list(JUDGED), copy.deepcopy(INP))
    before = copy.deepcopy(args)
    route(*args, date(2026, 11, 16))
    assert args == before


# labels and word hits

def test_labels_for_an_unsure_gap():
    assert labels(finding(effect="gap", sure=False, client="cursor")) == [
        "automated", "client-change", "cursor", "kitden-gap", "major", "unsure"]


def test_labels_for_a_sure_break():
    assert labels(finding(effect="breaks")) == [
        "automated", "client-change", "claude-code", "breaks", "major"]


def test_a_sure_medium_break_waits_for_the_summary():
    plan = route([finding(effect="breaks", severity="medium")], base_state(), JUDGED, INP, NOW)
    assert plan.urgent == [] and len(plan.state["kept"]) == 1


def test_word_the_model_passed_over_becomes_an_unsure_item():
    hits = word_hits([], JUDGED, inp_piece_text("Renamed skillOverrides to skills.overrides"))
    assert len(hits) == 1 and hits[0]["sure"] is False and hits[0]["effect"] == "unknown"
    assert hits[0]["row"] == "the `skillOverrides` key"
    assert hits[0]["title"] == "Mentions `skillOverrides`" and hits[0]["files"] == [
        "src/kitden/skills.py"]


def test_no_word_hit_when_the_model_named_the_row():
    inp = inp_piece_text("Renamed skillOverrides")
    assert word_hits([finding(row="the `skillOverrides` key")], JUDGED, inp) == []


def test_no_word_hit_for_an_unjudged_piece_or_another_client():
    inp = inp_piece_text("Renamed skillOverrides")
    assert word_hits([], [], inp) == []
    assert word_hits([], JUDGED, inp_piece_text("Renamed skillOverrides", client="cursor")) == []


def test_word_hits_stop_at_the_cap():
    assert len(word_hits([], judged_ids(9), inp_pieces_with_word(9))) == WORD_HITS_MAX == 5


def test_word_hit_names_the_word_and_copies_no_outside_text():
    hits = word_hits([], JUDGED, inp_piece_text("ping @someone about skillOverrides"))
    assert hits[0]["changed"] == "The text of 2.1.320 has the word `skillOverrides`."
    doc = make_inp([{**piece(text="skillOverrides"), "version": ""}])
    assert word_hits([], JUDGED, doc)[0]["changed"] == (
        "The text of this page has the word `skillOverrides`.")


def test_version_of_another_piece_is_refused():
    with pytest.raises(BadFindings):
        check(ok(version="9.9"), INP)


def test_could_not_judge_title_hides_a_secret_like_heading():
    pid = "https://docs.example.com/x#ghp_" + "a" * 20
    inp = make_inp([piece(pid)])
    plan = route([], base_state(tries={pid: TRIES_MAX - 1}), [], inp, NOW, failed=[pid])
    [item] = plan.state["kept"]
    assert item["title"] == "Could not judge a piece of https://docs.example.com/x"


def test_tries_forget_pieces_that_left_the_feed():
    state = base_state(tries={PID: 1, "gone#1": 2})
    plan = route([], state, [], INP, NOW, failed=JUDGED)
    assert plan.state["tries"] == {PID: 2}


def test_an_item_with_no_client_is_named_agent_docs():
    assert client_name({"client": ""}) == "Agent Docs"
    assert client_name({}) == "Agent Docs"
    assert client_name({"client": "codex"}) == "Codex"


def test_the_week_is_named_by_its_iso_year_and_number():
    assert week_of(date(2026, 11, 15)) == "2026-W46"
    assert week_of(date(2027, 1, 1)) == "2026-W53"


# A feed piece through route and back to plan_feed (Task 6.5)

FEED_DAY = "2026-11-10"
FEED_PAGE = "https://code.claude.com/docs/en/planted-feed"


def feed_piece_and_state():
    from doc_address import load_hosts
    from watch_feed import Entry
    from watch_fetch import plan_feed, plan_run
    from watch_pages import Section

    _, state = plan_run(None, {}, {})
    # This week's summary is out already, so `kept` holds what route adds.
    state["summary_week"] = week_of(NOW)
    state["feed"] = {"day": "2026-11-09", "wait": [], "dropped": 0, "held": 0}
    entry = Entry(FEED_DAY, "added", FEED_PAGE + ".md", "claude-code", ())

    def plan(state, entries):
        return plan_feed(state, entries, set(), load_hosts(), lambda page: (
            [Section("Hooks", "## Hooks\nA planted hook.", "h")], page), {}, NOW, 20)

    [p], state = plan(state, [entry])
    return p, state, plan


def test_a_judged_feed_piece_is_recorded_and_leaves_the_queue_next_run():
    p, state, plan = feed_piece_and_state()
    done = route([], state, [p["id"]], make_inp([p]), NOW)
    assert done.state["sources"]["agent-docs-feed"] == {f"{FEED_PAGE}@{FEED_DAY}": p["hash"]}
    pieces, after = plan(done.state, [])
    assert pieces == [] and after["feed"]["wait"] == []
    assert "agent-docs-feed" not in after["sources"]


def test_a_feed_piece_failed_three_times_is_could_not_judge_and_leaves_the_queue():
    p, state, plan = feed_piece_and_state()
    for _ in range(TRIES_MAX):
        state = route([], state, [], make_inp([p]), NOW, failed=[p["id"]]).state
        if len(state["kept"]) == 0:
            [p], state = plan(state, [])  # offered again on the next run
    [item] = state["kept"]
    assert item["title"].startswith("Could not judge agent-docs-feed#")
    assert (item["client"], item["url"], item["version"]) == ("claude-code", FEED_PAGE, "")
    pieces, after = plan(state, [])
    assert pieces == [] and after["feed"]["wait"] == []
    assert "agent-docs-feed" not in after["sources"]


# A doc section that changes on two days is judged twice. In kitden issue 364 items 8 and 10
# were the same env-vars section against the same row, from the runs of 12 and 14 December.
DOC = "https://code.claude.com/docs/en/env-vars#Features that need feature-flag fetching"


def doc_finding(**kw):
    return finding(**{"piece": DOC, "version": "", "effect": "wrong-data", "sure": False,
                      "url": "https://code.claude.com/docs/en/env-vars", **kw})


def doc_inp():
    p = {**piece(), "id": DOC, "version": "", "url": "https://code.claude.com/docs/en/env-vars",
         "kind": "doc", "source": "https://code.claude.com/docs/en/env-vars"}
    return make_inp([p])


def test_a_piece_and_row_kept_from_an_earlier_run_is_one_item():
    old = doc_finding(title="Synced plugins not loaded when feature-flag fetching is off")
    new = doc_finding(title="Synced plugins also need feature-flag fetching on")
    plan = route([new], base_state(kept=[old]), [DOC], doc_inp(), NOW)
    assert [k["title"] for k in plan.state["kept"]] == [new["title"]]


def test_the_graver_of_the_two_stays():
    old = doc_finding(title="old")
    new = doc_finding(title="new", effect="outdated", severity="minor")
    plan = route([new], base_state(kept=[old]), [DOC], doc_inp(), NOW)
    assert [k["title"] for k in plan.state["kept"]] == ["old"]


def test_another_row_or_piece_kept_earlier_stays_apart():
    old = doc_finding(title="old", row="")
    other = {**doc_finding(title="other"), "piece": PID, "version": "2.1.320", "url": URL}
    new = doc_finding(title="new")
    plan = route([new], base_state(kept=[old, other]), [DOC], doc_inp(), NOW)
    assert [k["title"] for k in plan.state["kept"]] == ["old", "other", "new"]


def test_a_word_hit_gives_way_to_a_finding_of_the_same_piece_and_row():
    hit = doc_finding(title="Mentions `x`", effect="unknown", severity="minor", hint=True)
    real = doc_finding(title="real", effect="outdated", severity="minor")
    plan = route([real], base_state(kept=[hit]), [DOC], doc_inp(), NOW)
    assert [k["title"] for k in plan.state["kept"]] == ["real"]
    plan = route([hit], base_state(kept=[real]), [DOC], doc_inp(), NOW)
    assert [k["title"] for k in plan.state["kept"]] == ["real"]


# What a summary or an urgent issue showed in the last weeks

ROW = "the `skillOverrides` key"


def shown(week="2026-W45", **kw):
    return base_state(shown=[remembered(finding(title="shown", **kw), week)])


def test_a_row_shown_lately_makes_a_finding_no_graver_a_repeat():
    for new in (finding(effect="gap", severity="medium"), finding(effect="outdated")):
        [kept] = route([new], shown(effect="gap", severity="medium"), JUDGED, INP,
                       NOW).state["kept"]
        assert kept["repeat"] is True


def test_another_row_client_or_no_row_is_no_repeat():
    state = shown(effect="gap", severity="medium")
    state["shown"] += [{**state["shown"][0], "row": ""}, {**state["shown"][0], "client": "codex",
                                                          "row": "x"}]
    new = [finding(title="a", row=""), finding(title="b", row="x")]
    assert not any(k.get("repeat") for k in route(new, state, JUDGED, INP, NOW).state["kept"])


def test_a_graver_finding_on_a_shown_row_is_handled_as_new():
    state = shown(effect="outdated")
    [kept] = route([finding(effect="gap", severity="medium")], state, JUDGED, INP,
                   NOW).state["kept"]
    assert "repeat" not in kept
    assert len(route([finding(effect="breaks")], state, JUDGED, INP, NOW).urgent) == 1


def test_a_sure_break_is_graver_than_the_unsure_one_shown_before():
    state = shown(effect="breaks", sure=False)
    assert len(route([finding(effect="breaks")], state, JUDGED, INP, NOW).urgent) == 1


def test_a_sure_major_break_is_never_a_repeat():
    # Two real breaks can hit one row within a month: the second is urgent too.
    plan = route([finding(effect="breaks")], shown(effect="breaks"), JUDGED, INP, NOW)
    assert len(plan.urgent) == 1 and "repeat" not in plan.urgent[0]


def test_a_title_shown_lately_is_dropped():
    assert route([finding(title="shown", row="")], shown(), JUDGED, INP, NOW).state["kept"] == []


def test_what_was_shown_is_forgotten_after_four_weeks():
    assert SHOWN_WEEKS == 4
    plan = route([finding(title="shown")], shown("2026-W42"), JUDGED, INP, NOW)
    assert len(plan.state["shown"]) == 1 and plan.state["kept"] == []
    plan = route([finding(title="shown")], shown("2026-W41"), JUDGED, INP, NOW)
    assert plan.state["shown"] == [] and "repeat" not in plan.state["kept"][0]


def test_a_word_hit_is_never_a_repeat():
    hit = finding(title="Mentions `x`", hint=True, effect="unknown")
    [kept] = route([hit], shown(effect="gap"), JUDGED, INP, NOW).state["kept"]
    assert "repeat" not in kept
