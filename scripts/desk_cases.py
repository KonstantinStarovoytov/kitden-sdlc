"""An index of Kitden's test cases, read from the text of its docs/test-cases.md. No model, no
network.

Pure: the caller reads the document and passes its text; nothing here reads the clock, a file or
the network. A document whose shape changed is "not read" (None), never read into wrong
numbers: a fact that was not read is never good news.

- `read` gives the index and the problems (line number, sentence) that kept it from being read.
- `index` is `read`'s index. It gives each tab with its numbers, its cases' keys in the
  document's order and its "No test yet" bullets, and each case by the key of its test: the tab and
  feature it is under, its title, why it matters and its steps with what each should show.

The document's texts are kept as typed; the caller makes them fit the page.
"""

import re

TAB = re.compile(r"^## (.+)$")
NUMBERS = re.compile(r"^(\d+) cases with a test(?: · (\d+) with no test yet)?\.$")
FEATURE = re.compile(r"^<summary><b>(.+)</b> · \d+</summary>$")
CASE = re.compile(r"^<summary>([A-Z]+\d+)\. (.+)</summary>$")  # the ID is for the sentences only
WHY = re.compile(r"^\*\*Why:\*\* (.+)<br>$")
TEST = re.compile(r"^\*\*Test:\*\* `(\w+\.py(?:::\w+){1,2})`<br>$")  # file::name or ::Class::name
ROW = re.compile(r"^\| \d+ \|")  # a step row; the header and "|---|" rows are not
STEP = re.compile(r"^\| \d+ \| ([^|]+?) \| ([^|]+?) \|$")  # no bar inside a cell
NO_TEST_YET = "No test yet"
HAND = "## By hand"
TEST_FOLDER = "tests/browser/"
MAX_PROBLEMS = 20
MAX_CASES = 2000  # Kitden has 166; more is not a document this reads
MAX_TABS = 40  # Kitden has 9; a document with more is not one this reads, and desk.json stays small


def _capital(why: str) -> str:
    return why[:1].upper() + why[1:]


def _read_line(line: str, case: dict) -> bool:
    """Add what a line of a case holds: its why, its test or a step. False for a step row that
    is not exactly a step and what to expect (a stray bar in a cell would be read wrong)."""
    if (why := WHY.match(line)):
        case["why"] = _capital(why.group(1))
    elif (test := TEST.match(line)):
        case["key"] = TEST_FOLDER + test.group(1)
    elif (step := STEP.match(line)):
        case["steps"].append([step.group(1), step.group(2)])
    elif ROW.match(line):
        return False
    return True


def read(text: str) -> tuple[dict | None, list[tuple[int, str]]]:
    """The index of the document and its problems, each (line number from 1, sentence), in the
    document's order and at most MAX_PROBLEMS. The index is None exactly when there is a problem:
    no tab or more than MAX_TABS, a tab named twice, a tab with no numbers line, numbers that do
    not agree with the cases and bullets found, a test named twice, a case with no test, no why or
    no steps, or more than MAX_CASES cases. The hand cases after "## By hand" are not read. The
    reader goes on after a problem where it can, so one run names them all. A line's "\r" at its
    end is dropped first, so a copy with Windows line ends reads the same."""
    problems: list[tuple[int, str]] = []
    tabs: list[dict] = []
    heads: list[int] = []  # per tab: the line of its heading
    numbered: list[int] = []  # per tab: the line of its numbers line
    opened_cases: list[dict] = []  # every case, in order
    found: list[int] = []  # per tab: the cases found
    bullets: list[int] = []  # per tab: the "No test yet" bullets found
    feature = case = None
    stopped = False
    for number, line in enumerate(text.split("\n"), 1):
        line = line.removesuffix("\r")  # a copy with Windows line ends reads as the same document
        if line == HAND:
            break
        if (tab := TAB.match(line)):
            if len(tabs) == MAX_TABS:
                problems.append((1, f"More than {MAX_TABS} tabs."))
                stopped = True
                break
            if any(seen["name"] == tab.group(1) for seen in tabs):
                problems.append((number, f"{tab.group(1)}: the tab is named twice."))
            tabs.append({"name": tab.group(1), "tested": None, "none": 0,
                         "cases": [], "none_yet": []})
            heads.append(number)
            numbered.append(number)
            found.append(0)
            bullets.append(0)
            feature = case = None
        elif not tabs:
            continue
        elif tabs[-1]["tested"] is None:
            if (numbers := NUMBERS.match(line)):
                tabs[-1]["tested"] = int(numbers.group(1))
                tabs[-1]["none"] = int(numbers.group(2) or 0)
                numbered[-1] = number
        elif (named := FEATURE.match(line)):
            feature, case = named.group(1), None
        elif (opened := CASE.match(line)):
            if len(opened_cases) == MAX_CASES:
                problems.append((1, f"More than {MAX_CASES} cases."))
                stopped = True
                break
            found[-1] += 1
            if feature is None or feature == NO_TEST_YET:
                problems.append((number, f"{tabs[-1]['name']}, {opened.group(1)}: "
                                         "the case is not under a feature."))
                case = None
                continue
            case = {"tab": tabs[-1]["name"], "feature": feature, "title": opened.group(2),
                    "why": None, "steps": [], "key": None,
                    "_at": len(tabs) - 1, "_id": opened.group(1), "_line": number, "_bad": False}
            opened_cases.append(case)
        elif feature == NO_TEST_YET:
            if line.startswith("- "):
                bullets[-1] += 1
                tabs[-1]["none_yet"].append(line[2:])
        elif case is not None and not _read_line(line, case):
            case["_bad"] = True  # named by its row; "no steps" would name the same mistake twice
            problems.append((number, f"{tabs[-1]['name']}, {case['_id']}: "
                                     'the row is not "| n | step | expect |".'))
    if not tabs:
        problems.append((1, "No tab was found."))
    for at, tab in enumerate(tabs):
        name = tab["name"]
        if tab["tested"] is None:
            problems.append((heads[at], f'{name}: no line '
                                        '"N cases with a test · M with no test yet."'))
        elif not stopped:
            if tab["tested"] != found[at]:
                problems.append((numbered[at], f"{name}: the line says {tab['tested']} "
                                               f"cases with a test, the tab has {found[at]}."))
            if tab["none"] != bullets[at]:
                problems.append((numbered[at], f"{name}: the line says {tab['none']} with "
                                               f'no test yet, "{NO_TEST_YET}" has {bullets[at]}.'))
    cases: dict[str, dict] = {}
    owner: dict[str, str] = {}  # test key -> the ID of the first case that names it
    for case in opened_cases:
        at, line, ident = case.pop("_at"), case.pop("_line"), case.pop("_id")
        where = f"{case['tab']}, {ident}"
        key = case.pop("key")
        bad = case.pop("_bad")
        if key is None:
            problems.append((line, f"{where}: the case has no **Test:** line."))
        if case["why"] is None:
            problems.append((line, f"{where}: the case has no **Why:** line."))
        if not case["steps"] and not bad:
            problems.append((line, f"{where}: the case has no steps."))
        if key is None:
            continue
        if key in cases:
            problems.append((line, f"{where}: its test is also the test of {owner[key]}."))
            continue
        cases[key] = case
        owner[key] = ident
        tabs[at]["cases"].append(key)
    problems.sort(key=lambda problem: problem[0])  # stable: the order within a line is kept
    problems = problems[:MAX_PROBLEMS]
    return (None if problems else {"tabs": tabs, "cases": cases}), problems


def index(text: str) -> dict | None:
    """The tabs and the cases of the document, or None when `read` found a problem."""
    return read(text)[0]
