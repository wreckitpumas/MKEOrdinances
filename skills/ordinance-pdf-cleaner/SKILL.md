---
name: ordinance-pdf-cleaner
description: Convert official legal PDFs (municipal codes, codes of ordinances, city charters, county codes, positions and salary ordinances) into one clean, structured .txt file for search, retrieval or legal research, without dropping or rewriting any text. Use this skill whenever someone uploads or points to an ordinance, code, charter or statute PDF and wants its text, a cleaned or chunkable version, a .txt for a RAG or Claude project, or wants to check whether an existing extraction is missing sections, tables or history notes, even if they only say "convert this PDF" or "get the text out of our code". Includes Milwaukee profiles and a method for any other city's layout.
---

# Ordinance PDF cleaner

This skill turns a legal PDF into a cleaned `.txt`. It uses a bundled, deterministic cleaner (`scripts/pdf_cleaner`). Body text always comes from the PDF's text layer, and you never type, summarize or "fix" legal text yourself. In legal research, one dropped section or one changed word is a serious defect, which is why the workflow below spends as much effort on checking as on extracting.

The person gets back **one file: the cleaned `.txt`, with the date it was cleaned in its name** (`<name>_cleaned_YYYY-MM-DD.txt`). Add a short note only when something is still missing, flagged or uncertain after your fixes. They need to know about gaps in a legal source, but they don't need a tour of the process.

## 1. Set up

Copy the bundled code to a writable folder and check its dependencies:

```bash
WORK=$(mktemp -d /tmp/opc-XXXX) && cp -r <skill-dir>/scripts/pdf_cleaner "$WORK"/ && cd "$WORK" && echo "$WORK"
python3 -c "import pdfplumber, pypdf, yaml; print('ok')"
which pdftotext || echo "pdftotext missing"
```

- **Python packages:** if any import fails, try `pip install pdfplumber pypdf PyYAML`.
- **pdftotext (poppler-utils):** the independent completeness check needs it. If it's missing, try `apt-get install -y poppler-utils`. If neither works, the cleaner still runs and the character-level check still works, but section completeness can't be verified. Tell the person so in your note.

Run every command from that work folder (a fresh one each time, so parallel jobs never collide), so that `python3 -m pdf_cleaner ...` finds the package. Keep the person's file paths in quotes, because they often contain spaces.

## 2. Pick or write a profile

A profile (`pdf_cleaner/profiles/<name>.yaml`) holds every layout rule for one source:
- running header and footer patterns
- section, chapter and other heading rules
- history note patterns
- table settings
- column settings
- a separate, lenient `inventory` block for the completeness check

**Milwaukee documents** are matched by file name (`Master-Charter`, `Master-V1/V2/V3`, `Positions-Ordinance`, `Salary-Ordinance`). For other file names, pass `--profile code`, `--profile charter`, `--profile positions` or `--profile salary` if the content is clearly one of these.

**Any other code** needs its own profile. Never guess the layout. Survey first:

```bash
python3 -m pdf_cleaner.survey "/path/to/file.pdf" --out survey
```

Then read `references/writing-a-profile.md` and build `pdf_cleaner/profiles/<city>.yaml`, starting from `profiles/generic.yaml`. The survey shows:
- the most frequent first and last lines (header and footer candidates)
- candidate heading patterns with examples
- history-note lines
- table pages
- two-column pages
- any pages without a text layer

If pages have no text layer (scans), stop and tell the person. This tool doesn't OCR, and OCR would not meet the accuracy bar without review.

## 3. Run the cleaner

```bash
python3 -m pdf_cleaner "/path/to/file.pdf" --out out --no-llm [--profile <name>]
```

- **Always use `--no-llm`:** you handle flagged tables yourself in step 5, so no API key is needed.
- **Long documents:** large volumes (600+ pages) take several minutes. If the run might exceed a command time limit, start it in the background (`nohup ... > run.log 2>&1 &`) and check `run.log` until it prints `wrote out/extraction_report.md`.
- **Exit codes:** 0 means every section the independent check found in the PDF is in the output. 3 means some are missing; the run prints a WARNING that lists them.

