"""The index of Kitden's test cases: read from docs/test-cases.md, so that a failed test can say
which tab and feature it belongs to and show its steps. The fixture is a cut of the real
document, kept as it is, so the reader is proved on the real format."""
from pathlib import Path

from desk_cases import MAX_CASES, MAX_PROBLEMS, MAX_TABS, index, read

FIXTURES = Path(__file__).parent / "fixtures" / "desk_cases"
TEXT = (FIXTURES / "test-cases.md").read_text(encoding="utf-8")
GROUPS = ("tests/browser/test_context_groups.py::"
          "test_a_header_opens_its_group_with_the_mouse_and_the_keyboard")


def without(text, start, count=1):
    """The text with `count` lines removed, from the first line that starts with `start`."""
    lines = text.split("\n")
    at = next(i for i, line in enumerate(lines) if line.startswith(start))
    return "\n".join(lines[:at] + lines[at + count:])


def test_the_fixture_gives_three_tabs_with_the_documents_numbers():
    found = index(TEXT)
    assert [(t["name"], t["tested"], t["none"]) for t in found["tabs"]] == [
        ("Overview", 10, 4), ("Catalog and sources", 5, 0), ("Context", 1, 0)]
    assert len(found["cases"]) == 16


def test_a_case_keeps_its_tab_feature_title_why_and_steps():
    case = index(TEXT)["cases"][GROUPS]
    assert (case["tab"], case["feature"]) == ("Context", "Groups and plugins")
    assert case["title"] == ("A group header opens and closes its group with the mouse "
                             "and the keyboard")
    assert case["why"].startswith("A person could not fold a group") and "<br>" not in case["why"]
    assert len(case["steps"]) == 6
    assert case["steps"][5] == ["Press Tab", "Focus is on **Turn off superpowers**"]


def test_bold_and_a_dash_stay_in_the_steps_as_typed():
    case = index(TEXT)["cases"][
        "tests/browser/test_context_numbers.py::"
        "test_after_apply_the_overview_card_says_a_new_chat_shows_it"]
    assert case["feature"] == "Cards, worst first"
    assert case["steps"][0] == [
        'Open Kitden; on the "Skill list in Claude Code" card click **Set to 1.1%**.', "—"]


def test_a_why_that_starts_lower_case_gets_a_capital():
    case = index(TEXT)["cases"][
        "tests/browser/test_worst_first.py::test_the_first_card_is_the_skill_list_with_its_fix"]
    assert case["why"] == ("The biggest problem would hide below smaller ones and its fix "
                           "would be a page away")


def test_a_test_with_a_class_keeps_the_class_in_its_key():
    text = TEXT.replace("test_context_groups.py::test_a_header",
                        "test_context_groups.py::TestGroups::test_a_header")
    assert GROUPS.replace("::test_a", "::TestGroups::test_a") in index(text)["cases"]


def test_the_features_with_no_test_yet_are_counted_not_kept():
    cases = index(TEXT)["cases"].values()
    assert not any(case["feature"] == "No test yet" for case in cases)


def test_no_hand_case_is_in_the_index():
    cases = index(TEXT)["cases"]
    assert not any("H1" in case["title"] or "Cursor" in case["title"]
                   for case in cases.values())
    assert all(key.startswith("tests/browser/") for key in cases)


def test_a_document_with_a_case_deleted_is_not_read():
    # One case no longer reads as a case, so its tab's numbers no longer agree.
    text = TEXT.replace("<summary>O4. Four copy cards fold into one row that opens "
                        "and closes</summary>", "<summary>Four copy cards</summary>")
    assert index(text) is None


def test_a_document_with_a_bullet_deleted_is_not_read():
    assert index(without(TEXT, "- **Show N notes")) is None


def test_a_tab_with_its_numbers_line_deleted_is_not_read():
    assert index(without(TEXT, "5 cases with a test.")) is None


