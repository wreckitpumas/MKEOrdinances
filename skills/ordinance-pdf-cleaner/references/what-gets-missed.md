# What gets missed when cleaning legal PDFs, and how to fix it

These failure patterns were found while cleaning six Milwaukee documents (about 2,300 pages): the City Charter, the Code of Ordinances (3 volumes), and the Positions and Salary ordinances. Before the fixes, an independent check found 62 sections missing from output that had already passed a "0 characters lost" check. Every pattern below is general: expect the same patterns in other cities' codes.

Contents:
1. Heading removed with the running header
2. Headings in formats the rules don't expect
3. Self-checks that trust the cleaner
4. False alarms in an independent check
5. Gaps that are in the source
6. Other extraction traps (tables, columns, characters)

## 1. Heading removed with the running header (most dangerous)

**What happens:**
- **Pattern too broad:** a running-header pattern meant for "80-8 Nuisances" also matches the section heading "80-8. Notice to Abate Nuisance." because it tolerates a period after the number.
- **Body inside the header zone:** on some pages the body starts higher than usual (60.9pt in a 62pt header zone), so the first body line becomes a removal candidate.
- **Two-column rows:** both columns share one row, so a wrong removal also takes the other column's first line.
- **Two-line header rule:** a rule that removes "the line next to the header" removes a chapter title sitting just below it ("CHAPTER 89"). The chapter's sections then get filed under the previous chapter.

**How to recognize it:**
- `<name>_removed_lines_<date>.txt` has a line marked SUSPICIOUS that contains a section heading, or is long and appears only once.
- `completeness.missing_sections` lists a heading on the first line of a page.
- The section's body is attached to the end of the previous section.

