# Writing a profile for a new code

Start from `pdf_cleaner/profiles/generic.yaml`, saved as `pdf_cleaner/profiles/<city>.yaml`, and replace each block with what the survey (`survey/<file>.txt`) shows. Base every rule on the survey's evidence; a guessed rule that removes text is worse than no rule.

Contents:
1. header and footer
2. columns
3. headings
4. history notes
5. tables
6. inventory (the independent check)
7. Checking the profile

## 1. header and footer

The survey lists the most frequent first and last lines with digits shown as `#`.

```yaml
header:
  zone_top_pt: 62      # just below the lowest header line on most pages
  max_rows: 2          # how many top rows may be header lines
  max_words: 10        # just above the longest real header; longer rows are never removed
  patterns:
    - '^...$'          # one per header shape in the survey
footer:
  zone_top_pt: 715     # just above the highest footer line
  last_rows_any_position: 2   # for short pages whose footer sits higher (tables)
  patterns:
    - '^-\s*\d+\s*-\s+\d{1,2}/\d{1,2}/\d{2,4}$'
```

**Rules for header and footer patterns:**
- **Never match a section heading:** add a negative lookahead for your heading shape, for example `^(?!\d+(?:-\d+)+\.\s)` or `^(?!Sec\.\s)`.
- **Never match a body line that ends in a citation**, for example "... in s. 12-34".
- **Anchor every pattern** with `^...$`.
- **Two-line headers:** match one line. The adjacent line in the zone goes with it, unless it looks like content.
- **Test:** each header shape in the survey should match, and the first body line of a few pages should not.

**Source lines.** The `source_line` block reads the printed page number and the page revision date from the footer lines the profile removes. The cleaner puts them in a `[SOURCE ...]` line under every section heading, so answers can cite a page. Each pattern's first group is the value; patterns are tried in order. Leave `revised` empty when the footer has no date, and set `enabled: false` for a document without printed page numbers.

```yaml
source_line:
  enabled: true
  page_label:                     # "-72- 11/21/2023", "11/21/2023 -73-", "iv"
    - '^-\s*([\divxlc]+[A-Za-z]?)\s*-'
    - '\s-\s*([\divxlc]+[A-Za-z]?)\s*-?$'
    - '^([ivxlc]+)$'
  revised:
    - '(\d{1,2}/+\d{1,2}/+\d{2,4})'
  search_headers: false           # true only if the page number is in the header
```

Check a few SOURCE lines against the PDF. A `PDF p. N` in a SOURCE line means that page's footer wasn't read.

**Removing lines that aren't headers or footers.** Editorial placeholders such as "[This page is blank.]" go in `drop_line_patterns`. Removed lines are logged and counted.

## 2. columns

```yaml
columns:
  detect: true
  min_side_chars: 10    # 25 for mostly one-column documents with label/number layouts
```

Use 10 when the survey shows many two-column pages, so short columns such as a chapter's table of sections still count. Use 25 when the document is mostly one column.

## 3. headings

```yaml
headings:
  section:
    first_word: '^\d+[A-Za-z]?(?:-\d+[A-Za-z]?(?:\.\d+)?[a-z]?)+\.?$'  # the number word
    prefix_words: ['Sec.', 'Section', '§']   # only if the survey shows them
    require_bold: true                         # false if headings are not bold
  chapter:
    line: '^CHAPTER \d+[A-Z]?$'                # the whole line
    require_bold: true
  subchapter:
    line: '^(?:SUBCHAPTER|ARTICLE) \d+[A-Z]?$'
    require_bold: false
  bold_lines:                                  # other whole-line headings
    - level: 2
      line: '^PART [IVX]+\b.*$'
      require_bold: true
      not_after: '^\.\.'                       # optional: skip after a metadata line
```

- **Section headings:** the title is the bold run after the number, up to the title's closing period, so "12-34. Title. 1. Text" gives "12-34. Title.".
- **Non-bold headings:** with `require_bold: false`, the title ends at the first closing period within 20 words.
- **Chapter titles:** a chapter heading collects the following all-caps title lines: `# CHAPTER 12: TITLE`.
- **Tables of sections:** a chapter's table of sections becomes a `toc-ch<N>` table if `toc.start_line` and `toc.entry` are set (see the Milwaukee `code.yaml`), or automatically when unlabeled. Make `start_line` match every spelling the document uses (Milwaukee prints both `TABLE` and `Table`). All-caps group labels inside the table ("LICENSING") become label rows, bold or not.

## 4. history notes

```yaml
history:
  start_patterns:         # a paragraph that starts with one of these is a history note
    - '^\((?:Ord\.|Ord |Code \d{4}|HISTORY:)'
  inline_patterns:        # a note at the end of a paragraph is split off
    - '\((?:Ord\.|Ord )[^()]*\)\s*$'
  chapter_pointer: '^For (?:the )?legislative history of (?:chapter|Chapter) (\d+)'
```

- **Multi-line notes:** a note runs until its parentheses balance, so multi-line notes stay together.
- **Chapter-level history tables:** if the code has space-aligned history tables at chapter ends, copy the `text_tables` block from the Milwaukee `code.yaml` and adjust the title and header line patterns.

## 5. tables

```yaml
tables:
  ruled: true
  edges: visible   # "all" only if the survey shows real tables without visible rules
  min_rows: 2
  min_cols: 2
```

**Row tables.** Rows of numbers printed without borders (wage tables) can become tables through `row_tables` (see `salary.yaml`).

## 6. inventory (the independent check)

Keep this deliberately lenient and separate from `headings`. It decides what "a section in the PDF" means for the completeness check.

```yaml
inventory:
  section_lines:
    - pattern: '^(?:Sec\.?|Section|§)?\s*(\d{1,4}[A-Za-z]?(?:[-.]\d+[A-Za-z]?)+)\.?\s+[A-Z“"(\[]'
      match: id            # group 1 is compared with section ids
    - pattern: '^(CHAPTER \d+[A-Z]?)$'
      match: text          # compared with heading text (prefix match)
      exclude_after: '^LEGISLATIVE HISTORY$'
```

- **Matching:** with `match: id`, group 1 must equal a section id in the manifest (the number without its trailing period). With `match: text`, it must equal or prefix a heading.
- **Citations:** lines whose previous line ends in a citing word ("s.", "and", "table" ...) are skipped automatically.

## 7. Checking the profile

1. Run the cleaner on the whole document.
2. In `extraction_report.md`, all of these should be 0:
   - Missing from output
   - Gaps "missing"
   - TOC entries missing
   - pages below 98%
   - Lost chars
3. In `<name>_removed_lines_<date>.txt`, scan for SUSPICIOUS lines and long unique lines.
4. In the manifest `warnings`, unmatched header-zone or footer-zone text usually means a header shape the patterns don't cover yet.
5. Spot-read three sections of the `.txt` against the PDF: one from a two-column page, one with a table, and one at a chapter start.
