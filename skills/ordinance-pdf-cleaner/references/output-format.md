# Cleaned text format

**File names** carry the date the file was cleaned: `<name>_cleaned_YYYY-MM-DD.txt`, `<name>_manifest_YYYY-MM-DD.json`, `<name>_removed_lines_YYYY-MM-DD.txt`. The manifest also records it as `cleaned_on`.

| Element | Format |
| --- | --- |
| Chapter | `# CHAPTER 59: HEALTH DEPARTMENT` (the tool adds `: ` between the number and the title) |
| Subchapter | `## SUBCHAPTER 1: GENERAL PROVISIONS` |
| Section | `### 59-11. Section Title.` or `### Sec. 12-34. Title.` (the heading as printed) |
| Section source line | `[SOURCE pp. 72-73 \| revised 11/21/2023]` right under each section heading |
| Other headings | `#`, `##`, `###` by profile rule |
| Body | one paragraph per line; line breaks joined, line-end hyphens repaired |
| Section history note | `[HISTORY s. 59-11] (HISTORY: ...)`, one line per paragraph of the note, right after the section text |
| Chapter history pointer | `[HISTORY ch. 59] For the legislative history of chapter 59, contact ...` |
| Table | a block, shown below |

**Source lines** (when the profile has a `source_line` block). The file starts with one `[NOTE] ...` line explaining them. Each section heading is followed by:

```
### 99-9. Placeholder Title.
[SOURCE pp. 72-73 | revised 11/21/2023]
```

- **Pages** are the numbers printed on the page (`72`, `38a`, `iv`), not PDF page numbers. Consecutive numbers become a range (`pp. 72-73`); a page with no printed number shows as `PDF p. N`.
- **revised** lists each footer date on those pages once, in page order. It's the date the page was last replaced, not the section's effective date; amendment history is in the `[HISTORY ...]` lines. Documents whose footers have no date (Positions, Salary) have no `revised` part.
- When answering a question from the file, cite the section number and its SOURCE pages.

Tables stay where they appear in the PDF:

```
[TABLE <id>: <title>]
<optional caption lines>
| header | header |
| --- | --- |
| cell | cell |
[/TABLE]
```

**IDs:**
- the table's own number (`Table 295-503-1` becomes `295-503-1`)
- `history-ch<N>` for a chapter's history table
- `toc-ch<N>` for a chapter's table of sections
- otherwise `unlabeled-p<page>`, with `-2`, `-3` and so on when a page has several

**Titles.** The title is `(untitled)` when the table has none.

**Headers and page breaks.** A table without a header row gets an empty markdown header row. Tables that continue across pages are merged into one block.

**Regex for a chunker:**

```python
re.findall(r"^\[TABLE ([^:\]]+): (.*)\]\n(.*?)^\[/TABLE\]$", text, re.M | re.S)
```

**Sections:** split on `^#{1,3} `. Keep the `[SOURCE ...]` line with its heading in the same chunk.

**The manifest** (`<name>_manifest_<date>.json`) maps character offsets to PDF pages (and printed page numbers and revision dates), and lists every heading, section, table, history note, warning and check result.