Outputs in `out/` (every per-PDF file carries today's date; pass `--date YYYY-MM-DD` to set it):
- `<name>_cleaned_<date>.txt`
- `<name>_manifest_<date>.json`
- `<name>_removed_lines_<date>.txt`
- `extraction_report.md`

## 4. Check, diagnose, fix (the part that matters)

Read `out/extraction_report.md`, and the manifest's `completeness` and `checks` blocks. Look for:

| Signal | Where | Good value |
| --- | --- | --- |
| Sections in the PDF but missing from the output | report "Section completeness", manifest `completeness.missing_sections` (with page and 15 lines of raw context) | 0 |
| Numbering gaps labeled "missing from output" | `completeness.gaps` | 0 |
| Table-of-contents entries missing from the output | `completeness.toc_missing` | 0 with label "missing from output" |
| Pages below 98% word coverage | `completeness.low_coverage_pages` | none |
| Removed lines marked SUSPICIOUS | `<name>_removed_lines_<date>.txt` | none, or explained |
| Lost characters | `checks.completeness.lost_chars` | 0 |
| Sections whose SOURCE line says `PDF p. N` | the `.txt` | none: a page whose footer the profile's `source_line.page_label` didn't read |
| Header-zone or footer-zone text kept, unmatched | `warnings` | review: may be an unknown header format |

For every miss, read `references/what-gets-missed.md`. It lists each failure pattern found so far, how to recognize it, and the profile setting that fixes it. The usual causes are:
- a heading line removed with the running header
- a heading in an unexpected format (no period after the number, periods instead of dashes, not bold, a prefix word such as "Sec.")
- a heading at the bottom of a page merged into the next line
- a heading wrapped over two lines

Fix by changing the **profile**, then re-run step 3 and re-check. Repeat until nothing is missing, or until the remaining items are explained. Two kinds of result are not cleaner bugs:
- **"Listed in a table of contents, no section heading in the PDF text"** is a gap in the source.
- **False alarms in the check itself:** a citation at the start of a line, a running header that names a subsection, an abbreviation such as "Etc." that looks like the end of a title. Tighten the profile's `inventory` patterns for these, rather than the cleaner's rules.

Never hand-edit section text in the `.txt` to make a check pass.

## 5. Flagged tables: rearrange them yourself, under the fidelity check

Complex tables, such as land-use tables with multi-level or rotated headers, can come out with correct cell text but a poor column structure. List the ones the cleaner flagged:

```bash
python3 -m pdf_cleaner.table_review list out/<name>_manifest_<date>.json
```

For each flagged table:

```bash
python3 -m pdf_cleaner.table_review export "/path/to/file.pdf" out/<name>_manifest_<date>.json <table-id> review/<table-id>
```

1. **Look and read:** open the exported PNG image(s) and read `region_text.txt` (the exact text layer) and `current.md`.
2. **Write the table:** write one markdown pipe table to `review/<table-id>/fixed.md`, laid out as the image shows. Use only words and numbers from `region_text.txt`, exactly as written. Use an empty header row if the table has no header. Put every text-layer token in the table at least once. Don't correct typos, expand abbreviations, or invent column names.

   **The markdown header row must hold the real column names.** A table is flagged most often because it has two header levels, for example a group label ("Residential") spanning two district columns (R1, R2). Markdown has one header row and no merged cells, so the cleaner's version puts the group labels in the header and the real column names in an ordinary row, which a search tool can't use as headers. Fold the levels into one header row instead, repeating each group label for every column it spans: `| Uses | Residential R1 | Residential R2 | Commercial C1 | Commercial C2 |`. Repeating a label is fine; the fidelity check allows it, because nothing new is added. Accepting the cleaner's table unchanged is right only when its header row already names every column.
3. **Apply it:**

```bash
python3 -m pdf_cleaner.table_review apply out/<name>_manifest_<date>.json <table-id> review/<table-id>/fixed.md
```

`apply` accepts the table only if it passes the fidelity check: no token that isn't in the text layer, and no text-layer token dropped. On ACCEPTED, the table is replaced in the `.txt` and the manifest offsets are updated. On REJECTED, the message names the offending tokens. Fix your table and try once more. If it fails again, leave the deterministic table and mention it in your note.

For a table spanning many pages, do one table at a time and keep your context small: read the images one by one.

## 6. Deliver

Give the person `out/<name>_cleaned_<date>.txt` as a downloadable file. Keep the date in the name, so that everyone can tell which cleaning a copy came from when the code is amended and cleaned again.

Add a note of a few lines only if something needs their attention:
- sections still missing, and why
- tables you couldn't fix
- pages without text
- pdftotext being unavailable, so completeness wasn't verified
- source inconsistencies, such as table-of-contents entries with no text

If you wrote a new profile, say in one line that you can share it for reuse with the next edition.

Explain the format only if they ask; `references/output-format.md` has it:
- headings: `#`, `##`, `###`
- a `[SOURCE pp. 72-73 | revised 11/21/2023]` line under each section heading: printed pages and page revision dates, explained by the `[NOTE]` line at the top
- history lines: `[HISTORY s. 12-34] ...`
- tables: `[TABLE id: title] ... [/TABLE]`

## Principles (why the workflow looks like this)

- **The text layer is the source of truth.** Odd spacing or duplicated text in the PDF stays as it is, because "fixing" it would be inventing.
- **Removal is the riskiest step.** Every removed line is logged. A rule that removes a header must never be broad enough to match a heading or body text.
- **Checks must be independent.** A check that reuses the cleaner's own logic can't see the cleaner's blind spots; the 0-lost-characters check passed while 62 sections were missing. The completeness check reads the PDF with a second extractor and its own lenient patterns for that reason.
- **Label every gap with its cause.** Then the person can tell a cleaner bug from a gap in the source.