def test_a_case_with_its_test_line_deleted_is_not_read():
    assert index(without(TEXT, "**Test:** `test_plugins.py")) is None


def test_a_case_with_its_why_line_deleted_is_not_read():
    assert index(without(TEXT, "**Why:** A person could not add a marketplace")) is None


def test_a_case_with_no_steps_is_not_read():
    # All the rows of the case that searches for "weather".
    rows = ("+ Add servers", "weather", "Show 5 more")
    lines = [line for line in TEXT.split("\n")
             if not (line.startswith("| ") and any(row in line for row in rows))]
    assert index("\n".join(lines)) is None


def test_a_test_named_twice_is_not_read():
    text = TEXT.replace("test_catalog_skill.py::test_read_more_shows_a_long_description_once",
                        "test_plugins.py::test_a_plugin_added_from_this_computer_is_on_after_"
                        "apply_and_gone_after_undo")
    assert index(text) is None


def test_a_text_with_no_tab_is_not_read():
    assert index("") is None
    assert index("# Test cases\n\nNo tabs here.\n") is None


def test_a_step_row_with_a_stray_bar_is_not_read():
    text = TEXT.replace("| 6 | Press Tab | Focus is on **Turn off superpowers** |",
                        "| 6 | Press | Tab | Focus is on **Turn off superpowers** |")
    assert index(text) is None


def test_a_step_row_with_a_missing_cell_is_not_read():
    assert index(TEXT.replace("| 4 | Press Space | The group is closed |",
                              "| 4 | Press Space |")) is None


def test_a_case_before_the_first_feature_of_its_tab_is_not_read():
    text = TEXT.replace('<details>\n<summary><b>Groups and plugins</b> · 7</summary>\n\n', "")
    assert index(text) is None


def test_a_case_under_no_test_yet_is_not_read():
    text = TEXT.replace("<summary><b>Groups and plugins</b> · 7</summary>",
                        "<summary><b>No test yet</b> · 7</summary>")
    assert index(text) is None


def test_a_document_with_more_tabs_than_kitden_could_have_is_not_read():
    tab = "## Tab {}\n\n0 cases with a test.\n"
    assert index("".join(tab.format(n) for n in range(MAX_TABS))) is not None
    assert index("".join(tab.format(n) for n in range(MAX_TABS + 1))) is None


def where(text, start):
    """The line number (from 1) of the first line that starts with `start`."""
    return next(i for i, line in enumerate(text.split("\n"), 1) if line.startswith(start))


def only(text):
    """The one problem `read` gives for the text; the index is None."""
    found, problems = read(text)
    assert found is None and len(problems) == 1
    return problems[0]


def test_each_tab_keeps_its_cases_in_the_documents_order_and_its_bullets():
    found, problems = read(TEXT)
    assert problems == []
    overview = found["tabs"][0]
    assert len(overview["cases"]) == 10 and len(overview["none_yet"]) == 4
    assert overview["cases"][0] == ("tests/browser/test_context_numbers.py::"
                                    "test_after_apply_the_overview_card_says_a_new_chat_shows_it")
    assert all(key in found["cases"] for tab in found["tabs"] for key in tab["cases"])
    assert not overview["none_yet"][0].startswith("- ")
    assert overview["none_yet"][0].startswith("**Can improve**")


def test_a_wrong_number_is_named_on_its_line():
    text = TEXT.replace("10 cases with a test · 4 with no test yet.",
                        "11 cases with a test · 4 with no test yet.")
    found, problems = read(text)
    line = text.split("\n").index("11 cases with a test · 4 with no test yet.") + 1
    assert found is None
    assert problems == [(line, "Overview: the line says 11 cases with a test, the tab has 10.")]


def test_a_wrong_count_of_bullets_is_named_on_the_numbers_line():
    text = TEXT.replace("· 4 with no test yet.", "· 5 with no test yet.")
    assert only(text) == (where(text, "10 cases with a test"),
                          'Overview: the line says 5 with no test yet, "No test yet" has 4.')


