"""The index of Kitden's test cases: read from docs/test-cases.md, so that a failed test can say
which tab and feature it belongs to and show its steps. The fixture is a cut of the real
document, kept as it is, so the reader is proved on the real format."""
from pathlib import Path

from desk_cases import MAX_TABS, index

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
    assert found["tabs"] == [{"name": "Overview", "tested": 10, "none": 4},
                             {"name": "Catalog and sources", "tested": 5, "none": 0},
                             {"name": "Context", "tested": 1, "none": 0}]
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
