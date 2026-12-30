"""Check the judge's findings and decide which are urgent and which wait for the summary."""

import copy
import json
from dataclasses import dataclass
from datetime import date, timedelta

from post_findings import MENTION, SECRET_LIKE, WORD_JOINER
from secret_filter import in_text, unknown_runs
from watch_list import CLIENTS, parse_list, row_labels, terms

URGENT_PER_WEEK = 2
WORD_HITS_MAX = 5
TRIES_MAX = 3
TITLE_MAX = 100
TEXT_MAX = 600
VERSION_MAX = 100
SHOWN_WEEKS = 4  # how long the memory keeps what a summary or an urgent issue showed
# The type and the severity of a finding: docs/watch-effects.md.
EFFECTS = ("breaks", "wrong-data", "unknown", "outdated", "gap")
SEVERITIES = ("major", "medium", "minor")
STRINGS = ("piece", "client", "title", "changed", "version", "url", "row", "effect",
           "severity", "user_gets", "systems", "why", "fix")
CUT = ("title", "changed", "user_gets", "systems", "why", "fix")
KEYS = {*STRINGS, "files", "sure"}
TOP_KEYS = {"judged", "findings", "failed"}
NAMES = {v: k for k, v in CLIENTS.items()}


class BadFindings(Exception):
    pass


@dataclass
class Plan:
    urgent: list[dict]
    summary: list[dict] | None
    state: dict


def _need(ok: bool, why: str) -> None:
    if not ok:
        raise BadFindings(why)


def check(findings: dict, inp: dict) -> list[dict]:
    _need(isinstance(findings, dict) and set(findings) == TOP_KEYS,
          "top level")
    judged, items, failed = findings["judged"], findings["findings"], findings["failed"]
    _need(all(isinstance(x, list) for x in (judged, items, failed)), "top level lists")
    pieces = {p["id"]: p for p in inp["pieces"]}
    _need(all(isinstance(j, str) and j in pieces for j in judged + failed),
          "judged or failed piece not fetched")
    _need(not set(judged) & set(failed), "piece both judged and failed")
    # A long random string the model wrote is a key cut short unless the input holds it.
    in_input = in_text(json.dumps(inp, ensure_ascii=False))
    out = []
    for item in items:
        _need(isinstance(item, dict) and set(item) == KEYS, "finding keys")
        _need(all(isinstance(item[k], str) for k in STRINGS), "finding text types")
        _need(isinstance(item["sure"], bool), "sure must be true or false")
        _need(isinstance(item["files"], list) and all(isinstance(f, str) for f in item["files"]),
              "files must be a list of strings")
        _need(item["effect"] in EFFECTS, "unknown effect")
        _need(item["severity"] in SEVERITIES, "unknown severity")
        _need(item["piece"] in judged and item["piece"] in pieces, "piece not judged")
        src = pieces[item["piece"]]
        _need(all(item[k] == src[k] for k in ("url", "client", "version")), "url, client, version")
        _need(all(f in inp["files"] for f in item["files"]), "file not in input")
        rows = {label for (client, _), label in row_labels(inp["list"]).items()
                if client == src["client"]}
        _need(item["row"] in {"", *rows}, "row not in the list")
        texts = [item[k] for k in STRINGS] + item["files"]
        _need(not any(SECRET_LIKE.search(t) for t in texts), "secret-like text")
        _need(not unknown_runs(texts, in_input), "a long random string that is not in the input")
        clean = dict(item)
        for k in CUT:
            clean[k] = _quiet(item[k], TITLE_MAX if k == "title" else TEXT_MAX)
        out.append(clean)
    return out


def client_name(item: dict) -> str:
    """The client's name; an item with no client is about Agent Docs, such as its manifest."""
    return NAMES.get(item.get("client", ""), item.get("client") or "Agent Docs")


def week_of(today: date) -> str:
    """The ISO week, as the memory keeps it: "2026-W46"."""
    year, week, _ = today.isocalendar()
    return f"{year}-W{week:02d}"


def _quiet(text: str, limit: int) -> str:
    return MENTION.sub("@" + WORD_JOINER, text)[:limit]


def _kind(f: dict) -> tuple[str, str]:
    """The type and severity. Findings kept in memory before docs/watch-effects.md say "minor"
    and have no severity."""
    effect = {"minor": "outdated"}.get(f["effect"], f["effect"])
    return effect, f.get("severity") or "minor"


def _grade(f: dict) -> int:
    if f.get("overflow"):
        return 0
    if f["effect"] in ("breaks", "wrong-data") and not f["sure"]:
        return 1
    effect, severity = _kind(f)
    return 2 + 10 * SEVERITIES.index(severity) + EFFECTS.index(effect)


def _urgent(f: dict) -> bool:
    return f["effect"] in ("breaks", "wrong-data") and f["sure"] and f.get("severity") == "major"


def remembered(f: dict, week: str) -> dict:
    """What the memory keeps of a finding a summary or an urgent issue showed."""
    return {"title": f["title"], "client": f.get("client", ""), "row": f.get("row", ""),
            "grade": _grade(f), "week": week}


def lately_shown(state: dict, today: date) -> list[dict]:
    """What was shown in the last SHOWN_WEEKS weeks."""
    first = week_of(today - timedelta(weeks=SHOWN_WEEKS))
    return [s for s in state.get("shown", []) if s["week"] >= first]


