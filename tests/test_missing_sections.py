"""Regression tests for sections that went missing from the output, one per
root cause, plus the independent completeness check. Placeholder content only."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest
import yaml

from pdf_cleaner.cli import main as cli_main
from pdf_cleaner.llm import TableStructurer
from pdf_cleaner.pipeline import process_pdf
from pdf_cleaner.profile import load_profile
from pdfgen import LEADING, Doc

BASE = Path(__file__).parent / "synthetic_profile.yaml"
ROOT = Path(__file__).resolve().parent.parent

# The lenient running-header pattern that matched section headings before the fix.
OLD_LENIENT_HEADER = r"^\d+[A-Za-z]?(?:-[\w.()]*)+\s+\S.*$"
FILLER = [
    "Placeholder text for testing only. It has no legal meaning at all and it fills",
    "a justified line so that the next placeholder line continues the same para-",
    "graph of placeholder text that ends here.",
]


def profile_with(tmp_path: Path, name: str = "p.yaml", **changes):
    raw = yaml.safe_load(BASE.read_text())
    for key, value in changes.items():
        cur = raw
        parts = key.split("__")
        for k in parts[:-1]:
            cur = cur.setdefault(k, {})
        cur[parts[-1]] = value
    path = tmp_path / name
    path.write_text(yaml.safe_dump(raw, allow_unicode=True))
    return load_profile(path), path


def run(pdf: Path, prof, tmp_path: Path):
    s = TableStructurer("claude-haiku-5-5", tmp_path / "cache", enabled=False, dry_run=False, batch=False)
    return process_pdf(pdf, prof, s)


# ---------------------------------------------------------------------------
# Cause A: a section heading at the top of a page matched a running-header
# pattern and was removed with the header (s. 80-8 and others).


def test_section_heading_in_header_zone_is_kept(tmp_path):
    prof, _ = profile_with(tmp_path, header__patterns=[OLD_LENIENT_HEADER], header__max_words=10)
    pdf = tmp_path / "a.pdf"
    d = Doc(pdf, header="999-1 Placeholder Chapter")
    d.heading_line("999-1. Placeholder First.")
    d.paragraph(FILLER)
    d.new_page()
    d.header = "999-2 Placeholder Chapter"
    d.y = 58  # the first body line sits inside the 60pt header zone
    d.heading_line("999-2. Placeholder Second.", "Placeholder text of the second section.")
    d.paragraph(FILLER)
    d.save()
    res = run(pdf, prof, tmp_path)
    text = res.doc.text
    assert "### 999-2. Placeholder Second." in text
    assert "Placeholder text of the second section." in text.split("### 999-2. Placeholder Second.")[1]
    assert "999-2 Placeholder Chapter" not in text  # the real running header is still removed
    assert any("looks like content" in w for w in res.manifest["warnings"])


def test_long_row_in_header_zone_is_kept(tmp_path):
    prof, _ = profile_with(tmp_path, header__patterns=[OLD_LENIENT_HEADER], header__max_words=10)
    pdf = tmp_path / "a2.pdf"
    d = Doc(pdf, header="999-1 Placeholder Chapter")
    d.heading_line("999-1. Placeholder First.")
    d.paragraph(FILLER)
    d.new_page()
    d.y = 58
    d.line("999-3 placeholder words that continue a sentence from the previous page here", justify=False)
    d.paragraph(FILLER)
    d.save()
    text = run(pdf, prof, tmp_path).doc.text
    assert "999-3 placeholder words that continue a sentence from the previous page here" in text


def test_chapter_heading_below_running_header_is_kept(tmp_path):
    prof, _ = profile_with(tmp_path, header__patterns=[OLD_LENIENT_HEADER], header__max_words=10)
    pdf = tmp_path / "a3.pdf"
    d = Doc(pdf, header="999-1 Placeholder Chapter", header_size=10)
    d.y = 47  # within the two-line header distance of the running header
    d.line("CHAPTER 999", bold=True)
    d.gap()
    d.heading_line("999-1. Placeholder First.")
    d.paragraph(FILLER)
    d.save()
    text = run(pdf, prof, tmp_path).doc.text
    assert text.lstrip().startswith("# CHAPTER 999")


def test_code_and_charter_header_patterns_never_match_section_headings():
    for name in ("code", "charter"):
        pats = [re.compile(p) for p in yaml.safe_load((ROOT / "pdf_cleaner" / "profiles" / f"{name}.yaml").read_text())["header"]["patterns"]]
        hit = lambda t: any(p.match(t) for p in pats)
        for heading in ("999-9. Placeholder Title.", "999-9.5. Placeholder Title.", "999-99. Placeholder Title. Placeholder text"):
            assert not hit(heading), (name, heading)
        for body in ("placeholder text set forth in s. 999-9", "placeholder text as defined in s. 999-9."):
            assert not hit(body), (name, body)
        for header in ("999-9- Placeholder Chapter", "Placeholder Chapter 999-9", "999-(HISTORY) Placeholder Chapter", "999--Placeholder Chapter"):
            assert hit(header), (name, header)


# ---------------------------------------------------------------------------
# Cause E: a section heading without a period after its number ("99-99 Title.")
# was not recognized; a bold running header of the same shape must still go.


def test_section_heading_without_period_after_number(tmp_path):
    prof, _ = profile_with(
        tmp_path,
        headings__section__first_word=r"^\d+(?:-\d+)+\.?$",
        header__patterns=[OLD_LENIENT_HEADER],
        header__max_words=10,
    )
    pdf = tmp_path / "e.pdf"
    d = Doc(pdf, header="999-4 Placeholder Chapter", header_bold=True)
    d.heading_line("999-3. Placeholder Third.")
    d.paragraph(FILLER)
    d.gap()
    d.heading_line("999-4 Placeholder Fourth.", "Placeholder text of the fourth section.")
    d.paragraph(FILLER)
    d.save()
    lines = run(pdf, prof, tmp_path).doc.text.splitlines()
    assert "### 999-4 Placeholder Fourth." in lines
    assert "999-4 Placeholder Chapter" not in "\n".join(lines)


def test_period_less_heading_at_top_of_page_is_not_taken_for_header(tmp_path):
    prof, _ = profile_with(
        tmp_path,
        headings__section__first_word=r"^\d+(?:-\d+)+\.?$",
        header__patterns=[OLD_LENIENT_HEADER],
        header__max_words=10,
    )
    pdf = tmp_path / "e2.pdf"
    d = Doc(pdf, header="999-4 Placeholder Chapter", header_bold=True)
    d.heading_line("999-3. Placeholder Third.")
    d.paragraph(FILLER)
    d.new_page()
    d.y = 58  # inside the header zone, right below the bold running header
    d.heading_line("999-5 Placeholder Fifth.")
    d.paragraph(FILLER)
    d.save()
    lines = run(pdf, prof, tmp_path).doc.text.splitlines()
    assert "### 999-5 Placeholder Fifth." in lines
    assert "999-4 Placeholder Chapter" not in "\n".join(lines)


# Cause F: a section number misprinted with periods for dashes ("99.99.9.").


def test_dotted_misprint_of_section_number(tmp_path):
    from pdf_cleaner.completeness import norm_id

    prof, _ = profile_with(
        tmp_path,
        headings__section__first_word=r"^(?:\d+(?:-\d+)+(?:\.\d+)?|\d{2,3}\.\d+\.\d+)\.?$",
    )
    pdf = tmp_path / "f.pdf"
    d = Doc(pdf)
    d.heading_line("999-1. Placeholder First.")
    d.paragraph(FILLER)
    d.gap()
    d.heading_line("999.74.5. Placeholder Dotted.", "Placeholder text of the dotted section.")
    d.paragraph(FILLER)
    d.gap()
    d.heading_line("2.5. PLACEHOLDER SUBSECTION.", "Placeholder text that is not a section.")
    d.save()
    res = run(pdf, prof, tmp_path)
    lines = res.doc.text.splitlines()
    assert "### 999.74.5. Placeholder Dotted." in lines
    assert not any(l.startswith("### 2.5.") for l in lines)
    assert norm_id("999.74.5") == "999-74.5" and norm_id("80-6.2") == "80-6.2"


# ---------------------------------------------------------------------------
# Cause B: a heading line at the bottom of a page was joined with the first
# line of the next page and stopped being a heading (Salary pay ranges).


def test_heading_at_page_bottom_is_not_merged_with_next_page(tmp_path):
    prof, _ = profile_with(tmp_path, headings__bold_lines=[{"level": 3, "line": r"^Placeholder Range \S+$"}])
    pdf = tmp_path / "b.pdf"
    d = Doc(pdf)
    d.heading_line("999-1. Placeholder First.")
    d.paragraph(FILLER)
    d.y = 700
    d.line("Placeholder Range 9XX", bold=True)
    d.new_page()
    d.line("Placeholder Official Rate", bold=True)
    d.line("PLACEHOLDER TITLE ONE")
    d.save()
    lines = run(pdf, prof, tmp_path).doc.text.splitlines()
    assert "### Placeholder Range 9XX" in lines


def test_heading_wrapped_with_hyphen_stays_one_heading(tmp_path):
    prof, _ = profile_with(tmp_path, headings__bold_lines=[{"level": 2, "line": r"^PLACEHOLDER SECTION \d+:.*$"}])
    pdf = tmp_path / "b2.pdf"
    d = Doc(pdf)
    d.line("The placeholder text mentions the PLACEHOLDER word once.")
    d.gap()
    d.line("PLACEHOLDER SECTION 9: PLACEHOLDER WORDS AND PLACE-", bold=True)
    d.line("HOLDER TEXT", bold=True)
    d.gap()
    d.line("Placeholder body text of the section.")
    d.save()
    lines = run(pdf, prof, tmp_path).doc.text.splitlines()
    assert "## PLACEHOLDER SECTION 9: PLACEHOLDER WORDS AND PLACEHOLDER TEXT" in lines


# ---------------------------------------------------------------------------
# Cause C: a heading set in regular weight was not recognized because the
# rule required bold (Salary pay ranges, Positions divisions).


def test_regular_weight_heading_with_require_bold_false(tmp_path):
    prof, _ = profile_with(
        tmp_path,
        headings__bold_lines=[
            {"level": 2, "line": r"^[A-Z][A-Z &]+$"},
            {"level": 3, "line": r"^[A-Z][A-Z &]{6,}$", "require_bold": False, "not_after": r"^\.\."},
        ],
    )
    pdf = tmp_path / "c.pdf"
    d = Doc(pdf)
    d.line("..Placeholder Field")
    d.gap()
    d.line("PLACEHOLDER VALUE")
    d.gap()
    d.line("PLACEHOLDER DEPARTMENT", bold=True)
    d.gap()
    d.line("PLACEHOLDER UNIT DIVISION")
    d.gap()
    d.line("Placeholder Position Title .......... 1")
    d.save()
    lines = run(pdf, prof, tmp_path).doc.text.splitlines()
    assert "## PLACEHOLDER DEPARTMENT" in lines
    assert "### PLACEHOLDER UNIT DIVISION" in lines
    assert "PLACEHOLDER VALUE" in lines  # follows a metadata field, so not a heading


# ---------------------------------------------------------------------------
# Cause D: a two-line editorial note ("[Pages ... are" / "blank]") was
# absorbed into a chapter table of contents.


def test_toc_stops_at_editorial_note(tmp_path):
    prof, _ = profile_with(tmp_path, toc={"start_line": "^TABLE$", "entry": r"^\d+(?:-\d+)+(?:\s|$)"})
    pdf = tmp_path / "d.pdf"
    d = Doc(pdf)
    d.line("CHAPTER 999", bold=True)
    d.gap()
    d.line("TABLE")
    d.line("999-1 Placeholder Entry One")
    d.line("999-3 Placeholder Entry Three")
    d.gap()
    d.line("[Pages 9 to 10 are")
    d.line("blank]")
    d.gap()
    d.heading_line("999-1. Placeholder First.")
    d.paragraph(FILLER)
    d.save()
    text = run(pdf, prof, tmp_path).doc.text
    toc = re.search(r"^\[TABLE toc-ch999:.*?^\[/TABLE\]$", text, re.M | re.S).group(0)
    assert "Placeholder Entry Three" in toc and "Pages" not in toc
    after_toc = text.split("[/TABLE]", 1)[1]
    assert "[Pages 9 to 10 are" in after_toc and "blank]" in after_toc


# ---------------------------------------------------------------------------
# The independent completeness check finds what the cleaner misses.


@pytest.mark.skipif(shutil.which("pdftotext") is None, reason="needs pdftotext")
def test_completeness_check_reports_missing_section_and_warns(tmp_path, capsys):
    _, prof_path = profile_with(
        tmp_path,
        inventory={"section_lines": [{"pattern": r"^(\d{1,3}(?:-\d+)+)\s?\.\s+[A-Z]", "match": "id"}]},
    )
    src = tmp_path / "in"
    src.mkdir()
    pdf = src / "placeholder doc.pdf"
    d = Doc(pdf)
    d.heading_line("999-1. Placeholder First.")
    # Unjustified lines: pdftotext reads widely spaced justified test lines word by word.
    d.line("Placeholder text that cites another placeholder provision as provided in s.")
    d.line("999-7. Placeholder text continues after the citation and is not a heading.")
    d.gap()
    # A heading set in regular weight: the cleaner (which needs bold) misses it.
    d.line("999-2. Placeholder Second.")
    d.paragraph(FILLER)
    d.gap()
    d.heading_line("999-3. Placeholder Third.")
    d.paragraph(FILLER)
    d.save()
    out = tmp_path / "out"
    rc = cli_main([str(src), "--out", str(out), "--no-llm", "--profile", str(prof_path), "--date", "2000-01-02"])
    assert rc == 3
    assert "MISSING" in capsys.readouterr().err
    m = json.loads((out / "placeholder doc_manifest_2000-01-02.json").read_text())
    c = m["completeness"]
    assert [x["key"] for x in c["missing_sections"]] == ["999-2"]
    assert c["cross_references_skipped"] == 1  # "999-7." after "in s." is a citation
    assert (out / "placeholder doc_removed_lines_2000-01-02.txt").exists()
    report = (out / "extraction_report.md").read_text()
    assert "Section completeness" in report and "999-2" in report


def test_coverage_check_flags_dropped_text_but_not_split_words():
    from pdf_cleaner.completeness import page_coverage

    raw = ["Placeholder alpha beta gamma delta. A p ril placeholder text. " + " ".join(f"word{i}" for i in range(40))]
    page_map = [{"page": 1, "start": 0, "end": 10_000}]
    full = "Placeholder alpha beta gamma delta. April placeholder text. " + " ".join(f"word{i}" for i in range(40))
    assert page_coverage(raw, full, page_map, {})[0]["coverage"] == 1.0  # "A p ril" is "April"
    dropped = "Placeholder alpha. April placeholder text."  # 43 of 49 words missing
    res = page_coverage(raw, dropped, page_map, {})[0]
    assert res["coverage"] < 0.98 and "word7" in res["missing_sample"] or res["coverage"] < 0.2
