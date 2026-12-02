"""The [SOURCE ...] line under each section heading (printed page numbers and
page revision dates read from the running footer) and the [NOTE] at the top of
the file. Placeholder content and placeholder dates only."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from pdf_cleaner.assemble import source_line
from pdf_cleaner.checks import content_of_output
from pdf_cleaner.compare import _body
from pdf_cleaner.llm import TableStructurer
from pdf_cleaner.pipeline import process_pdf
from pdf_cleaner.profile import load_profile
from pdfgen import Doc

BASE = Path(__file__).parent / "synthetic_profile.yaml"
FILLER = [
    "Placeholder text for testing only. It has no legal meaning at all and it fills",
    "a justified line so that the next placeholder line continues the same para-",
    "graph of placeholder text that ends here.",
]
DATES = {1: "1/1/2000", 2: "2/2/2002"}


def footer(page: int) -> str:
    # Printed page numbers start at 7, so they differ from PDF page numbers.
    return f"- {page + 6} - {DATES[page]}"


def profile(tmp_path: Path, enabled: bool):
    raw = yaml.safe_load(BASE.read_text())
    raw["footer"]["patterns"].append(r"^- \d+ - \d{1,2}/\d{1,2}/\d{4}$")
    if enabled:
        raw["source_line"] = {
            "enabled": True,
            "page_label": [r"^- (\d+) -"],
            "revised": [r"(\d{1,2}/\d{1,2}/\d{4})"],
        }
    path = tmp_path / ("on.yaml" if enabled else "off.yaml")
    path.write_text(yaml.safe_dump(raw))
    return load_profile(path)


def build(path: Path):
    d = Doc(path, footer=footer)
    d.line("CHAPTER 999", bold=True)
    d.gap()
    d.heading_line("999-1. Placeholder Alpha.")
    d.paragraph(FILLER)
    d.gap()
    d.heading_line("999-2. Placeholder Beta.")
    d.paragraph(FILLER)
    d.new_page()
    d.paragraph(FILLER)
    d.gap()
    d.heading_line("999-3. Placeholder Gamma.")
    d.paragraph(FILLER)
    d.save()


def run(pdf: Path, tmp_path: Path, enabled: bool):
    structurer = TableStructurer("claude-haiku-5-5", tmp_path / "cache", enabled=False, dry_run=False, batch=False)
    return process_pdf(pdf, profile(tmp_path, enabled), structurer)


def line_after(text: str, heading: str) -> str:
    lines = text.splitlines()
    return lines[lines.index(heading) + 1]


def test_source_line_under_each_section_heading(tmp_path):
    pdf = tmp_path / "doc.pdf"
    build(pdf)
    res = run(pdf, tmp_path, enabled=True)
    text = res.doc.text
    assert text.startswith("[NOTE] ")
    assert line_after(text, "### 999-1. Placeholder Alpha.") == "[SOURCE p. 7 | revised 1/1/2000]"
    assert line_after(text, "### 999-2. Placeholder Beta.") == "[SOURCE pp. 7-8 | revised 1/1/2000, 2/2/2002]"
    assert line_after(text, "### 999-3. Placeholder Gamma.") == "[SOURCE p. 8 | revised 2/2/2002]"
    # Only section headings get one; the chapter heading does not.
    assert not line_after(text, "# CHAPTER 999").startswith("[SOURCE")
    # The footer itself is still removed, and the added lines are not counted as content.
    assert not re.search(r"^- \d+ - ", text, re.M)
    assert res.manifest["checks"]["completeness"]["lost_chars"] == 0
    assert "[SOURCE" not in content_of_output(text) and "[NOTE]" not in content_of_output(text)
    sec = {s["id"]: s for s in res.manifest["sections"]}
    assert sec["999-2"]["printed_pages"] == ["7", "8"]
    assert sec["999-2"]["revised"] == ["1/1/2000", "2/2/2002"]
    assert [(e["page"], e["printed_page"], e["revised"]) for e in res.manifest["page_map"]] == [
        (1, "7", "1/1/2000"),
        (2, "8", "2/2/2002"),
    ]


def test_no_source_lines_without_profile_setting(tmp_path):
    pdf = tmp_path / "doc.pdf"
    build(pdf)
    text = run(pdf, tmp_path, enabled=False).doc.text
    assert "[SOURCE" not in text and "[NOTE]" not in text


def test_source_line_formats():
    info = {1: ("38", "1/1/2000"), 2: ("38a", "1/1/2000"), 3: ("39", None), 4: (None, None), 5: ("41", "2//2/2002")}
    assert source_line([1], info)[0] == "[SOURCE p. 38 | revised 1/1/2000]"
    assert source_line([1, 2, 3], info)[0] == "[SOURCE pp. 38, 38a, 39 | revised 1/1/2000]"
    assert source_line([4], info)[0] == "[SOURCE PDF p. 4]"
    assert source_line([3, 4], info)[0] == "[SOURCE p. 39; PDF p. 4]"
    assert source_line([4, 5], info)[0] == "[SOURCE p. 41; PDF p. 4 | revised 2//2/2002]"
    # Labels that skip a number are not a range.
    assert source_line([3, 5], info)[0] == "[SOURCE pp. 39, 41 | revised 2//2/2002]"


def test_compare_ignores_tool_lines():
    section = "### 999-1. Placeholder Alpha.\n[SOURCE p. 7 | revised 1/1/2000]\nPlaceholder text."
    assert _body(section) == "Placeholder text."
