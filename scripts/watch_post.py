"""Open the watcher's issues in Kitden and save its memory."""

import argparse
import json
import urllib.parse
from datetime import date, timedelta
from pathlib import Path

import bot_style as style
from bot_issues import GhIssues, ensure_labels, pause
from watch_feed import COUNTS, MODES
from watch_list import row_ids
from watch_route import (
    VERSION_MAX,
    BadFindings,
    Plan,
    _kind,
    _quiet,
    check,
    client_name,
    labels,
    remembered,
    route,
    week_of,
    word_hits,
)
from watch_stale import RULES_CLIENT

SUMMARY_MAX = 60000
FULL_MAX = 40000  # the full items stop here; the rest of the room is for the one-line items
AGENT = "The client watcher"  # its pause issue is "The client watcher is paused"
PAUSED_MEANS = ("That includes its weekly summary: what it finds is kept for its first summary "
                "after this issue is closed.")


# Plain words for the type and severity of docs/watch-effects.md.
WHAT = {
    "breaks": "A Kitden action fails.",
    "wrong-data": "Kitden shows wrong information.",
    "gap": "Kitden does not show this yet.",
    "unknown": "Kitden cannot tell, and says so.",
    "outdated": "Only Kitden's own notes are out of date.",
}
RISK = {"major": "High", "medium": "Medium", "minor": "Low"}
HOW_IT_WORKS = "https://github.com/KonstantinStarovoytov/kitden-sdlc/blob/main/docs/agents.md"
NEXT = ("Add `confirmed` if this is right (it stays open until it is fixed), or close it with "
        "`false-alarm`. Add `good first issue` or `help wanted` only after `confirmed`.")
NEXT_SUMMARY = ("Nothing here is urgent. To act on an item, open an issue for it; this summary "
                "is only a list.")
HOW = f"[how the watcher works]({HOW_IT_WORKS})"

# What a fix must not forget, from Kitden's CONTRIBUTING.md, by the type of the finding.
CHECKS = {
    "docs": "Read the client's own docs first: the note may not say enough.",
    "new-row": "If Kitden should show it, add a row to `docs/clients.md`.",
    "test": "Test with a sandbox home, never your own settings.",
    "apply": "A change to a client's settings goes through preview → Apply with a backup → "
             "verify → Undo.",
    "privacy": "Update `PRIVACY.md` if Kitden now reads a new file or folder.",
    "row": "Update the row in `docs/clients.md` and its checked date.",
    "rules": "For a store rule, update the rule in `docs/platform-rules.md` in kitden-sdlc and "
             "its `Checked:` date.",
    "roadmap": 'Add a line to `ROADMAP.md` under "Not yet released".',
    "guide": "Update `docs/guide.md` if what the user sees changes.",
}
TODO = {
    "breaks": ("test", "apply", "row", "roadmap", "guide"),
    "wrong-data": ("test", "row", "roadmap", "guide"),
    "gap": ("new-row", "test", "privacy", "roadmap", "guide"),
    "unknown": ("docs", "row"),
    "outdated": ("row",),
    # Not a type: what the summary adds when it holds an item of the store rules.
    "store-rules": ("rules",),
}


def dont_forget(effects: list[str], boxes: bool = True) -> str:
    """The checks a fix needs, once each, in the order of CHECKS."""
    keys = {k for e in effects for k in TODO.get(e, ())}
    mark = "- [ ] " if boxes else "- "
    return "\n".join(mark + text for k, text in CHECKS.items() if k in keys)


def _version(item: dict) -> str:
    return _quiet(item.get("version") or "", VERSION_MAX)


def _hint(item: dict) -> bool:
    """A word of a row is in the note but the model found nothing: not a finding."""
    return bool(item.get("hint")) or item.get("title", "").startswith("Mentions `")


def _unread(item: dict) -> bool:
    """A page that could not be read. Items kept before `unread` have only the title; the
    model's findings, whose titles may say anything, always name a piece."""
    return bool(item.get("unread")) or (
        "piece" not in item and item.get("title", "").startswith("Cannot read "))


def _is_line(item: dict) -> bool:
    """Whether the summary gives the item one line: a small note, or a row shown lately."""
    effect, severity = _kind(item)
    return bool(item.get("repeat")) or (effect in ("outdated", "unknown")
                                        and severity == "minor")


def _who(item: dict) -> str:
    return " ".join(x for x in (client_name(item), _version(item)) if x)


