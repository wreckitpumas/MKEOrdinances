# Extraction report

Table model step: off (--no-llm or no API key). Model setting: `claude-haiku-5-5`.

## Per-source counts

| Source | Pages | Sections | Tables | History notes (section / chapter) | Warnings | Lost chars |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-Positions-Ordinance-11.04.26 | 138 | 108 | 0 | 0 / 0 | 0 | 0 |
| 2026-Salary-Ordinance-11.04.26 | 161 | 238 | 795 | 0 / 0 | 0 | 0 |
| Master-Charter | 342 | 396 | 26 | 404 / 3 | 4 | 0 |
| Master-V1 | 675 | 1065 | 55 | 42 / 44 | 29 | 0 |
| Master-V2 | 624 | 453 | 87 | 0 / 28 | 85 | 0 |
| Master-V3 | 364 | 397 | 33 | 0 / 30 | 20 | 0 |

Lost chars: alphanumeric characters in the PDF text layer (after removing running headers, footers and blank-page notes) that do not appear in the output. 0 means nothing was dropped.

## Section completeness (independent check)

Checked with pdftotext and lenient patterns, not the cleaner's own heading detection (pdf_cleaner/completeness.py).

| Source | Raw section candidates | Missing from output | Numbering gaps: missing / TOC only / not in PDF | TOC entries missing | Pages below 98% word coverage | Removed lines (suspicious) |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-Positions-Ordinance-11.04.26 | 107 | 0 | 0 / 0 / 0 | 0 | 0 | 137 (0) |
| 2026-Salary-Ordinance-11.04.26 | 245 | 0 | 0 / 0 / 0 | 0 | 0 | 480 (0) |
| Master-Charter | 394 | 0 | 0 / 0 / 60 | 0 | 0 | 703 (0) |
| Master-V1 | 1031 | 0 | 0 / 0 / 657 | 0 | 0 | 1426 (1) |
| Master-V2 | 446 | 0 | 0 / 0 / 251 | 0 | 0 | 1402 (0) |
| Master-V3 | 370 | 0 | 0 / 3 / 368 | 0 | 0 | 757 (0) |

- **Master-V1: 1 removed line(s) look like content**; see `Master-V1_removed_lines_2026-12-01.txt` (lines marked SUSPICIOUS).

## History notes

- **2026-Positions-Ordinance-11.04.26**: the survey found no history notes in this document, so none are expected.
- **2026-Salary-Ordinance-11.04.26**: the survey found no history notes in this document, so none are expected.
- **Master-Charter**: 281 sections have their own history note; 48 rely on chapter-level history (legislative history table or Municipal Research Library pointer); 67 have neither.
  - Sections with no history note: 1-01, 3-02, 3-03, 3-04, 3-06, 3-16.5, 3-27, 3-30, 4-10, 4-12, 4-14, 4-15, 4-18, 4-19, 4-24, 4-27, 4-32, 5-09, 7-15, 7-31, 10-01, 11-06, 11-15, 11-19, 11-26, 11-27, 11-38, 12-01, 12-07, 12-09, 12-10, 12-12, 12-13, 12-14, 12-16, 12-19, 12-20, 12-22, 12-27, 13-09 (and 27 more; full list in the manifest)
- **Master-V1**: 31 sections have their own history note; 1031 rely on chapter-level history (legislative history table or Municipal Research Library pointer); 5 have neither.
  - Sections with no history note: 73-1, 73-12, 82-3, 82-6, 82-12
- **Master-V2**: 0 sections have their own history note; 439 rely on chapter-level history (legislative history table or Municipal Research Library pointer); 14 have neither.
  - Sections with no history note: 239-1, 239-2, 239-3, 239-4, 239-5, 239-6, 239-7, 78-6.5, 239-8, 239-9, 239-10, 239-11, 239-12, 239-13
- **Master-V3**: 0 sections have their own history note; 397 rely on chapter-level history (legislative history table or Municipal Research Library pointer); 0 have neither.

## Tables

- **2026-Salary-Ordinance-11.04.26**: 795 tables (157 ruled, 638 text_rows); 0 span pages; 0 flagged by the quality check.
- **Master-Charter**: 26 tables (3 legislative_history, 23 toc); 3 span pages; 0 flagged by the quality check.
- **Master-V1**: 55 tables (11 legislative_history, 44 toc); 5 span pages; 0 flagged by the quality check.
- **Master-V2**: 87 tables (13 legislative_history, 50 ruled, 24 toc); 15 span pages; 17 flagged by the quality check.
- **Master-V3**: 33 tables (6 legislative_history, 27 toc); 4 span pages; 0 flagged by the quality check.

## Suspicious pages

- **Master-Charter** (2):
  - p267: short output (0 letters/digits attributed, 4159 in text layer); often a paragraph or table that started on the previous page
  - p283: short output (0 letters/digits attributed, 4148 in text layer); often a paragraph or table that started on the previous page
- **Master-V1** (1):
  - p206: short output (0 letters/digits attributed, 2369 in text layer); often a paragraph or table that started on the previous page
- **Master-V2** (3):
  - p10: short output (0 letters/digits attributed, 699 in text layer); often a paragraph or table that started on the previous page
  - p322: short output (0 letters/digits attributed, 1533 in text layer); often a paragraph or table that started on the previous page
  - p5: line equals a running header: 'Manufactured Home Communities'
- **Master-V3** (2):
  - p206: short output (0 letters/digits attributed, 1972 in text layer); often a paragraph or table that started on the previous page
  - p5: line equals a running header: 'Index'

## Model (API) usage

