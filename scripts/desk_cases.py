"""An index of Kitden's test cases, read from the text of its docs/test-cases.md. No model, no
network.

Pure: the caller reads the document and passes its text; nothing here reads the clock, a file or
the network. A document whose shape changed is "not read" (None), never read into wrong
numbers: a fact that was not read is never good news.

- `index` gives each tab with its numbers, and each case by the key of its test: the tab and
  feature it is under, its title, why it matters and its steps with what each should show.

The document's texts are kept as typed; the caller makes them fit the page.
"""

import re

TAB = re.compile(r"^## (.+)$")
NUMBERS = re.compile(r"^(\d+) cases with a test(?: · (\d+) with no test yet)?\.$")
FEATURE = re.compile(r"^<summary><b>(.+)</b> · \d+</summary>$")
CASE = re.compile(r"^<summary>[A-Z]+\d+\. (.+)</summary>$")  # the ID is not kept
WHY = re.compile(r"^\*\*Why:\*\* (.+)<br>$")
TEST = re.compile(r"^\*\*Test:\*\* `(\w+\.py(?:::\w+){1,2})`<br>$")  # file::name or ::Class::name
ROW = re.compile(r"^\| \d+ \|")  # a step row; the header and "|---|" rows are not
STEP = re.compile(r"^\| \d+ \| ([^|]+?) \| ([^|]+?) \|$")  # no bar inside a cell
NO_TEST_YET = "No test yet"
HAND = "## By hand"
TEST_FOLDER = "tests/browser/"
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


def index(text: str) -> dict | None:
    """The tabs and the cases of the document, or None when its shape is not the one this reads:
    no tab or more than MAX_TABS, a tab with no numbers line, numbers that do not agree with the
    cases and bullets found, a test named twice, or a case with no test, no why or no steps. The
    hand cases after "## By hand" are not read."""
    tabs: list[dict] = []
    read: list[dict] = []  # every case, in order
    found: list[int] = []  # per tab: the cases found
    bullets: list[int] = []  # per tab: the "No test yet" bullets found
    feature = case = None
    for line in text.split("\n"):
        if line == HAND:
            break
        if (tab := TAB.match(line)):
            if len(tabs) == MAX_TABS:
                return None
            tabs.append({"name": tab.group(1), "tested": None, "none": 0})
            found.append(0)
            bullets.append(0)
            feature = case = None
        elif not tabs:
            continue
        elif tabs[-1]["tested"] is None:
            if (numbers := NUMBERS.match(line)):
                tabs[-1]["tested"] = int(numbers.group(1))
                tabs[-1]["none"] = int(numbers.group(2) or 0)
        elif (named := FEATURE.match(line)):
            feature, case = named.group(1), None
        elif (opened := CASE.match(line)):
            if feature is None or feature == NO_TEST_YET:
                return None
            case = {"tab": tabs[-1]["name"], "feature": feature, "title": opened.group(1),
                    "why": None, "steps": [], "key": None}
            read.append(case)
            found[-1] += 1
        elif feature == NO_TEST_YET:
            bullets[-1] += line.startswith("- ")
        elif case is not None and not _read_line(line, case):
            return None
    if not tabs:
        return None
    for tab, count, bullet in zip(tabs, found, bullets, strict=True):
        if tab["tested"] != count or tab["none"] != bullet:
            return None
    cases = {}
    for case in read:
        key = case.pop("key")
        if key is None or key in cases or case["why"] is None or not case["steps"]:
            return None
        cases[key] = case
    return {"tabs": tabs, "cases": cases}
