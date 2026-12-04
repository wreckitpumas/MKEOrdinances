"""Build the ordinance-pdf-cleaner Claude skill.

Copies the pdf_cleaner package (with its profiles) into the skill's scripts/
folder and zips the skill as dist/ordinance-pdf-cleaner.skill. The repository
keeps one copy of the source; the skill gets a fresh copy at build time.

Usage: python3 scripts/build_skill.py
"""

import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "ordinance-pdf-cleaner"
BUILD = ROOT / "dist" / "skill-build" / "ordinance-pdf-cleaner"
OUT = ROOT / "dist" / "ordinance-pdf-cleaner.skill"
# web.py is the local browser page; cli/llm stay because the cleaner imports them.
SKIP = {"web.py"}


def main() -> None:
    if BUILD.exists():
        shutil.rmtree(BUILD)
    shutil.copytree(SKILL, BUILD, ignore=shutil.ignore_patterns("evals", "__pycache__", "*.pyc"))
    dest = BUILD / "scripts" / "pdf_cleaner"
    dest.mkdir(parents=True)
    for p in sorted((ROOT / "pdf_cleaner").rglob("*")):
        if "__pycache__" in p.parts or p.name in SKIP or p.suffix not in (".py", ".yaml"):
            continue
        target = dest / p.relative_to(ROOT / "pdf_cleaner")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, target)
    OUT.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(BUILD.rglob("*")):
            if p.is_file():
                zf.write(p, p.relative_to(BUILD.parent).as_posix())
    n = sum(1 for _ in BUILD.rglob("*") if _.is_file())
    print(f"wrote {OUT} ({OUT.stat().st_size // 1024} KB, {n} files); unpacked copy in {BUILD}")


if __name__ == "__main__":
    main()