def _versions(item: dict, inp: dict) -> str:
    files = item.get("files") or []
    same = bool(files) and all(inp["files"].get(f, {}).get("same_in_release") for f in files)
    kitden = f"main and {inp['release']}" if same else f"main ({inp['release']} not checked)"
    systems = item.get("systems") or ""
    on = f" · systems: {systems}" if systems and systems != "not checked" else ""
    return f"Checked on Kitden {kitden}{on}"


def _foot(item: dict, inp: dict, how: bool = False) -> str:
    """The small print: what was checked and the source."""
    source = f"[source]({item['url']})" if item.get("url") else ""
    return style.small(_versions(item, inp), source, HOW if how else "")


TABLE_HEAD = (f"| # | {style.wide('Client', 20)} | Change | {style.wide('Risk', 16)} | "
              f"{style.wide('Sure', 10)} |\n|---|---|---|---|---|\n")


def _marks(item: dict) -> tuple[str, str, str]:
    """Three badges: the client and its version, the risk, whether the watcher is sure."""
    _, severity = _kind(item)
    client = (style.version(client_name(item), _version(item)) if _version(item)
              else style.info("client", client_name(item)))
    return (client, style.risk(RISK.get(severity, "low").lower()),
            style.sure(bool(item.get("sure"))))


def _badges(item: dict) -> str:
    return style.row(*_marks(item))


def _flat(text) -> str:
    """The model's text on one line, so it cannot start a heading, a list or a box."""
    return " ".join(str(text or "").split())


def _lead(item: dict) -> str:
    """One plain sentence: what the Kitden user gets."""
    effect, _ = _kind(item)
    gets = _flat(item.get("user_gets"))
    gets = "" if gets.strip(" .").lower() in ("", "not checked") else " " + gets
    return f"{WHAT.get(effect, effect)}{gets}"


def _problem(item: dict) -> str:
    return " ".join(x for x in (_flat(item.get("changed")), _flat(item.get("why"))) if x)


def _files(item: dict) -> str:
    files = item.get("files") or []
    return "**Files:** " + ", ".join(f"`{f}`" for f in files) if files else ""


def _item(item: dict, inp: dict, others: list[dict], badges: bool = True) -> str:
    """One item of the summary: the badges (unless a table above has them), the lead line,
    the problem, the fix, the files, the titles of the other findings on its row."""
    lines = [*([_badges(item), ""] if badges else []), _lead(item), ""]
    if _problem(item):
        lines.append(f"**Problem:** {_problem(item)}")
    if _flat(item.get("fix")):
        lines.append(f"**Fix:** {_flat(item['fix'])}")
    if _files(item):
        lines.append(_files(item))
    if others:
        lines.append(f"**Also on this row:** {'; '.join(_flat(o['title']) for o in others)}")
    return "\n".join([*lines, "", _foot(item, inp)])  # GitHub keeps each line on its own


def render_urgent(finding: dict, inp: dict) -> tuple[str, str]:
    """An issue of its own: the badges, the lead line, Problem, Fix, Checklist, what to do."""
    # The title form is what the router matches known issues by: keep it.
    title = f"{client_name(finding)}: {finding['title']}"
    parts = [_badges(finding), _lead(finding)]
    if _problem(finding):
        parts.append(f"### Problem\n{_problem(finding)}")
    fix = "\n".join(x for x in (_flat(finding.get("fix")), _files(finding)) if x)
    if fix:
        parts.append(f"### Fix\n{fix}")
    todo = dont_forget([_kind(finding)[0]])
    if todo:
        parts.append(f"### Checklist\n{todo}")
    parts += [style.box("IMPORTANT", NEXT), _foot(finding, inp, how=True)]
    return title, "\n\n".join(parts) + "\n"


def _hints(items: list[dict]) -> str:
    by_piece: dict[str, list[str]] = {}
    for i in items:
        word = i["title"].removeprefix("Mentions ").strip()
        by_piece.setdefault(_who(i) or "a note", []).append(word)
    parts = [f"{who} mentions {', '.join(words)}" for who, words in by_piece.items()]
    return ("**Mentioned, nothing found:** " + "; ".join(parts) + ". The model checked these "
            "rows and saw no change; look only if you want to.")


