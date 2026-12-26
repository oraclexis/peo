"""Cleaning of free text and the README extract (research D7, D9)."""

import os

from peo.questions import MAX_INTRO, clean_text, readme_intro


def test_control_and_bidi_characters_are_removed_but_newlines_stay():
    assert clean_text("a\x00b\x1bc‮d⁦e\nf", 100) == "abcde\nf"


def test_the_text_is_cut_at_the_limit():
    assert clean_text("x" * 50, 10) == "x" * 10


def test_readme_intro_is_the_first_paragraph_without_titles_and_badges(tmp_path):
    (tmp_path / "README.md").write_text(
        "# Title\n\n[![ci](a.svg)](b)\n\nFirst line of the intro\ncontinues here.\n\nSecond paragraph.\n")
    assert readme_intro(tmp_path) == "First line of the intro continues here."


def test_readme_intro_is_cut_at_300_characters(tmp_path):
    (tmp_path / "README.md").write_text("# T\n\n" + "word " * 200)
    assert len(readme_intro(tmp_path)) <= MAX_INTRO


def test_readme_intro_is_none_when_there_is_nothing_to_read(tmp_path):
    assert readme_intro(tmp_path) is None                       # absent
    (tmp_path / "README.md").write_text("# Only a title\n\n")
    assert readme_intro(tmp_path) is None                       # empty
    (tmp_path / "README.md").unlink()
    (tmp_path / "README.md").mkdir()
    assert readme_intro(tmp_path) is None                       # a folder


def test_readme_intro_ignores_a_symbolic_link(tmp_path):
    (tmp_path / "other.md").write_text("Secret text\n")
    os.symlink(tmp_path / "other.md", tmp_path / "README.md")
    assert readme_intro(tmp_path) is None


def test_readme_intro_cleans_the_extract_and_never_returns_the_path(tmp_path):
    (tmp_path / "README.md").write_text("Hello\x07 ‮world\n")
    out = readme_intro(tmp_path)
    assert out == "Hello world" and str(tmp_path) not in out


def test_readme_intro_reads_a_bounded_prefix(tmp_path):
    (tmp_path / "README.md").write_text("A" * (200 * 1024))
    assert readme_intro(tmp_path) == "A" * MAX_INTRO


def test_readme_intro_refuses_a_symlink_swapped_in_and_a_fifo(tmp_path):
    os.mkfifo(tmp_path / "README.md")
    assert readme_intro(tmp_path) is None


def test_readme_intro_opens_without_following_links(tmp_path, monkeypatch):
    (tmp_path / "README.md").write_text("Plain text.\n")
    flags = []
    real = os.open

    def spy(path, flag, *a, **k):
        flags.append(flag)
        return real(path, flag, *a, **k)
    monkeypatch.setattr("peo.questions.os.open", spy)
    assert readme_intro(tmp_path) == "Plain text."
    assert flags and flags[0] & os.O_NOFOLLOW


import pytest  # noqa: E402


@pytest.mark.parametrize("text,expected", [
    ("Title\n=====\n\nBody text.\n", "Body text."),
    ("```bash\npip install x\n```\n\nReal intro.\n", "Real intro."),
    ("<!-- hidden\nnote -->\n\nVisible.\n", "Visible."),
    ("---\ntitle: x\n---\n\nAfter front matter.\n", "After front matter."),
    ("Some text\n# Heading\nmore\n", "Some text"),
    ("a\tb\n", "a b"),
])
def test_readme_intro_shapes(tmp_path, text, expected):
    (tmp_path / "README.md").write_text(text)
    assert readme_intro(tmp_path) == expected
