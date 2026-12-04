"""Review flagged tables by hand (or by Claude in a chat) without an API key.

A table that fails the deterministic quality check can be rearranged by a
person or by Claude looking at the page image. The rearranged table is only
accepted if it passes the same fidelity check as the API path: every token
must come from the table region's text layer, and every text-layer token must
be in the table. Otherwise the cleaned text is left unchanged.

Usage:
    python3 -m pdf_cleaner.table_review list   OUT_DIR/NAME_manifest_DATE.json
    python3 -m pdf_cleaner.table_review export PDF OUT_DIR/NAME_manifest_DATE.json TABLE_ID REVIEW_DIR
    python3 -m pdf_cleaner.table_review apply  OUT_DIR/NAME_manifest_DATE.json TABLE_ID FIXED.md

`export` writes, for one table: page images (PNG) of the table region, the
text layer of the region, and the current markdown. `apply` checks the fixed
markdown table and, if it passes, replaces the table in NAME_cleaned_DATE.txt and
updates the manifest (offsets shift with the new length).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from .tables import Table, fidelity_check, parse_markdown_table, render_block


def _load(manifest_path: Path) -> tuple[dict, Path]:
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = m.get("files") or {}
    if files.get("txt"):
        return m, manifest_path.parent / files["txt"]
    # NAME_manifest_DATE.json -> NAME_cleaned_DATE.txt (or the undated form)
    txt_name = re.sub(r"_manifest(_\d{4}-\d{2}-\d{2})?\.json$", r"_cleaned\1.txt", manifest_path.name)
    return m, manifest_path.parent / txt_name


def _find(m: dict, table_id: str) -> dict:
    for t in m["tables"]:
        if t["id"] == table_id and not t.get("merged_into"):
            return t
    raise SystemExit(f"No table {table_id!r} in the manifest.")


def _block_span(text: str, table_id: str) -> tuple[int, int]:
    m = re.search(r"^\[TABLE " + re.escape(table_id) + r": .*?^\[/TABLE\]$", text, re.M | re.S)
    if not m:
        raise SystemExit(f"Table block {table_id!r} not found in the cleaned text.")
    return m.start(), m.end()


def cmd_list(manifest_path: Path) -> int:
    m, _ = _load(manifest_path)
    flagged = [t for t in m["tables"] if t["quality_issues"] and not t.get("merged_into")]
    if not flagged:
        print("No tables need review.")
        return 0
    for t in flagged:
        print(f"{t['id']}\tpages {','.join(map(str, t['pages']))}\t{t['rows']} rows\tissues: {', '.join(t['quality_issues'])}\tmethod: {t['method']}")
    return 0


def cmd_export(pdf: Path, manifest_path: Path, table_id: str, out: Path) -> int:
    import pdfplumber

    m, txt_path = _load(manifest_path)
    t = _find(m, table_id)
    if not t.get("page_bboxes"):
        raise SystemExit(f"Table {table_id!r} was not flagged, so no review data was kept.")
    out.mkdir(parents=True, exist_ok=True)
    images = []
    with pdfplumber.open(str(pdf)) as doc:
        for i, (pg, bb) in enumerate(t["page_bboxes"], start=1):
            page = doc.pages[pg - 1]
            x0, top, x1, bottom = bb
            crop = page.crop((max(0, x0 - 6), max(0, top - 6), min(page.width, x1 + 6), min(page.height, bottom + 6)))
            img = crop.to_image(resolution=150).original
            path = out / f"{table_id}-part{i}-p{pg}.png"
            img.save(path)
            images.append(path)
    (out / "region_text.txt").write_text(t["region_text"] or "", encoding="utf-8")
    text = txt_path.read_text(encoding="utf-8")
    a, b = _block_span(text, table_id)
    (out / "current.md").write_text(text[a:b] + "\n", encoding="utf-8")
    print(f"Wrote {len(images)} image(s), region_text.txt and current.md to {out}")
    for p in images:
        print(f"  {p}")
    return 0


def cmd_apply(manifest_path: Path, table_id: str, fixed: Path) -> int:
    m, txt_path = _load(manifest_path)
    t = _find(m, table_id)
    parsed = parse_markdown_table(fixed.read_text(encoding="utf-8"))
    if parsed is None:
        print("REJECTED: no markdown pipe table found in the fixed file.")
        return 1
    header, rows = parsed
    region = t.get("region_text") or ""
    notes_and_title = [t["title"]] if t["title"] else []
    text = txt_path.read_text(encoding="utf-8")
    a, b = _block_span(text, table_id)
    old_block = text[a:b]
    # Caption lines between the marker and the pipe table stay as they are.
    old_lines = old_block.splitlines()
    notes = [l for l in old_lines[1:] if not l.startswith("|") and l != "[/TABLE]"]
    ok, detail = fidelity_check(header + [c for r in rows for c in r] + notes_and_title + notes, region)
    if not ok:
        print(f"REJECTED by the fidelity check: {detail}")
        print("The cleaned text was not changed.")
        t["llm_status"] = f"rejected (manual review): {detail}"
        manifest_path.write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8")
        return 1
    new_t = Table(id=table_id, title=t["title"] if t["title"] != "(untitled)" else "", header=header, rows=rows, page=t["pages"][0], notes=notes)
    new_block = render_block(new_t)
    delta = len(new_block) - len(old_block)
    txt_path.write_text(text[:a] + new_block + text[b:], encoding="utf-8")
    _shift_offsets(m, a, delta)
    t.update(
        {
            "column_headers": header,
            "rows": len(rows),
            "method": "reviewed",
            "fidelity": "pass",
            "fidelity_detail": detail,
            "llm_status": "rearranged in review; passed the fidelity check",
        }
    )
    manifest_path.write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"ACCEPTED: {detail}. Table {table_id} replaced in {txt_path.name}.")
    return 0


def _shift_offsets(m: dict, pos: int, delta: int) -> None:
    """Move every recorded offset after `pos` by `delta` characters."""
    if delta == 0:
        return
    for e in m.get("page_map", []):
        if e["start"] > pos:
            e["start"] += delta
        if e["end"] > pos:
            e["end"] += delta
    for key in ("headings", "sections", "history_notes"):
        for e in m.get(key, []):
            if e.get("offset") is not None and e["offset"] > pos:
                e["offset"] += delta
    for t in m.get("tables", []):
        if t.get("offset") is not None and t["offset"] > pos:
            t["offset"] += delta


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m pdf_cleaner.table_review", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list", help="list tables that need review")
    p.add_argument("manifest")
    p = sub.add_parser("export", help="write page images, text layer and current markdown for one table")
    p.add_argument("pdf")
    p.add_argument("manifest")
    p.add_argument("table_id")
    p.add_argument("out")
    p = sub.add_parser("apply", help="check a fixed markdown table and put it in the cleaned text")
    p.add_argument("manifest")
    p.add_argument("table_id")
    p.add_argument("fixed")
    a = ap.parse_args(argv)
    if a.cmd == "list":
        return cmd_list(Path(a.manifest))
    if a.cmd == "export":
        return cmd_export(Path(a.pdf), Path(a.manifest), a.table_id, Path(a.out))
    return cmd_apply(Path(a.manifest), a.table_id, Path(a.fixed))


if __name__ == "__main__":
    sys.exit(main())
