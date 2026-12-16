"""Write the icon baseline: one row per SVG (category, file name, master name, SHA-256).

The master name comes from the file name (build_stencil.name_from_file). Where two
files in one category give the same name, each gets its numeric id in brackets,
for example "Workspaces (00330)", so every master name in a stencil is unique.
Python standard library only. Reads the icon files as data; runs nothing from them.

Usage:
    python tools/make_manifest.py --icons-root <Icons folder> --out manifest/icons-V25.csv
"""

from __future__ import annotations

import argparse
import csv
import hashlib
from collections import Counter
from pathlib import Path

from build_stencil import icon_id, name_from_file

FIELDS = ["category", "file_name", "master_name", "sha256"]


def manifest_rows(icons_root: Path) -> list[dict[str, str]]:
    svgs = sorted(icons_root.glob("*/*.svg"), key=lambda p: (p.parent.name, p.name))
    base = {p: name_from_file(p) for p in svgs}
    counts = Counter((p.parent.name, base[p].lower()) for p in svgs)
    rows = []
    for p in svgs:
        name = base[p]
        if counts[(p.parent.name, name.lower())] > 1:
            name = f"{name} ({icon_id(p)})"
        rows.append({"category": p.parent.name, "file_name": p.name, "master_name": name,
                     "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--icons-root", required=True, help="the folder holding the category folders")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    rows = manifest_rows(Path(args.icons_root))
    nested = [p for p in Path(args.icons_root).rglob("*.svg") if p.parent.parent != Path(args.icons_root)]
    if nested:
        raise SystemExit(f"{len(nested)} SVG(s) are not directly in a category folder, for example {nested[0]}")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    for category, n in sorted(Counter(r["category"] for r in rows).items()):
        print(f"{n:5d}  {category}")
    print(f"{len(rows):5d}  total, {len({r['category'] for r in rows})} categories -> {out}")


if __name__ == "__main__":
    main()