def _repeats(f: dict, shown: list[dict]) -> bool:
    """Whether the row of `f` was shown lately with something at least as grave. A sure, major
    break or wrong data is never a repeat: two real breaks can hit one row in a month, and a
    missed one costs more than a second issue."""
    return bool(f["row"]) and not f.get("hint") and not _urgent(f) and any(
        (s["client"], s["row"]) == (f["client"], f["row"]) and s["grade"] <= _grade(f)
        for s in shown)


def _place(f: dict) -> tuple[str, str] | None:
    """The piece and the row of a finding. A doc section changed on two days is judged on
    both, and the second finding about the same row is the same change under another title.
    Within a run the judge already makes one finding a row and piece."""
    return (f["piece"], f["row"]) if f.get("piece") and f.get("row") else None


def _not_judged(piece: dict) -> dict:
    title = f"Could not judge {piece['id']}"
    if SECRET_LIKE.search(title):
        title = f"Could not judge a piece of {piece['source']}"
    return {"effect": "unknown", "severity": "medium", "sure": False,
            "title": _quiet(title, TITLE_MAX),
            "client": piece["client"], "url": piece["url"], "version": piece["version"],
            "changed": f"The model failed on this piece {TRIES_MAX} times; it is now skipped.",
            "why": "Read the source by hand.", "user_gets": "not checked",
            "systems": "not checked", "row": "", "files": []}


def route(findings: list[dict], state: dict, judged: list[str], inp: dict, today: date,
          failed: list[str] = ()) -> Plan:
    new = copy.deepcopy(state)
    this_week = week_of(today)
    if new["urgent"]["week"] != this_week:
        new["urgent"] = {"week": this_week, "count": 0}
    new["shown"] = lately_shown(new, today)
    titles = set(inp["known_titles"]) | {k["title"] for k in new["kept"] + new["shown"]}
    urgent, grave_rows = [], set()
    earlier = {_place(k): k for k in new["kept"] if _place(k)}
    for f in copy.deepcopy(findings):
        if f["title"] in titles or f"{client_name(f)}: {f['title']}" in titles:
            continue
        titles.add(f["title"])
        if _repeats(f, new["shown"]):
            f["repeat"] = True  # one line of the summary
        old = earlier.pop(_place(f), None)
        if old is not None:  # one change seen on two days: the graver stays, else the newer;
            # a word hit gives way to what the model found
            new["kept"].remove(old)
            if (bool(old.get("hint")), _grade(old)) < (bool(f.get("hint")), _grade(f)):
                new["kept"].append(old)
                continue
        if _urgent(f):
            first = (f["client"], f["row"]) not in grave_rows
            grave_rows.add((f["client"], f["row"]))
            if first and new["urgent"]["count"] < URGENT_PER_WEEK:
                new["urgent"]["count"] += 1
                urgent.append(f)
                continue
            if first:
                f["overflow"] = True
        new["kept"].append(f)
    today_ids = {p["id"] for p in inp["pieces"]}
    tries = {k: v for k, v in new.get("tries", {}).items() if k in today_ids}
    new["tries"] = tries
    for piece in inp["pieces"]:
        pid = piece["id"]
        if pid in failed:
            tries[pid] = tries.get(pid, 0) + 1
            if tries[pid] < TRIES_MAX:
                continue
            new["kept"].append(_not_judged(piece))
        elif pid not in judged:
            continue
        tries.pop(pid, None)
        new["sources"].setdefault(piece["source"], {})[piece["key"]] = piece["hash"]
    summary = None
    if new["kept"] and new.get("summary_week") != this_week:
        summary = sorted(new["kept"], key=_grade)
        new["kept"], new["summary_week"] = [], this_week
    return Plan(urgent, summary, new)


def labels(finding: dict) -> list[str]:
    effect, severity = _kind(finding)
    out = ["automated", "client-change", finding["client"],
           "kitden-gap" if effect == "gap" else effect, severity]
    return out + ([] if finding["sure"] else ["unsure"])


def word_hits(findings: list[dict], judged: list[str], inp: dict) -> list[dict]:
    words, raw = terms(inp["list"]), row_labels(inp["list"])
    hits = []
    for piece in inp["pieces"]:
        if piece["id"] not in judged:
            continue
        named = {f["row"] for f in findings if f["piece"] == piece["id"]}
        for row in parse_list(inp["list"]):
            label = raw[(row.client, row.what)]
            if row.client != piece["client"] or label in named:
                continue
            word = next((w for w in words[(row.client, row.what)] if w in piece["text"]), None)
            if word is None:
                continue
            where = _quiet(piece["version"], VERSION_MAX) or "this page"
            hits.append({
                "piece": piece["id"], "client": row.client, "title": f"Mentions `{word}`",
                "hint": True,
                "changed": f"The text of {where} has the word `{word}`.",
                "version": piece["version"],
                "url": piece["url"], "row": label, "files": row.files,
                "effect": "unknown", "severity": "minor", "sure": False,
                "user_gets": "not checked",
                "systems": "not checked",
                "why": "The word is in the text; the model reported nothing for this row.",
            })
    return hits[:WORD_HITS_MAX]