def test_a_tab_with_no_numbers_line_is_named_on_its_heading():
    text = without(TEXT, "5 cases with a test.")
    assert only(text) == (
        where(text, "## Catalog and sources"),
        'Catalog and sources: no line "N cases with a test · M with no test yet."')


def test_a_case_with_no_test_why_or_steps_is_named_on_its_summary():
    text = without(TEXT, "**Test:** `test_plugins.py")
    assert only(text) == (where(text, "<summary>S1."),
                          "Catalog and sources, S1: the case has no **Test:** line.")
    text = without(TEXT, "**Why:** A person could not add a marketplace")
    assert only(text) == (where(text, "<summary>S1."),
                          "Catalog and sources, S1: the case has no **Why:** line.")
    rows = ("+ Add servers", "weather", "Show 5 more")
    text = "\n".join(line for line in TEXT.split("\n")
                     if not (line.startswith("| ") and any(row in line for row in rows)))
    assert only(text) == (where(text, "<summary>S4."),
                          "Catalog and sources, S4: the case has no steps.")


def test_a_step_row_that_is_not_three_cells_is_named_on_its_own_line():
    row = "| 6 | Press Tab | Focus is on **Turn off superpowers** |"
    text = TEXT.replace(row, "| 6 | Press | Tab | Focus is on **Turn off superpowers** |")
    assert only(text) == (where(text, "| 6 | Press | Tab"),
                          'Context, C66: the row is not "| n | step | expect |".')


def test_a_case_whose_only_row_is_wrong_is_named_once_by_the_row():
    text = TEXT.replace("| 1 | Open **Gateway** and click **+ Add servers** | The heading",
                        "| 1 | Open | Gateway | The heading")
    lines = text.split("\n")
    start = where(text, "| 1 | Open | Gateway")
    del lines[start:start + 3]  # the other rows of S4
    text = "\n".join(lines)
    assert only(text) == (where(text, "| 1 | Open | Gateway"),
                          'Catalog and sources, S4: the row is not "| n | step | expect |".')


def test_a_case_outside_a_feature_or_under_no_test_yet_is_named_on_its_summary():
    text = TEXT.replace("<summary><b>Groups and plugins</b> · 7</summary>",
                        "<summary><b>No test yet</b> · 7</summary>")
    found, problems = read(text)
    assert found is None
    assert problems[0] == (where(text, "<summary>C66."),
                           "Context, C66: the case is not under a feature.")
    text = TEXT.replace('<details>\n<summary><b>Groups and plugins</b> · 7</summary>\n\n', "")
    assert read(text)[1][0] == (where(text, "<summary>C66."),
                                "Context, C66: the case is not under a feature.")


def test_a_test_named_by_two_cases_names_the_first_one():
    text = TEXT.replace("test_catalog_skill.py::test_read_more_shows_a_long_description_once",
                        "test_plugins.py::test_a_plugin_added_from_this_computer_is_on_after_"
                        "apply_and_gone_after_undo")
    assert only(text) == (where(text, "<summary>S2."),
                          "Catalog and sources, S2: its test is also the test of S1.")


def test_a_text_with_no_tab_or_no_text_says_so_on_line_1():
    assert read("") == (None, [(1, "No tab was found.")])
    assert read("# Test cases\n\nNo tabs here.\n") == (None, [(1, "No tab was found.")])


def test_more_tabs_than_the_limit_is_named_on_line_1():
    tab = "## Tab {}\n\n0 cases with a test.\n"
    found, problems = read("".join(tab.format(n) for n in range(MAX_TABS + 1)))
    assert found is None and problems == [(1, "More than 40 tabs.")]