- Pages sent: 0. Tables sent: 0. Tokens used: 0 input, 0 output.
- Tables eligible for the model step (failed the deterministic quality check): 25.
- Estimated cost of a full model run for those tables: 57804 input and 20446 output tokens, about $0.02 with `claude-haiku-5-5`.

## Checks

| Source | Text layer chars (pdfplumber / pdftotext) | Removed running text | Output chars | Lost | Extra |
| --- | --- | --- | --- | --- | --- |
| 2026-Positions-Ordinance-11.04.26 | 98969 / 98969 | 3317 | 95652 | 0 | 0 |
| 2026-Salary-Ordinance-11.04.26 | 218159 / 218159 | 25654 | 192505 | 0 | 0 |
| Master-Charter | 1126825 / 1126600 | 12981 | 1113844 | 0 | 0 |
| Master-V1 | 2015992 / 2015992 | 25304 | 1990688 | 0 | 0 |
| Master-V2 | 1649309 / 1649298 | 22829 | 1626480 | 0 | 0 |
| Master-V3 | 925270 / 925265 | 12365 | 912905 | 0 | 0 |

### Spot checks (5 random sections and 3 random tables per PDF, compared with pdftotext page text)

**2026-Positions-Ordinance-11.04.26**

- s. LICENSE DIVISION (p24-25): 53 words, 0 not found in page text: pass.
- s. AUXILIARY POSITIONS (p25-26): 150 words, 0 not found in page text: pass.
- s. CENTRAL ADMINISTRATION DIVISION (p23-24): 123 words, 0 not found in page text: pass.
- s. MUNICIPAL RESEARCH CENTER (p24): 43 words, 0 not found in page text: pass.
- s. PUBLIC INFORMATION DIVISION (p24): 34 words, 0 not found in page text: pass.

**2026-Salary-Ordinance-11.04.26**

- s. Pay Range 856P* (p71): 74 words, 12 not found in page text: check. Not found: ['on', 'or', 'after', 'or', 'otherwise']
- s. Pay Range 9HN (p139-140): 143 words, 0 not found in page text: pass.
- s. Pay Range 856 (p74): 21 words, 0 not found in page text: pass.
- s. Pay Range 1KX (p14-16): 542 words, 0 not found in page text: pass.
- s. Pay Range 3RN (p58-59): 69 words, 0 not found in page text: pass.
- table `unlabeled-p71` (p71, 3 rows): pass. all tokens match the text layer
- table `unlabeled-p142-4` (p142, 2 rows): pass. all tokens match the text layer
- table `unlabeled-p79` (p79, 3 rows): pass. all tokens match the text layer

**Master-Charter**

- s. 12-03 (p89): 89 words, 0 not found in page text: pass.
- s. 36-08 (p318-326): 6434 words, 3 not found in page text: check. Not found: ['three-quarter', '36-15-15', '36-05-3-c-3-f']
- s. 12-21 (p94): 117 words, 0 not found in page text: pass.
- s. 3-07 (p15): 69 words, 0 not found in page text: pass.
- s. 7-25 (p58-59): 433 words, 0 not found in page text: pass.
- table `toc-ch13` (p95, 11 rows): pass. all tokens match the text layer
- table `toc-ch35` (p211,212, 11 rows): pass. all tokens match the text layer
- table `toc-ch14` (p99, 34 rows): pass. all tokens match the text layer

**Master-V1**

- s. 105-138 (p496): 245 words, 40 not found in page text: check. Not found: ['imprisoned', 'jail', 'house', 'correction', 'period']
- s. 109-7 (p543-544): 576 words, 0 not found in page text: pass.
- s. 61-23 (p30): 65 words, 0 not found in page text: pass.
- s. 90-19 (p309-310): 782 words, 0 not found in page text: pass.
- s. 119-9 (p645): 340 words, 1 not found in page text: check. Not found: ['double-matt']
- table `history-ch120` (p672,673,674,675, 119 rows): pass. all tokens match the text layer
- table `toc-ch85` (p251, 37 rows): pass. all tokens match the text layer
- table `toc-ch113` (p559, 24 rows): pass. all tokens match the text layer

**Master-V2**

- s. 295-1115 (p563): 87 words, 0 not found in page text: pass.
- s. 236-51 (p196): 43 words, 0 not found in page text: pass.
- s. 295-404 (p390-394): 4317 words, 520 not found in page text: check. Not found: ['foster', 'homes', 'foster', 'small', 'foster']
- s. 240-3 (p205): 136 words, 0 not found in page text: pass.
- s. 200-15 (p30-31): 144 words, 0 not found in page text: pass.
- table `295-405-5-b` (p410, 5 rows): pass. all tokens match the text layer
- table `295-503-1` (p429, 41 rows): pass. all tokens match the text layer
- table `history-ch217` (p126, 15 rows): pass. all tokens match the text layer

**Master-V3**

- s. 320-2 (p145): 87 words, 6 not found in page text: check. Not found: ['vacancy', 'request', 'submission', 'appointee', 'appropriate']
- s. 385-5 (p293): 95 words, 0 not found in page text: pass.
- s. 320-23 (p170-172): 1529 words, 0 not found in page text: pass.
- s. 303-23 (p24): 254 words, 0 not found in page text: pass.
- s. 309-72 (p110): 242 words, 1 not found in page text: check. Not found: ['320-11']
- table `toc-ch350` (p205,206, 81 rows): pass. all tokens match the text layer
- table `toc-ch365` (p279, 8 rows): pass. all tokens match the text layer
- table `history-ch302` (p13, 6 rows): pass. all tokens match the text layer

