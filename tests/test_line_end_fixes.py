"""Regression tests for extraction mistakes found by the drafting sweep: hyphens
at line ends, section titles that end in a number, bracketed notes, tables of
contents in two columns, and words broken across table caption rows.
Placeholder content only."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import yaml

from pdf_cleaner.assemble import Para, SectionRule, Stats, classify, join_hyphen, repair_table_hyphens, starts_new
from pdf_cleaner.layout import Line, Word, find_gutters
from pdf_cleaner.llm import TableStructurer
from pdf_cleaner.pipeline import process_pdf
from pdf_cleaner.profile import load_profile
from pdf_cleaner.tables import Table, clean_cell, grid_to_table
from pdfgen import Doc

BASE = Path(__file__).parent / "synthetic_profile.yaml"


def _join(left: str, right: str, vocab: Counter) -> str:
    return join_hyphen(left, right, vocab, Stats())[0]


# ---------------------------------------------------------------------------
# Hyphens at a line end when the rest of the document gives no evidence


def test_compound_of_two_known_words_keeps_its_hyphen():
    vocab = Counter({"placeholder": 5, "item": 4, "law": 3, "in": 9, "and": 9})
    assert _join("placeholder-", "item", vocab) == "placeholder-item"
    # Part of a longer compound: "mother-" + "in-law" style.
    assert _join("placeholder-", "in-law", vocab) == "placeholder-in-law"
    assert _join("up-to-", "item", vocab) == "up-to-item"


def test_broken_word_is_joined_even_after_a_prefix():
    vocab = Counter({"placeholder": 5, "existing": 3})
    # "sented" and "sions" are not words of the document: the word was broken.
    assert _join("pre-", "sented", vocab) == "presented"
    assert _join("provi-", "sions", vocab) == "provisions"
    assert _join("ex-", "penditures", vocab) == "expenditures"
    # A prefix before a word the document uses keeps its hyphen.
    assert _join("pre-", "existing", vocab) == "pre-existing"
    # A prefix that is a word itself always keeps it, even before a rare word.
    assert _join("first-", "placeholderword", vocab) == "first-placeholderword"


def test_suspended_hyphen_before_and_is_kept_apart():
    vocab = Counter({"placeholder": 5})
    text, merged = join_hyphen("placeholder-", "and", vocab, Stats())
    assert (text, merged) == ("placeholder- and", False)


def test_document_evidence_still_wins():
    vocab = Counter({"placeholder": 5, "item": 4, "placeholderitem": 2})
    assert _join("placeholder-", "item", vocab) == "placeholderitem"


# ---------------------------------------------------------------------------
# Table cells


def test_table_cell_hyphen_repaired_with_document_vocabulary():
    assert clean_cell("Place-\n holder  text")[0] == "Place-\nholder text"
    t = Table(id="t", title="", header=["", ""], rows=[["999-1", "Placeholder Require-\nments"]], page=1)
    repair_table_hyphens([t], Counter({"requirements": 2}), Stats())
    assert t.rows[0][1] == "Placeholder Requirements"
    # Without dehyphenation the line break becomes a space, as in body text.
    t = Table(id="t", title="", header=["", ""], rows=[["999-1", "Placeholder Require-\nments"]], page=1)
    repair_table_hyphens([t], Counter(), Stats(), dehyphenate=False)
    assert t.rows[0][1] == "Placeholder Require- ments"


def test_word_broken_across_caption_rows_stays_one_row():
    grid = [
        ["Placeholder caption that ends in a broken word like accord-", None],
        ["ance with the table below.", None],
        ["Placeholder", "Value"],
        ["Placeholder row", "9"],
    ]
    t = grid_to_table(grid, table_id="", page=1, bbox=(0, 0, 1, 1))
    repair_table_hyphens([t], Counter({"accordance": 2}), Stats())
    assert t.title == "Placeholder caption that ends in a broken word like accordance with the table below."
    assert t.notes == []


# ---------------------------------------------------------------------------
# Section titles that end in a number


def _heading(words):
    prof = load_profile(BASE)
    els = classify([Para(words, 1, [1])], prof, [], Stats())
    return [e.text for e in els if e.kind == "heading"], [e.text for e in els if e.kind == "text"]


def test_section_title_ending_in_a_number_after_under():
    b = lambda *ws: [(w, True) for w in ws]
    heads, body = _heading(b("999-1.", "Placeholder", "Rule", "for", "Persons", "Under", "18.") + [("Placeholder", False), ("text.", False)])
    assert heads == ["999-1. Placeholder Rule for Persons Under 18."]
    assert body == ["Placeholder text."]
    heads, _ = _heading(b("999-2.", "Placeholder", "Rule", "Prior", "to", "January", "1,", "2000.") + [("Text.", False)])
    assert heads == ["999-2. Placeholder Rule Prior to January 1, 2000."]


def test_subsection_marker_after_a_title_is_still_cut():
    heads, body = _heading([("999-3.", True), ("Placeholder", True), ("Rule", True), ("1.", True), ("Placeholder", False), ("text.", False)])
    assert heads == ["999-3. Placeholder Rule"]
    assert body == ["1. Placeholder text."]


# ---------------------------------------------------------------------------
# A bracketed note that wraps onto a line starting with a section number


def _line(texts, bold_first=False, top=100.0):
    words, x = [], 72.0
    for i, t in enumerate(texts):
        w = 6.0 * len(t)
        words.append(Word(t, x, x + w, top, top + 10, 10, bold_first and i == 0))
        x += w + 3
    l = Line(words, 1, zone=0)
    l.zone_left, l.zone_right = 72, 540
    return l


def test_bracketed_note_is_not_a_section_heading():
    rule = SectionRule({"first_word": r"^\d+(?:-\d+)+\.?$"})
    prev = _line(["Placeholder", "text", "that", "refers", "to", "s.", "999-1,", "[s."])
    cur = _line(["999-1", "will", "be", "effective", "1/1/2000]"], bold_first=True, top=112)
    assert not starts_new(prev, cur, rule)
    plain = _line(["Placeholder", "text", "that", "ends", "here."])
    assert starts_new(plain, cur, rule)


# ---------------------------------------------------------------------------
# Two-column tables of contents


def _words(*cells, top):
    return [Word(t, x0, x0 + 5.0 * len(t), top, top + 10, 10, False) for t, x0 in cells]


def test_gutter_is_between_columns_not_after_the_numbers():
    rows = []
    top = 100.0
    for i in range(8):  # both columns
        rows.append(_words((f"999-{i}", 72), ("Placeholder", 133), ("Entry", 195), (f"999-{100 + i}", 324), ("Placeholder", 385), ("Entry", 447), top=top))
        top += 12
    for i in range(10):  # right column only
        rows.append(_words((f"999-{200 + i}", 324), ("Placeholder", 385), ("Item", 447), top=top))
        top += 12
    gutters = find_gutters(rows, 0.0, 612.0, 612.0, min_side_chars=10)
    assert len(gutters) == 1 and 230 < gutters[0] < 324


def test_toc_with_bold_group_labels_and_mixed_case_title(tmp_path):
    raw = yaml.safe_load(BASE.read_text())
    raw["toc"] = {"start_line": "^(?:TABLE|Table)$", "entry": r"^\d+(?:-\d+)+(?:\s|$)"}
    path = tmp_path / "p.yaml"
    path.write_text(yaml.safe_dump(raw))
    pdf = tmp_path / "toc.pdf"
    d = Doc(pdf)
    d.line("CHAPTER 999", bold=True)
    d.gap()
    d.line("Table", indent=90)
    d.gap()
    d.line("PLACEHOLDER GROUP", bold=True, indent=80)
    d.gap()
    d.line("999-1    Placeholder Entry One")
    d.line("999-2    Placeholder Entry Two")
    d.gap()
    d.line("SECOND GROUP", bold=True, indent=80)
    d.gap()
    d.line("999-3    Placeholder Entry Three")
    d.gap()
    d.heading_line("999-1. Placeholder First.")
    d.paragraph(["Placeholder text for testing only. It has no legal meaning at all.", "Placeholder end."])
    d.save()
    s = TableStructurer("claude-haiku-5-5", tmp_path / "cache", enabled=False, dry_run=False, batch=False)
    text = process_pdf(pdf, load_profile(path), s).doc.text
    toc = re.search(r"^\[TABLE toc-ch999:.*?^\[/TABLE\]$", text, re.M | re.S).group(0)
    assert toc.startswith("[TABLE toc-ch999: Table]")
    assert "|  | PLACEHOLDER GROUP |" in toc
    assert "| 999-2 | Placeholder Entry Two |" in toc
    assert "|  | SECOND GROUP |" in toc


def test_decimal_subchapter_numbers_match_milwaukee_profiles():
    root = Path(__file__).resolve().parent.parent / "pdf_cleaner" / "profiles"
    for name in ("code.yaml", "charter.yaml"):
        raw = yaml.safe_load((root / name).read_text())
        assert re.match(raw["headings"]["subchapter"]["line"], "SUBCHAPTER 9.5")
        assert re.match(raw["toc"]["entry"], "SUBCHAPTER 9.5")
        assert re.match(raw["toc"]["start_line"], "Table")
