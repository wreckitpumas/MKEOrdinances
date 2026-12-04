"""Independent completeness checks.

These checks deliberately do NOT reuse the cleaner's own layout or heading
detection. They read the PDF with pdftotext (a different extractor) and use
their own lenient patterns from the profile's `inventory` block, so they can
catch what the cleaner misses.

1. Section inventory: every line in the raw text layer that starts with a
   section number is a candidate; candidates missing from the manifest are
   reported with page and raw context.
2. Numbering gaps: within a chapter, a jump in section numbers (99-7 then
   99-9) is checked against the PDF and labeled.
3. Tables of contents: section numbers listed in chapter tables of contents
   are compared with the output sections.
4. Text coverage: share of each page's words that appear in the output,
   excluding lines the cleaner removed on purpose.
5. Removal audit: every removed line, with page and kind; removed lines that
   look like content (a section heading, or long prose) are marked SUSPICIOUS.
"""

from __future__ import annotations

import re
import subprocess
from collections import Counter
from pathlib import Path

from .profile import Profile

COVERAGE_THRESHOLD = 0.98
_TOK = re.compile(r"[^\W_]+", re.UNICODE)


# ---------------------------------------------------------------------------
# Raw text (independent extractor)


def raw_pages(pdf: Path) -> list[str] | None:
    """pdftotext reading-order text, one string per page (index 0 = page 1)."""
    try:
        res = subprocess.run(["pdftotext", "-enc", "UTF-8", str(pdf), "-"], capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    pages = res.stdout.decode("utf-8", "replace").split("\f")
    if pages and not pages[-1].strip():
        pages = pages[:-1]
    return pages


def norm_id(s: str) -> str:
    s = re.sub(r"\s+", "", s).rstrip(".")
    # A dotted misprint ("81.74.5") is the same section as "81-74.5".
    if re.fullmatch(r"\d{2,3}\.\d+\.\d+", s):
        s = s.replace(".", "-", 1)
    return s


def norm_text(s: str) -> str:
    return " ".join(s.split()).upper()


# ---------------------------------------------------------------------------
# 1. Inventory


# A section number at the start of a line is a citation, not a heading, when
# the previous line ends with a citing word: "... as specified in s." / "99-9-9. Next".
CITATION_END = re.compile(r"\b(?:s|ss|sub|subs|subd|par|pars|ch|chs|table|tables|section|sections|and|or|to|of|in|under|see)\.?$", re.I)


def inventory(pages: list[str], profile: Profile, cross_refs: list[dict] | None = None) -> list[dict]:
    cfg = profile.section("inventory")
    out = []
    for spec in cfg.get("section_lines") or []:
        rx = re.compile(spec["pattern"])
        kind = spec.get("match", "id")
        after_rx = re.compile(spec["exclude_after"]) if spec.get("exclude_after") else None
        for pno, text in enumerate(pages, start=1):
            lines = text.splitlines()
            for i, line in enumerate(lines):
                m = rx.match(line.strip())
                if not m:
                    continue
                key = norm_id(m.group(1)) if kind == "id" else norm_text(m.group(1))
                prev = next((l.strip() for l in reversed(lines[:i]) if l.strip()), "")
                if kind == "id" and CITATION_END.search(prev):
                    if cross_refs is not None:
                        cross_refs.append({"key": key, "page": pno, "line": line.strip()[:120], "previous_line": prev[-80:]})
                    continue
                if after_rx and after_rx.search(prev):
                    continue
                out.append(
                    {
                        "key": key,
                        "match": kind,
                        "page": pno,
                        "line": line.strip()[:160],
                        "context": [l.rstrip()[:160] for l in lines[max(0, i - 7) : i + 8]],
                    }
                )
    return out


def output_keys(manifest: dict) -> tuple[set[str], set[str]]:
    ids = {norm_id(s["id"]) for s in manifest["sections"]}
    texts = {norm_text(h["text"]) for h in manifest["headings"]}
    # A heading's text also contains its number: "99-1. Title." -> also accept by id.
    for h in manifest["headings"]:
        m = re.match(r"^(\d+[A-Za-z]?(?:-\d+[A-Za-z]?(?:\.\d+)?[a-z]?)+)\.", h["text"])
        if m:
            ids.add(norm_id(m.group(1)))
    return ids, texts


def missing_from_inventory(cands: list[dict], manifest: dict) -> list[dict]:
    ids, texts = output_keys(manifest)
    seen = set()
    missing = []
    for c in cands:
        if c["match"] == "id":
            ok = c["key"] in ids
        else:  # "PART II" matches the heading "PART II – ADMINISTRATION"
            ok = any(t == c["key"] or (t.startswith(c["key"]) and not t[len(c["key"])].isalnum()) for t in texts)
        if ok or (c["key"], c["page"]) in seen:
            continue
        seen.add((c["key"], c["page"]))
        missing.append(c)
    return missing


# ---------------------------------------------------------------------------
# 2. Numbering gaps


def _split_id(sid: str) -> tuple[str, int] | None:
    m = re.match(r"^(.*)-(\d+)$", sid)
    if not m:
        return None
    return m.group(1), int(m.group(2))


def numbering_gaps(manifest: dict, cands: list[dict], toc_ids: set[str], max_span: int = 12) -> list[dict]:
    """Integer jumps between consecutive output sections that share a prefix."""
    raw_ids = {c["key"] for c in cands if c["match"] == "id"}
    raw_pages = {}
    for c in cands:
        raw_pages.setdefault(c["key"], c["page"])
    gaps = []
    secs = [s for s in manifest["sections"] if s.get("level") == 3]
    for a, b in zip(secs, secs[1:]):
        pa, pb = _split_id(norm_id(a["id"])), _split_id(norm_id(b["id"]))
        if not pa or not pb or pa[0] != pb[0] or not (pa[1] + 1 < pb[1] <= pa[1] + max_span):
            continue
        for n in range(pa[1] + 1, pb[1]):
            sid = f"{pa[0]}-{n}"
            if sid in raw_ids:
                label = "missing from output"
            elif sid in toc_ids:
                label = "listed in a table of contents, no section heading in the PDF text"
            else:
                label = "not in PDF"
            gaps.append({"after": a["id"], "before": b["id"], "number": sid, "label": label, "page": raw_pages.get(sid, a["page"])})
    return gaps


# ---------------------------------------------------------------------------
# 3. Tables of contents


_TOC_BLOCK = re.compile(r"^\[TABLE (toc-[^:\]]+):.*?\]\n(.*?)^\[/TABLE\]$", re.M | re.S)
_SEC_NUM = re.compile(r"^\d+[A-Za-z]?(?:-\d+[A-Za-z]?(?:\.\d+)?[a-z]?)+$")


def toc_entries(text: str) -> list[tuple[str, str]]:
    out = []
    for tid, body in _TOC_BLOCK.findall(text):
        for line in body.splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if cells and _SEC_NUM.match(cells[0]):
                out.append((tid, cells[0]))
    return out


def toc_missing(text: str, manifest: dict, cands: list[dict]) -> list[dict]:
    ids, _ = output_keys(manifest)
    raw_ids = {c["key"] for c in cands if c["match"] == "id"}
    out = []
    for tid, sid in toc_entries(text):
        if norm_id(sid) in ids:
            continue
        label = "missing from output" if norm_id(sid) in raw_ids else "listed in table of contents, no section heading in the PDF text"
        out.append({"toc": tid, "section": sid, "label": label})
    return out


# ---------------------------------------------------------------------------
# 4. Text coverage


def _tokens(text: str) -> list[str]:
    # Join words broken at a line-end hyphen in the raw text ("accomplish-\nments").
    # Letters only, so "-505-" and a date on the next line are not joined.
    text = re.sub(r"([A-Za-z])-\n\s*([a-z])", r"\1\2", text)
    return [t.lower() for t in _TOK.findall(text)]


def page_windows(doc_text: str, page_map: list[dict], tables: list[dict]) -> dict[int, str]:
    """Output text that can hold each page's words: from the paragraph in
    progress when the page starts, through the next page, plus every table
    block (merged tables are written once, at their first page)."""
    # Every page, including pages that fall entirely inside one long paragraph
    # or table and so start no page_map entry of their own.
    last = max((m["page"] for m in page_map), default=0)
    pages = range(1, last + 2)
    out: dict[int, list[str]] = {}
    for p in pages:
        before = [m for m in page_map if m["page"] < p]
        start = max((m["start"] for m in before), default=0)
        upto = [m for m in page_map if m["page"] <= p + 1]
        end = max((m["end"] for m in upto), default=0)
        out[p] = [doc_text[start:end]] if end > start else []
    for t in tables:
        off = t.get("offset")
        if off is None or t.get("merged_into"):
            continue
        close = doc_text.find("[/TABLE]", off)
        block = doc_text[off : close if close != -1 else off]
        for p in t.get("pages") or []:
            out.setdefault(p, []).append(block)
    return {p: "\n".join(v) for p, v in out.items()}


def page_coverage(pages: list[str], doc_text: str, page_map: list[dict], removed_by_page: dict[int, list[str]], tables: list[dict] | None = None) -> list[dict]:
    windows = page_windows(doc_text, page_map, tables or [])
    results = []
    for pno, raw in enumerate(pages, start=1):
        seq = _tokens(raw)
        need = Counter(seq)
        for line in removed_by_page.get(pno, []):
            need -= Counter(_tokens(line))
        total = sum(need.values())
        if total == 0:
            continue
        have = Counter(_tokens(windows.get(pno, "")))
        found = 0
        missing: list[str] = []
        need_left = need.copy()
        i = 0
        while i < len(seq):
            t = seq[i]
            if need_left[t] <= 0:
                i += 1
                continue
            need_left[t] -= 1
            # Prefer joining fragments: pdftotext sometimes splits one word of the
            # text layer with spaces ("A p ril", "a g e nts").
            joined, used = t, 1
            best = None
            for k in range(1, 5):
                if i + k >= len(seq):
                    break
                joined += seq[i + k]
                if have[joined] > 0:
                    best = (joined, k + 1)
            if best is not None:
                joined, used = best
                have[joined] -= 1
                found += used
                for k in range(1, used):
                    if need_left[seq[i + k]] > 0:
                        need_left[seq[i + k]] -= 1
                i += used
                continue
            if have[t] > 0:
                have[t] -= 1
                found += 1
                i += 1
                continue
            if any(have[t[:k]] > 0 and have[t[k:]] > 0 for k in range(1, len(t))):
                found += 1  # hyphenated compound kept as two words in the output
            else:
                missing.append(t)
            i += 1
        cov = min(1.0, found / total)
        results.append({"page": pno, "words": total, "coverage": round(cov, 4), "missing_sample": missing[:12]})
    return results


# ---------------------------------------------------------------------------
# 5. Removal audit


def audit_removed(removed: list[dict], profile: Profile) -> list[dict]:
    cfg = profile.section("inventory")
    heading_rx = [re.compile(s["pattern"]) for s in cfg.get("section_lines") or []]
    # Running headers and footers repeat (with page numbers varying); content does not.
    template = lambda t: re.sub(r"\d+", "#", t)
    freq = Counter(template(r["text"]) for r in removed)
    out = []
    for r in removed:
        text = r["text"]
        reasons = []
        if any(rx.search(text) for rx in heading_rx):
            reasons.append("contains a section heading")
        if r["kind"] in ("header", "footer") and freq[template(text)] == 1 and len(text.split()) > 10:
            reasons.append("long line that appears only once, unlike a running header or footer")
        out.append({**r, "suspicious": "; ".join(reasons)})
    return out


def write_removed_lines(path: Path, audited: list[dict]) -> None:
    lines = ["# Lines removed by pdf_cleaner (page, kind, flag, text). SUSPICIOUS lines may be content.", ""]
    for r in audited:
        flag = f"SUSPICIOUS ({r['suspicious']})" if r["suspicious"] else "ok"
        lines.append(f"p{r['page']}\t{r['kind']}\t{flag}\t{r['text']}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Entry point


def run_checks(pdf: Path, profile: Profile, doc_text: str, manifest: dict, removed: list[dict], processed: set[int] | None = None) -> dict:
    pages = raw_pages(pdf)
    if pages is not None and processed:
        # Only check the pages this run processed (for --pages / --max-pages test runs).
        pages = [t if (i + 1) in processed else "" for i, t in enumerate(pages)]
    audited = audit_removed(removed, profile)
    if pages is None:
        return {
            "skipped": "pdftotext not installed; section inventory, gaps and coverage were not checked",
            "removed": audited,
        }
    cross_refs: list[dict] = []
    cands = inventory(pages, profile, cross_refs)
    toc_ids = {norm_id(s) for _, s in toc_entries(doc_text)}
    removed_by_page: dict[int, list[str]] = {}
    for r in removed:
        removed_by_page.setdefault(r["page"], []).append(r["text"])
    missing = missing_from_inventory(cands, manifest)
    gaps = numbering_gaps(manifest, cands, toc_ids)
    toc_miss = toc_missing(doc_text, manifest, cands)
    cov = page_coverage(pages, doc_text, manifest["page_map"], removed_by_page, manifest.get("tables"))
    low = [c for c in cov if c["coverage"] < COVERAGE_THRESHOLD and c["words"] >= 20]
    return {
        "inventory_candidates": len(cands),
        "cross_references_skipped": len(cross_refs),
        "cross_references_sample": cross_refs[:20],
        "missing_sections": missing,
        "gaps": gaps,
        "gap_counts": dict(Counter(g["label"] for g in gaps)),
        "toc_missing": toc_miss,
        "low_coverage_pages": low,
        "coverage_threshold": COVERAGE_THRESHOLD,
        "removed": audited,
        "removed_counts": dict(Counter(r["kind"] for r in audited)),
        "suspicious_removals": sum(1 for r in audited if r["suspicious"]),
    }
