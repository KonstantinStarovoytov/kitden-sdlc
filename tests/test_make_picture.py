"""The README pictures on disk say what scripts/make_picture.py says.

The script needs fontTools and Kitden's Inter, which the tests do not have, so nothing is drawn
here. `PICTURES` is a plain literal: it is read from the source and compared with what each
picture says of itself: its `<title>` and `<desc>` (the script writes them from the name, the
"when" and the steps' titles and lines), and how many of its cards are drawn as a model's and as
yours. A title, a line or who does a step changed in the script without drawing the pictures
again fails here. A changed mark, group label, note, color or layout does not: look at the
pictures after those. The README shows each picture with its own words as the `alt`.
"""

import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "scripts/make_picture.py"
THEMES = ("light", "dark")


def pictures() -> dict:
    for node in ast.parse(SOURCE.read_text()).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "PICTURES":
            return ast.literal_eval(node.value)
    raise AssertionError("scripts/make_picture.py has no PICTURES")


def words(picture: dict) -> str:
    """The steps as the script writes them into <desc>: 'Title: its lines; ...'."""
    return "; ".join(f"{s[3]}: {' '.join(s[4])}" for s in flat_steps(picture))


def flat_steps(picture: dict) -> list[tuple]:
    steps = [step for group in picture["groups"] for step in group["steps"]]
    return [s for step in steps for s in (step if isinstance(step, list) else [step])]


def said_of_itself(name: str, theme: str) -> tuple[str, str, str]:
    """A picture's file text, its title and its desc."""
    file = ROOT / "docs/images" / f"{name}-{theme}.svg"
    assert file.is_file(), f"{file.name} is missing: run scripts/make_picture.py"
    text = file.read_text()
    title = re.search(r'<title id="title">(.*?)</title>', text)
    desc = re.search(r'<desc id="desc">(.*?)</desc>', text, re.S)
    assert title and desc, f"{file.name} has no title or desc"
    return text, title.group(1), desc.group(1)


def test_the_rule_has_a_picture():
    rule = pictures()["rule"]
    assert [step[3] for step in rule["groups"][0]["steps"]] == [
        "Untrusted text", "A model reads it", "A bot writes", "You",
    ]


@pytest.mark.parametrize("name", sorted(pictures()))
@pytest.mark.parametrize("theme", THEMES)
def test_a_picture_draws_each_step_by_who_does_it(name, theme):
    """A model's card is dashed and yours is filled: the picture's claim about who can do what.
    The legend has one dashed box of its own."""
    text, _, _ = said_of_itself(name, theme)
    kinds = [step[1] for step in flat_steps(pictures()[name])]
    assert text.count('class="model"') == 1 + kinds.count("model")
    assert text.count('class="you"') == kinds.count("you")


@pytest.mark.parametrize("name", sorted(pictures()))
def test_the_readme_shows_a_picture_with_its_own_words(name):
    """Light and dark, each with the picture's title and steps as its alt."""
    readme = (ROOT / "README.md").read_text()
    for theme in THEMES:
        _, title, desc = said_of_itself(name, theme)
        alt = f"{title}. {desc}".replace('"', "&quot;")
        tag = f'src="docs/images/{name}-{theme}.svg#gh-{theme}-mode-only" width="720" alt="{alt}"'
        assert tag in readme, f"README.md does not show {name}-{theme}.svg with its own words"


@pytest.mark.parametrize("name", sorted(pictures()))
@pytest.mark.parametrize("theme", THEMES)
def test_a_picture_on_disk_says_what_the_script_says(name, theme):
    picture = pictures()[name]
    _, title, desc = said_of_itself(name, theme)
    assert title == f"{picture['name']}, {picture['when']}"
    assert desc == f"The steps in order, with who does each. {words(picture)}."