**Fixes** (the profile's `header` block, plus a guard that is already in the code):
- Header patterns must reject the heading shape. Add a negative lookahead such as `(?!\d+(?:-\d+)+\.\s)` so "99-9. Title" can never match.
- Pattern that ends with a number: also reject body lines that end in a citation, with `(?!.*\bss?\.\s+\d[\w.\-]*$)`, and lines ending in a period.
- Set `max_words` to just above the longest real header in the survey (8 words for Milwaukee). Longer rows are never removed.
- The code never removes a header-zone row that holds a bold section heading in the "99-9." form, or that matches a chapter, subchapter or other heading line.
- Running headers come in more shapes than the survey's top lines show: spaced, doubled or long dashes ("80--Nuisances", "92 -- Mobile and Secondhand Sales", "88" followed by a long dash and "(HISTORY) Closing Out Sales"), "(Table)" markers, abbreviations in titles ("Etc."), typos in footer dates ("11/5//2010", "76/2016"), and footers missing a dash ("-10a 4/13/2010", "921- 6/11/2024", "10/10/2023 70f"). After a run, read the manifest `warnings` for "text in header zone kept" and "text in footer zone kept": each one is either content (correctly kept) or a header shape to add.
- **A missed footer stays in the body text.** The `[SOURCE]` lines catch this: a section whose SOURCE line shows `PDF p. N` sits on a page where no footer was read, which usually means the footer has a shape the patterns don't cover. Check those pages first.
- A period-less heading at the top of a page ("99-99 Title.") looks like a running header ("99-99 Chapter Name"). The difference: a heading's bold title ends with a period. The code checks for this.
- Verify against the survey's header candidates that every real header still matches. Removing too little is safe; removing content is not.

## 2. Headings in formats the rules don't expect

| Variant | Example | Profile fix |
| --- | --- | --- |
| Periods instead of dashes | "81.74.5. Mobile Seller's License." (misprint) | Accept a three-part dotted number with a 2-3 digit chapter in `first_word`; the completeness check treats "81.74.5" and "81-74.5" as the same section. |
| No period after the number | "109-20 Administrative Appeal." in bold | `headings.section.first_word` with an optional period: `...\.?$`. The header guard still requires the period, because bold running headers use the same number without one. |
| Prefix word before the number | "Sec. 12-34. Title.", "§ 2.04.010 Title." | `headings.section.prefix_words: ['Sec.', 'Section', '§']` |
| Not bold | Salary "Pay Range 850"; Positions "CENTRAL ADMINISTRATION DIVISION" | `require_bold: false` on that heading rule. Add `not_after: '<regex>'` to skip a line that follows a metadata field (for example "..Sponsor" then "THE CHAIR"). |
| At the bottom of a page | "Pay Range 2SX" as the last line, merged with the next page's "Official Rate Biweekly" | Already handled: any line that matches a heading pattern stands alone. The pattern must match the whole line. |
| Wrapped with a hyphen | "SECTION 4: ... AND LONGEV-" / "ITY INCENTIVE PAY" | Already handled: a heading line ending in a broken word continues. All-caps words are joined by vocabulary (LONGEVITY). |
| Subchapter headings in regular weight | "SUBCHAPTER 1" / "GENERAL PROVISIONS" | `headings.subchapter.require_bold: false` |
| Table of contents without a "TABLE" label | entries right after the chapter title | Detected automatically: 3 or more short, non-bold entry lines right after a chapter heading. |

## 3. Self-checks that trust the cleaner

- **Counting characters isn't enough.** A count of letters and digits (text layer minus removed lines, compared with the output) reported 0 lost while headings were gone, because the removed header text was assumed to be intentional.
- **Use an independent check.** Read the PDF with a second extractor (`pdftotext`) and match section-like lines with lenient patterns kept in the profile's `inventory` block, never with the cleaner's heading rules.
- **Run several angles together:**
  - section inventory
  - numbering gaps
  - table-of-contents comparison
  - per-page word coverage, flagging pages below 98%
  - an audit of every removed line

## 4. False alarms in an independent check (tighten `inventory`, not the cleaner)

- **Citations at the start of a line:** the previous line ends "... as provided in s." and the next starts "79-2-5. Such waste ...". The check skips a number whose previous line ends in a citing word (s., ss., sub., par., table, and, or, to, of, in, under).
- **Running headers that name a subsection:** "34-01-53 Firefighters' Annuity And Benefit Fund". Accept the no-period heading form only for two-part numbers and titles that end in a period.
- **Titles ending in an abbreviation:** "107-6 Gambling, Amusement Machines, Etc." can still be flagged. Review it; don't over-tune for it.
- **Table-of-contents and index pages:** entries without a period after the number are not headings.
- **Metadata fields:** "..Sponsor" / "THE CHAIR". Use `exclude_after: '^\.\.'`.
- **History table titles:** "LEGISLATIVE HISTORY" / "CHAPTER 63" is a table title, not a chapter heading. Use `exclude_after: '^LEGISLATIVE HISTORY$'`.
- **Prefix matching:** "PART II" should match the heading "PART II – ADMINISTRATION", and "CHAPTER 1" should match "CHAPTER 1: CITY BOUNDARIES".
- **Coverage artifacts:**
  - pdftotext splits words with spaces ("A p ril", "a g e nts"), so join fragments before scoring
  - merged multi-page tables are written once, at their first page
  - a page can fall entirely inside one long paragraph

## 5. Gaps that are in the source, not the extraction

A chapter's table of contents can list sections that have no text in the PDF (Milwaukee: 350-145, 350-151 and 370-7). Label these "listed in a table of contents, no section heading in the PDF text" and report them. Don't invent or "recover" them.

Numbering that skips numbers (odd numbers only, decimals such as 80-6.2) is normal in codes. Only a skipped number that appears as a heading in the PDF is a miss.

## 6. Other extraction traps

**Tables**
- **Invisible boxes:** boxes around ordinary paragraphs show up as "tables". Count only visible rules (`tables.edges: visible`) unless the survey shows borderless real tables (Salary: `edges: all` with a minimum of 2x2 cells).
- **Skewed characters:** text drawn with a slightly skewed matrix is read as vertical text by pdfplumber. The bundled cleaner groups characters itself.
- **Rotated headers:** table headers rotated 90 degrees are read bottom to top; a header broken over two lines ("RS1-" / "RS5") is joined.
- **Stray spaces:** space characters from an adjacent line can split words ("DISTR ICTS"). Spaces with no room between their neighbors are ignored.
- **Duplicate text in the PDF:** overlapping duplicate text in the source ("nonneo ne") fails the fidelity check. Report it; don't fix it.
- **Split numbers:** "7 8,798.02" is rejoined only when the result is a well-formed number, and each repair is counted.

**Columns and reading order**
- **Gutters:** detect two-column pages by a wide vertical gap (at least 18pt), not by word gaps in justified text.
- **Table-of-contents pages:** the gap between a number column and a title column can split rows as cleanly as the real gutter, which centered titles cross. Prefer the clean split nearest the page middle.
- **Old-style history citations:** "(File #9722, Oct. 25, 1915.)" at the end of a paragraph is a history note; add it to `history.inline_patterns`.
- **Centered titles:** a centered title that straddles the gutter belongs to both columns.
- **Paragraphs across columns:** at a column or page break, a paragraph continues unless the next line is indented, starts a list item, or the previous line ends a sentence.

**Text and editorial lines**
- **Blank-page notes:** "[Pages 97 to 100 are blank]" can be split over two lines and get absorbed into a table of contents. A table of contents stops at a "[" line.
- **Hyphenated line ends:** "require-" + "ment" is joined when "requirement" appears elsewhere in the document. "non-" + "conforming" keeps the hyphen when "non-conforming" appears elsewhere. Capitalized compounds ("Investor-Owned") keep it. When neither form appears elsewhere, the hyphen stays if both parts are words the document uses ("fixed-" + "location"), and the parts join if one is not ("pre-" + "sented"). Table cells get the same repair.
- **Headings that end in a number:** "... Sale of Tobacco to Persons Under" / "18." is one title. A number after "Under", "of", "to" or a comma finishes the title instead of starting a subsection.
- **Bracketed notes:** a line that closes a bracket opened on the line before ("[s." / "78-6.5 will be effective ...]") is never a section heading, even when it starts with a bold section number.
