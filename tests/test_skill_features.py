"""Tests for features used by the ordinance-pdf-cleaner skill: the generic
starter profile ("Sec. 999-1." headings) and table review without an API.
Placeholder content only."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from pdf_cleaner.llm import TableStructurer
from pdf_cleaner.pipeline import process_pdf, write_outputs
from pdf_cleaner.profile import resolve_profile
from pdf_cleaner.table_review import cmd_apply
from pdfgen import Doc

FILLER = [
    "Placeholder text for testing only. It has no legal meaning at all and it fills",
    "a justified line so that the next placeholder line continues the same para-",
    "graph of placeholder text that ends here.",
]


@pytest.mark.skipif(shutil.which("pdftotext") is None, reason="needs pdftotext")
def test_generic_profile_sec_prefix_headings_and_ord_notes(tmp_path):
    pdf = tmp_path / "placeholder town code.pdf"
    d = Doc(pdf, header="PLACEHOLDER TOWN CODE")
    d.line("CHAPTER 999", bold=True)
    d.gap()
    d.heading_line("Sec. 999-1. Placeholder definitions.")
    d.paragraph(FILLER)
    d.line("(Ord. No. 00-0, § 1, 1-1-2000)")
    d.gap()
    d.heading_line("Sec. 999-2. Placeholder rules.", "Placeholder text of the second section.")
    d.paragraph(FILLER)
    d.line("(Ord. No. 00-1, § 2, 2-2-2001; Ord. No. 00-2, § 1, 3-3-2002)")
    d.save()
    prof = resolve_profile(pdf, "generic")
    res = process_pdf(pdf, prof, TableStructurer("claude-haiku-5-5", tmp_path / "c", enabled=False, dry_run=False, batch=False))
    lines = res.doc.text.splitlines()
    assert "# CHAPTER 999" in lines
    assert "### Sec. 999-1. Placeholder definitions." in lines
    assert "### Sec. 999-2. Placeholder rules." in lines
    assert "[HISTORY s. 999-1] (Ord. No. 00-0, § 1, 1-1-2000)" in lines
    assert any(l.startswith("[HISTORY s. 999-2] (Ord. No. 00-1") for l in lines)
    ids = [s["id"] for s in res.manifest["sections"]]
    assert ids == ["999-1", "999-2"]
    assert res.manifest["completeness"]["missing_sections"] == []
    assert res.manifest["checks"]["completeness"]["lost_chars"] == 0


def _review_fixture(tmp_path: Path) -> Path:
    block = "\n".join(
        [
            "[TABLE 999-9: Table 999-9 PLACEHOLDER RATES]",
            "|  |  |",
            "| --- | --- |",
            "| Item Rate | |",
            "| Placeholder A 1.00 | |",
            "[/TABLE]",
        ]
    )
    text = "### 999-1. Placeholder.\nPlaceholder text.\n\n" + block + "\n\n### 999-2. Placeholder after.\nMore text.\n"
    (tmp_path / "doc_cleaned.txt").write_text(text)
    after = text.index("### 999-2.")
    manifest = {
        "page_map": [{"page": 1, "start": 0, "end": len(text)}],
        "headings": [{"level": 3, "text": "999-1. Placeholder.", "offset": 0, "page": 1}, {"level": 3, "text": "999-2. Placeholder after.", "offset": after, "page": 1}],
        "sections": [{"id": "999-2", "offset": after}],
        "history_notes": [],
        "tables": [
            {
                "id": "999-9",
                "title": "Table 999-9 PLACEHOLDER RATES",
                "pages": [1],
                "offset": text.index("[TABLE"),
                "rows": 2,
                "column_headers": ["", ""],
                "method": "deterministic",
                "quality_issues": ["sparse_header"],
                "region_text": "Table 999-9 PLACEHOLDER RATES\nItem Rate\nPlaceholder A 1.00",
                "page_bboxes": [[1, [72, 80, 400, 160]]],
                "merged_into": None,
            }
        ],
    }
    path = tmp_path / "doc_manifest.json"
    path.write_text(json.dumps(manifest))
    return path


def test_table_review_accepts_faithful_rearrangement(tmp_path):
    man = _review_fixture(tmp_path)
    fixed = tmp_path / "fixed.md"
    fixed.write_text("| Item | Rate |\n| --- | --- |\n| Placeholder A | 1.00 |\n")
    assert cmd_apply(man, "999-9", fixed) == 0
    text = (tmp_path / "doc_cleaned.txt").read_text()
    assert "| Item | Rate |\n| --- | --- |\n| Placeholder A | 1.00 |" in text
    m = json.loads(man.read_text())
    assert m["tables"][0]["method"] == "reviewed" and m["tables"][0]["fidelity"] == "pass"
    # Offsets after the table moved with the new length.
    after = text.index("### 999-2.")
    assert m["headings"][1]["offset"] == after and m["sections"][0]["offset"] == after
    assert m["page_map"][0]["end"] == len(text)


def test_table_review_rejects_invented_or_dropped_content(tmp_path):
    man = _review_fixture(tmp_path)
    before = (tmp_path / "doc_cleaned.txt").read_text()
    bad = tmp_path / "bad.md"
    bad.write_text("| Item | Rate |\n| --- | --- |\n| Placeholder A | 1.50 |\n")  # 1.50 is not in the PDF
    assert cmd_apply(man, "999-9", bad) == 1
    dropped = tmp_path / "dropped.md"
    dropped.write_text("| Item | Rate |\n| --- | --- |\n| Placeholder A | |\n")  # 1.00 dropped
    assert cmd_apply(man, "999-9", dropped) == 1
    assert (tmp_path / "doc_cleaned.txt").read_text() == before