def _unread_line(items: list[dict]) -> str:
    """The pages that could not be read, by site. A page with no address to show is named as
    its title names it."""
    sites: dict[str, list[str]] = {}
    for i in items:
        parts = urllib.parse.urlsplit(i.get("url") or "")
        name = i["title"].removeprefix("Cannot read ").removesuffix(" for 3 days")
        paths = sites.setdefault(parts.netloc or name, [])
        if parts.netloc and parts.path not in paths:
            paths.append(parts.path)
    return "**Could not read for 3 days:** " + "; ".join(
        f"{site}: {', '.join(paths)}" if paths else site for site, paths in sites.items())


def _by_row(items: list[dict]) -> list[list[dict]]:
    """The findings on one row of the list together, the one that stands for them first: the
    gravest, as the items come gravest first, but a repeat only when all are repeats."""
    groups: dict = {}
    for n, i in enumerate(sorted(items, key=lambda i: bool(i.get("repeat")))):
        key = (i.get("client"), i["row"]) if i.get("row") else n
        groups.setdefault(key, []).append(i)
    return list(groups.values())


def _lines(groups: list[list[dict]], inp: dict, room: int) -> str:
    """The one-line items, folded, in at most `room` characters; what does not fit is
    counted."""
    ids = {place: row_id for row_id, place in row_ids(inp["list"]).items()}
    head = "<details>\n<summary>Smaller changes, one line each</summary>\n\n"
    foot = "\n\n</details>"
    room -= len(head) + len(foot) + 40  # 40: the line that counts the rest
    out: list[str] = []
    for n, (i, *others) in enumerate(groups):
        source = f" ([source]({i['url']}))" if i.get("url") else ""
        row = ids.get((i.get("client"), i.get("row")), "")
        more = f"(+{len(others)} more on this row)" if others else ""
        parts = (client_name(i), _kind(i)[0], "" if i.get("sure") else "unsure",
                 _flat(i["title"]) + source, " ".join(x for x in (row, more) if x))
        line = "- " + " · ".join(p for p in parts if p)
        if len(line) + 1 > room:
            out.append(f"- and {len(groups) - n} more, not shown")
            break
        room -= len(line) + 1
        out.append(line)
    return head + "\n".join(out) + foot


def render_summary(items: list[dict], today: date,
                   inp: dict | None = None) -> tuple[str, str, list[dict]]:
    """Return the title, the body and the findings shown in full, for the memory."""
    inp = inp or {"files": {}, "release": "the latest release", "list": ""}
    monday = today - timedelta(days=today.weekday())
    hints = [i for i in items if _hint(i)]
    unread = [i for i in items if _unread(i)]
    real = [i for i in items if not _hint(i) and not _unread(i)]
    groups = _by_row(real)
    full = [g for g in groups if not _is_line(g[0])]
    # With several items a table on top holds the badges of each; one item has its own.
    table = len(full) > 1
    rows, blocks, size = [], [], 0
    for n, (i, *others) in enumerate(full, 1):
        title = _flat(i["title"])
        row = ""
        if table:
            client, risk, sure = _marks(i)
            change = _quiet(title, 80).replace("|", "\\|")
            row = f"| {n} | {client} | {change} | {risk} | {sure} |"
        head = f"### {n}. {_who(i)}: {title}" if table else f"### {n}. {title}"
        block = f"{head}\n\n{_item(i, inp, others, badges=not table)}"
        if size + len(row) + len(block) > FULL_MAX:
            break
        rows.append(row)
        blocks.append(block)
        size += len(row) + len(block) + 4
    parts = []
    if table and rows:
        parts.append(TABLE_HEAD + "\n".join(rows))
    parts += blocks
    end = []
    if unread:
        end.append(_unread_line(unread))
    if hints:
        end.append(_hints(hints))
    rules = ["store-rules"] if any(i.get("client") == RULES_CLIENT for i in real) else []
    todo = dont_forget([_kind(i)[0] for i in real] + rules, boxes=False)
    if todo:
        end.append(f"**When you fix one:**\n{todo}")
    end += [style.box("NOTE", NEXT_SUMMARY), style.small(HOW)]
    lines = full[len(blocks):] + [g for g in groups if _is_line(g[0])]
    if lines:
        room = SUMMARY_MAX - len("\n\n".join([*parts, *end])) - 3  # 3: the joins, the last \n
        parts.append(_lines(lines, inp, room))
    body = "\n\n".join([*parts, *end]) + "\n"
    shown = [i for g in full[:len(blocks)] for i in g]
    return f"Client changes, week of {monday}", body, shown


