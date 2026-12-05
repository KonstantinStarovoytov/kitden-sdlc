# Test cases

What each browser test does on the page, step by step; what the page does that no test checks yet;
and what to check by hand before a release. How the tests run, and what they prove against the
real clients: [Developing Kitden](development.md#what-runs-where).

How to read it:

- A section is a tab of the page. Open a feature, then a case. One case is one browser test.
- Each row is a step and what the test checks right after it ("—": nothing yet).
- **Browsers:** "all four" is Chromium, Chrome, Firefox and WebKit. Browser tests run every
  night on the demo sample, with no network and no real client; they do not run on pull requests.
- **No test yet:** no browser test does it. Unit or the page's Node tests may cover a part.
- **By hand: H\<n\>:** a [hand case](#by-hand), for what needs a signed-in client.

## Overview

10 cases with a test · 4 with no test yet.

<details>
<summary><b>Cards, worst first</b> · 5</summary>

<details>
<summary>O1. After Apply the skill list card says the new limit and leaves Needs attention</summary>

**Why:** A fixed limit would still be shown as a problem to a person.<br>
**Test:** `test_context_numbers.py::test_after_apply_the_overview_card_says_a_new_chat_shows_it`<br>
**Browsers:** all four, every night

| # | Step | Expect |
|---|---|---|
| 1 | Open Kitden; on the "Skill list in Claude Code" card click **Set to 1.1%**. | — |
| 2 | Click **Apply**. | **Undo** shows |
| 3 | Go to Overview. | The "Skill list in Claude Code" card says "The limit was changed after this chat: it is 1.1% now."; the **Needs attention** group does not hold that card |

</details>
<details>
<summary>O2. The lede's number matches the attention cards shown</summary>

**Why:** The Overview would promise a number of problems that does not match what a person sees.<br>
**Test:** `test_context_counts.py::test_the_lede_counts_the_cards_it_shows`<br>
**Browsers:** all four, every night

| # | Step | Expect |
|---|---|---|
| 1 | Setup: brandkit turned off in the user's Claude Code settings; brainstorming and dup-a to dup-d copied into Claude Code's and Cursor's skill folders | — |
| 2 | Open the Overview | The lede says "need your attention"; the first attention card shows; the number in the lede equals the number of attention cards; there is one "load more than once" card |

</details>
<details>
<summary>O3. The first card is the skill list, and its button sets the suggested limit</summary>

**Why:** the biggest problem would hide below smaller ones and its fix would be a page away<br>
**Test:** `test_worst_first.py::test_the_first_card_is_the_skill_list_with_its_fix`<br>
**Browsers:** all four, every night

| # | Step | Expect |
|---|---|---|
| 1 | Setup: the medium sample with dup-a, dup-b, dup-c and dup-d in ~/.claude/skills and ~/.cursor/skills | — |
| 2 | Open the Overview | The first card under Needs attention says "Skill list in Claude Code" and "Set to 1.1% fits them: about" |
| 3 | Press **Set to 1.1%** on that card | The card shows **In preview** |

</details>
<details>
<summary>O4. Four copy cards fold into one row that opens and closes</summary>

**Why:** many cards of one kind would push every other problem off the screen<br>
**Test:** `test_worst_first.py::test_many_copy_cards_fold_into_one_row`<br>
**Browsers:** all four, every night

| # | Step | Expect |
|---|---|---|
| 1 | Setup: the medium sample with dup-a, dup-b, dup-c and dup-d in ~/.claude/skills and ~/.cursor/skills | — |
| 2 | Open the Overview | A row says "4 skills load more than once"; its cards are hidden |
| 3 | Press **Show** on the row | 4 cards show, each with **Keep one…**; none of the buttons inside is a primary button |
| 4 | Press **Hide** | The cards are hidden |

</details>
<details>
<summary>O5. The unreadable file card names its project and offers Copy path</summary>

**Why:** the person would not know which file is broken or where to find it<br>
**Test:** `test_worst_first.py::test_the_unreadable_file_card_names_its_project_and_copies_its_path`<br>
**Browsers:** all four, every night

| # | Step | Expect |
|---|---|---|
| 1 | Setup: the medium sample with dup-a, dup-b, dup-c and dup-d in ~/.claude/skills and ~/.cursor/skills | — |
| 2 | Open the Overview | The "Could not read mcp.json" card says "In project website" and has a **Copy path** button |

</details>

</details>

<details>
<summary><b>Copies of a skill</b> · 4</summary>

<details>
<summary>O6. A copies card offers Keep one only where a copy can be kept</summary>

**Why:** A person would be offered to keep one copy where that would remove a plugin's copy they still need.<br>
**Test:** `test_context_counts.py::test_the_copies_card_of_a_skill_a_plugin_also_has_says_keep_one_only_where_it_can`<br>
**Browsers:** all four, every night

| # | Step | Expect |
|---|---|---|
| 1 | Setup: brandkit turned off in the user's Claude Code settings; brainstorming and dup-a to dup-d copied into Claude Code's and Cursor's skill folders; open the Overview | — |
| 2 | Press **Show** on the "load more than once" card | The brainstorming card says "Two copies load in Claude Code and Cursor."; it does not say "keep one"; it has no **Keep one…** button |
| 3 | Press **Keep one…** on the dup-a card | Details show the list **Copies in Cursor** with 2 copies |

</details>
<details>
<summary>O7. Keep one… opens the skill with both copies named</summary>

**Why:** the person would not see which copies load or where they are<br>
**Test:** `test_numbers.py::test_keep_one_lands_on_the_skill_with_its_copies_named`<br>
**Browsers:** all four, every night

| # | Step | Expect |
|---|---|---|
| 1 | Setup: the medium sample with dup-skill in ~/.claude/skills and ~/.cursor/skills | — |
| 2 | Open the Overview | The dup-skill card says "Two copies" |
| 3 | Press **Keep one…** on that card | Details mention dup-skill; the dup-skill row is on screen; **Copies in Cursor** has 2 items, naming ~/.claude/skills and ~/.cursor/skills |

</details>
<details>
<summary>O8. Keeping one copy goes through preview, Apply and Undo, and Undo restores it byte for byte</summary>

**Why:** removing a copy could take a skill from another client, or Undo could not bring the folder back<br>
**Test:** `test_numbers.py::test_keep_one_copy_goes_through_preview_apply_and_undo`<br>
**Browsers:** all four, every night

| # | Step | Expect |
|---|---|---|
| 1 | Setup: the medium sample with dup-skill in ~/.claude/skills and ~/.cursor/skills | — |
| 2 | Open the Overview; press **Keep one…** on the dup-skill card | The card says "Two copies"; the ~/.cursor/skills copy in **Copies in Cursor** has no button |
| 3 | Press **Keep this one…** on the ~/.claude/skills copy | Both dup-skill folders are still on disk |
| 4 | Press **Apply** in the tray | **Undo** shows; the change is recorded as verified; the ~/.claude/skills copy is still there; the ~/.cursor/skills copy is gone |
| 5 | Press **Undo** | The change is recorded as undone; both SKILL.md files are byte for byte as before; the restored folder holds only SKILL.md |

</details>
<details>
<summary>O9. The Library row counts the same copies the Overview card counts</summary>

**Why:** two pages would give different numbers for the same skill<br>
**Test:** `test_numbers.py::test_the_library_counts_the_copies_the_overview_counts`<br>
**Browsers:** all four, every night

| # | Step | Expect |
|---|---|---|
| 1 | Setup: the medium sample with dup-skill in ~/.claude/skills and ~/.cursor/skills | — |
| 2 | Open the Overview; press **Keep one…** on the dup-skill card | The card says "Two copies"; the dup-skill row in the Library says "Cursor loads it twice" |

</details>

</details>

<details>
<summary><b>Opening the page</b> · 1</summary>

<details>
<summary>O10. The page opens on the sample with all three clients</summary>

**Why:** the page would not open, or would not show the clients<br>
**Test:** `test_flows.py::test_the_page_opens_on_the_sample`<br>
**Browsers:** all four, every night

| # | Step | Expect |
|---|---|---|
| 1 | Open the page | The title is "Overview · Kitden"; Claude Code, Codex and Cursor are shown; the server says it runs the demo |

</details>

</details>

<details>
<summary><b>No test yet</b> · 4</summary>

- **Can improve**: the "servers can move" card and **Open in Gateway**
- **Connect** on a card for a client the gateway does not reach
- **Show N notes (nothing to fix)**
- **Your setup** map: pointing at a card shows it there

</details>

## Catalog and sources

5 cases with a test.

<details>
<summary><b>Add from a catalog</b> · 3</summary>

<details>
<summary>S1. A plugin added from this computer is on after Apply and gone after Undo</summary>

**Why:** A person could not add a marketplace plugin to Claude Code, or Undo would leave it on.<br>
**Test:** `test_plugins.py::test_a_plugin_added_from_this_computer_is_on_after_apply_and_gone_after_undo`<br>
**Browsers:** all four, every night

| # | Step | Expect |
|---|---|---|
| 1 | Check Claude Code's settings | db-tools@demo-market is not in enabledPlugins |
| 2 | Open **Library**, click **Add plugins, skills or servers from the catalogs**, **On this computer**, then the db-tools plugin | db-tools shows "In preview" |
| 3 | Click **Apply** | **Undo** shows; db-tools@demo-market is on in settings |
| 4 | Click **Undo** | The change is recorded as undone; db-tools@demo-market is not in settings |

</details>
<details>
<summary>S2. Read more shows a long description once and folds it again</summary>

**Why:** A long description would show twice or could not be read in full.<br>
**Test:** `test_catalog_skill.py::test_read_more_shows_a_long_description_once`<br>
**Browsers:** all four, every night

| # | Step | Expect |
|---|---|---|
| 1 | Open **Library**, click **Add plugins, skills or servers from the catalogs**, search **Search catalogs** for "mcp" | — |
| 2 | Click the result **mcp-builder anthropics/skills 137.3K installs** | In **Item details** the description ends with "…" |
| 3 | Click **Read more** | The description shows once and ends with "(MCP SDK)." |
| 4 | Click **Read more** again | The description ends with "…" again |

</details>
<details>
<summary>S3. A skill from the catalog is added to Claude Code and removed</summary>

**Why:** A person could not add a catalog skill to Claude Code, or remove it again.<br>
**Test:** `test_catalog_skill.py::test_a_skill_from_the_catalog_is_added_to_claude_code_and_removed`<br>
**Browsers:** all four, every night

| # | Step | Expect |
|---|---|---|
| 1 | Check Claude Code's skills folder | mcp-builder's SKILL.md does not exist |
| 2 | Open **Library**, **Add plugins, skills or servers from the catalogs**, search "mcp", open **mcp-builder anthropics/skills 137.3K installs** | — |
| 3 | Under **Add to** click **Claude Code** | The **Claude Code** box is checked |
| 4 | Click **Preview** | The tray says "Add mcp-builder to Claude Code"; the file does not exist yet |
| 5 | Click **Apply** | **Undo** shows; mcp-builder's SKILL.md appears and starts with "name: mcp-builder" front matter |
| 6 | Close the panel, show the Library as **List**, open the mcp-builder row's Details, click **Remove from Claude Code…** | The tray says "Remove mcp-builder from Claude Code" |
| 7 | Click **Apply** | mcp-builder's folder is gone; its row is gone from the list |

</details>

</details>

<details>
<summary><b>Search a catalog</b> · 1</summary>

<details>
<summary>S4. Search shows more results on request and opens a found item's details</summary>

**Why:** A person could not page through many search results or open the one they want.<br>
**Test:** `test_catalog_search.py::test_search_shows_more_and_opens_an_items_details`<br>
**Browsers:** all four, every night

| # | Step | Expect |
|---|---|---|
| 1 | Open **Gateway** and click **+ Add servers** | The heading "Add an MCP server" shows |
| 2 | Search **Search catalogs** for "weather" | The status says "Showing 60 of 65 results"; 60 weather- results show |
| 3 | Click **Show 5 more** | 65 results show; **Show 5 more** is gone |
| 4 | Click **weather-65 example** | **Item details** show the heading "weather-65", "Weather forecasts, sample server 65." and a **Preview** button |

</details>

</details>

<details>
<summary><b>Add a source</b> · 1</summary>

<details>
<summary>S5. An added GitHub source is listed, searched at once and kept</summary>

**Why:** A person's own GitHub source would not be searched or would be lost after a restart.<br>
**Test:** `test_add_source.py::test_an_added_github_source_is_listed_and_kept`<br>
**Browsers:** all four, every night

| # | Step | Expect |
|---|---|---|
| 1 | Open **Library**, click **Add plugins, skills or servers from the catalogs**, then **Sources** | — |
| 2 | Type "anthropics/skills" in **GitHub source** and click **Add source** | The source **anthropics/skills** is pressed; the status says "1 results"; **mcp-builder anthropics/skills** shows |
| 3 | Read Kitden's sources file | It lists anthropics/claude-plugins-official and anthropics/skills |

</details>

</details>

## Context

1 cases with a test · 0 with no test yet.

<details>
<summary><b>Groups and plugins</b> · 7</summary>

<details>
<summary>C66. A group header opens and closes its group with the mouse and the keyboard</summary>

**Why:** A person could not fold a group, or a keyboard user could not reach the plugin's switch.<br>
**Test:** `test_context_groups.py::test_a_header_opens_its_group_with_the_mouse_and_the_keyboard`<br>
**Browsers:** all four, every night; in WebKit the test presses Option+Tab instead of Tab, as Safari does

| # | Step | Expect |
|---|---|---|
| 1 | Open Context on Claude Code | There are 3 groups; the superpowers group is open; the planning pill shows |
| 2 | Click the superpowers group header | The group is closed; planning is hidden |
| 3 | Put focus on the group's toggle and press Enter | The group is open; planning shows |
| 4 | Press Space | The group is closed |
| 5 | Press Tab | Focus is on the superpowers name, whose label starts "superpowers: " |
| 6 | Press Tab | Focus is on **Turn off superpowers** |

</details>

</details>

## By hand

No runner can do these: they need a signed-in client. Do each on a test project: a throwaway
folder, never your own project. Open it once in the client first, so that it shows in the page's
project list. For Cursor, use the Cursor IDE: it names the project to the gateway, and Cursor's
command line does not (checked 2026-10-21). H1 and H5 stay by hand for good: Cursor needs its
window and an account, which no runner has (checked 2026-11-14). The others wait for a planned
nightly run with a signed-in client. Which cases a release needs:
[Check before a release](development.md#check-before-a-release).

### H1. A tool turned off, in Cursor

**Why:** a tool turned off for a project must be gone in Cursor's next chat there.<br>
**Needs:** the Cursor IDE, signed in; the test project; a server with a few tools.

| # | Step | Expect |
|---|---|---|
| 1 | On the Gateway, move the server into the gateway. **Apply** | The server is in the gateway |
| 2 | In the server's Details, turn one tool off for the test project. **Apply** | The tool shows off for that project |
| 3 | In the Cursor IDE, open the test project, start a new chat and ask which tools it has from that server | The turned-off tool is not there; the others are |
| 4 | Undo the switch and the move from **Changes** | The server is direct again |