def test_more_cases_than_the_limit_is_named_on_line_1():
    case = ("<summary>A{n}. Title {n}</summary>\n\n**Test:** `t.py::test_{n}`<br>\n"
            "**Why:** why<br>\n\n| 1 | step | shows |\n")
    head = "## Tab\n\n{n} cases with a test.\n\n<summary><b>F</b> · {n}</summary>\n\n"
    body = "".join(case.format(n=n) for n in range(MAX_CASES + 1))
    found, problems = read(head.format(n=MAX_CASES + 1) + body)
    assert found is None and problems == [(1, "More than 2000 cases.")]
    found, problems = read(head.format(n=MAX_CASES) +
                           "".join(case.format(n=n) for n in range(MAX_CASES)))
    assert problems == [] and len(found["cases"]) == MAX_CASES


def test_two_problems_in_one_text_are_both_returned_in_order():
    text = TEXT.replace("5 cases with a test.", "6 cases with a test.")
    text = text.replace("10 cases with a test · 4", "11 cases with a test · 4")
    text = without(text, "**Why:** A person could not add a marketplace")
    found, problems = read(text)
    assert found is None and len(problems) == 3
    assert [line for line, _ in problems] == sorted(line for line, _ in problems)
    assert problems[0][1].startswith("Overview: the line says 11")
    assert problems[1][1].startswith("Catalog and sources: the line says 6")
    assert problems[2][1].endswith("the case has no **Why:** line.")


def test_thirty_broken_cases_give_twenty_problems():
    case = ("<summary>A{n}. Title {n}</summary>\n\n**Test:** `t.py::test_{n}`<br>\n\n"
            "| 1 | step | shows |\n")
    text = ("## Tab\n\n30 cases with a test.\n\n<summary><b>F</b> · 30</summary>\n\n"
            + "".join(case.format(n=n) for n in range(30)))
    found, problems = read(text)
    assert found is None and len(problems) == MAX_PROBLEMS


def test_the_index_is_none_exactly_when_there_are_problems():
    texts = [TEXT, "", without(TEXT, "- **Show N notes"), without(TEXT, "5 cases with a test."),
             TEXT.replace("· 4 with", "· 5 with"), without(TEXT, "**Test:** `test_plugins.py")]
    for text in texts:
        found, problems = read(text)
        assert (found is None) == bool(problems)
        assert index(text) == found


def test_a_tab_with_two_bullets_and_no_cases_reads_with_no_cases():
    text = ("## Tab\n\n0 cases with a test · 2 with no test yet.\n\n"
            "<summary><b>No test yet</b> · 2</summary>\n\n- first\n- second\n")
    found, problems = read(text)
    assert problems == []
    assert found["tabs"][0]["cases"] == [] and found["tabs"][0]["none_yet"] == ["first", "second"]


def test_windows_line_ends_read_as_the_same_document():
    crlf = TEXT.replace("\n", "\r\n")
    assert read(crlf) == read(TEXT)
    broken = without(TEXT, "**Test:** `test_plugins.py")
    assert read(broken.replace("\n", "\r\n")) == read(broken)
    assert read(broken)[1]


def test_two_tabs_of_one_name_are_named_on_the_second_heading():
    tab = ("## Tab\n\n0 cases with a test · 1 with no test yet.\n\n"
           "<summary><b>No test yet</b> · 1</summary>\n\n- one\n\n")
    found, problems = read(tab + tab)
    assert found is None
    assert problems == [(9, "Tab: the tab is named twice.")]


def test_kitdens_whole_document_reads():
    # Kitden's docs/test-cases.md at origin/main 76bc022, kept as it is.
    text = (Path(__file__).parent / "fixtures" / "desk_check" / "test-cases.md").read_text(
        encoding="utf-8")
    found, problems = read(text)
    assert problems == []
    assert len(found["tabs"]) == 9
    assert sum(t["tested"] for t in found["tabs"]) == len(found["cases"]) == 166
    assert sum(t["none"] for t in found["tabs"]) == 30
    assert sum(len(t["none_yet"]) for t in found["tabs"]) == 30