def _append(path: Path, lines: list[dict]) -> None:
    with path.open("a", encoding="utf-8") as f:
        f.writelines(json.dumps(x) + "\n" for x in lines)


def _hold(plan: Plan) -> Plan:
    """The plan of a paused day: nothing posted, every finding kept for the next summary, and
    no urgent issue counted against the week's cap."""
    state = plan.state
    state["kept"] = plan.urgent + (plan.summary or []) + state["kept"]
    state["urgent"]["count"] -= len(plan.urgent)
    if plan.summary:
        state.pop("summary_week", None)  # the summary is still due once the pause is lifted
    return Plan([], None, state)


def feed_log(inp: dict) -> dict | None:
    """The feed's counts of `inp` (watch_fetch.feed_counts) for the log line: the mode and
    each count of watch_feed.COUNTS, and nothing else. None when there are none, or when they
    have another shape (one line says so): the log line is on a public branch, so only a
    known word and whole numbers go there."""
    feed = inp.get("feed")
    if feed is None:
        return None
    if (isinstance(feed, dict) and feed.get("mode") in MODES
            and all(type(feed.get(name)) is int and feed[name] >= 0 for name in COUNTS)):
        return {"mode": feed["mode"], **{name: feed[name] for name in COUNTS}}
    print("The feed's counts have another shape; they are not logged.")
    return None


def run(inp: dict, findings: dict | None, gh: GhIssues, memory: Path, today: date) -> None:
    try:
        found = [] if findings is None else check(findings, inp)
        judged, failed = ([], []) if findings is None else (findings["judged"], findings["failed"])
    except BadFindings as error:
        print(f"Bad findings, nothing posted: {error}")
        raise SystemExit(1) from error
    found += word_hits(found, judged, inp)
    plan = route(found, inp["state"], judged, inp, today, failed)
    ensure_labels(gh)
    paused = pause(gh, AGENT, "client-change", PAUSED_MEANS)
    if paused:
        plan = _hold(plan)
        kept = len(plan.state["kept"])
        print(f"{AGENT} is paused: nothing posted, {kept} finding{'' if kept == 1 else 's'} "
              "kept for its first summary after the pause.")

    posts = [(*render_urgent(f, inp), labels(f)) for f in plan.urgent]
    shown = [*plan.urgent]
    if plan.summary:
        title, body, full = render_summary(plan.summary, today, inp)
        posts.append((title, body, ["automated", "client-change", "summary"]))
        shown += full
    plan.state["shown"] += [remembered(f, week_of(today)) for f in shown]
    addresses = [gh.create(*post) for post in posts]
    opened = {f["title"]: address for f, address in zip(plan.urgent, addresses, strict=False)}

    memory.mkdir(parents=True, exist_ok=True)
    (memory / "state.json").write_text(json.dumps(plan.state, indent=2) + "\n", encoding="utf-8")
    log = {"date": str(today), "pieces": len(inp["pieces"]), "judged": len(judged),
           "failed": len(failed),
           "findings": len(found), "urgent": len(plan.urgent), "summary": len(plan.summary or []),
           "paused": paused}
    feed = feed_log(inp)
    if feed is not None:
        log["feed"] = feed
    _append(memory / "log.jsonl", [log])
    archive = [{"date": str(today), **{k: f[k] for k in
               ("piece", "client", "version", "url", "row", "title", "effect", "severity",
                "sure", "why")},
               "issue": opened.get(f["title"], ""), "kitden": inp.get("kitden", "")}
               for f in found]
    for p in inp["pieces"]:
        if p["id"] in judged and not any(f["piece"] == p["id"] for f in found):
            archive.append({"date": str(today), "piece": p["id"], "client": p["client"],
                            "version": p["version"], "url": p["url"], "row": "", "title": "",
                            "effect": "none", "severity": "", "sure": False, "why": "",
                            "issue": "", "kitden": inp.get("kitden", "")})
    _append(memory / "archive.jsonl", archive)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--findings", type=Path)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--memory", type=Path, required=True)
    parser.add_argument("--today", type=date.fromisoformat, required=True)
    a = parser.parse_args()
    inp = json.loads(a.input.read_text(encoding="utf-8"))
    findings = json.loads(a.findings.read_text(encoding="utf-8")) if a.findings else None
    run(inp, findings, GhIssues(a.repo), a.memory, a.today)


if __name__ == "__main__":
    main()
