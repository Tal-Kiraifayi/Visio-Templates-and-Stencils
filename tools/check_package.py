"""Check a Visio package (.vsdx/.vssx) without Visio. Python standard library only.

Checks (each prints PASS or FAIL; exit code 1 on any FAIL):
  1. the zip opens and every member's CRC is good
  2. every .xml and .rels part is well-formed XML
  3. every part has a content type ([Content_Types].xml Default or Override)
  4. every internal relationship target exists in the package
  5. every <Rel r:id> in a Visio part resolves to a relationship of that part
  6. (with --svg) every embedded .svg part is byte-identical to the source (SHA-256)
  7. (with --manifest) the masters match the manifest rows for that package:
     a stencil named Azure-<Category>.vssx is held to its category's rows, any other
     package (the sample) to every row of the manifest given. Proves: master count
     equals the row count, no missing or extra names, each master's embedded SVG
     (reached through its relationships) matches the row's SHA-256, each SVG has a
     PNG fallback, shape data Category equals the row's category, and the five
     locks (aspect, rotate, flip X and Y, crop) are set. When stencils for any
     category are checked, every manifest category must have one.

Usage:
    python tools/check_package.py <package> [<package> ...] [--svg <icon.svg>] [--manifest <csv>]
"""

from __future__ import annotations

import argparse
import hashlib
import posixpath
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from build_stencil import read_manifest, stencil_stem

NS_RELS = "{http://schemas.openxmlformats.org/package/2006/relationships}"
NS_CT = "{http://schemas.openxmlformats.org/package/2006/content-types}"
NS_R_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
NS_VISIO = "{http://schemas.microsoft.com/office/visio/2012/main}"


def rels_part_for(part: str) -> str:
    folder, name = posixpath.split(part)
    return posixpath.join(folder, "_rels", name + ".rels")


def source_of(rels_part: str) -> str:
    """'visio/_rels/document.xml.rels' -> 'visio/document.xml'; '_rels/.rels' -> '' (the package)."""
    folder, name = posixpath.split(rels_part)
    return posixpath.join(posixpath.dirname(folder), name[: -len(".rels")])


def extension(part: str) -> str:
    """OPC extension: text after the last dot of the file name ('_rels/.rels' -> 'rels')."""
    name = posixpath.basename(part)
    return name.rsplit(".", 1)[1].lower() if "." in name else ""


def resolve(source: str, target: str) -> str:
    if target.startswith("/"):
        return target.lstrip("/")
    return posixpath.normpath(posixpath.join(posixpath.dirname(source), target))


def check(path: Path, svg_sha: str | None) -> list[tuple[str, bool, str]]:
    results: list[tuple[str, bool, str]] = []
    try:
        zf = zipfile.ZipFile(path)
        bad = zf.testzip()
        results.append(("zip opens, CRCs good", bad is None, f"bad member: {bad}" if bad else f"{len(zf.namelist())} members"))
    except zipfile.BadZipFile as exc:
        return [("zip opens", False, str(exc))]
    names = [n for n in zf.namelist() if not n.endswith("/")]

    parsed: dict[str, ET.Element] = {}
    errors = []
    for n in names:
        if n.endswith((".xml", ".rels")):
            try:
                parsed[n] = ET.fromstring(zf.read(n))
            except ET.ParseError as exc:
                errors.append(f"{n}: {exc}")
    results.append(("XML parts well-formed", not errors, "; ".join(errors) or f"{len(parsed)} XML parts"))

    ct = parsed.get("[Content_Types].xml")
    if ct is None:
        results.append(("content types", False, "[Content_Types].xml missing"))
    else:
        defaults = {d.get("Extension", "").lower() for d in ct.iter(NS_CT + "Default")}
        overrides = {o.get("PartName", "").lstrip("/").lower() for o in ct.iter(NS_CT + "Override")}
        missing = [n for n in names if n != "[Content_Types].xml"
                   and n.lower() not in overrides and extension(n) not in defaults]
        dangling = [o for o in overrides if o not in {n.lower() for n in names}]
        results.append(("every part has a content type", not missing,
                        f"missing: {missing}" if missing else f"{len(names) - 1} parts typed"))
        results.append(("no override names a missing part", not dangling, f"dangling: {dangling}" if dangling else "ok"))

    rel_ids: dict[str, set[str]] = {}
    broken = []
    count = 0
    for n in names:
        if not n.endswith(".rels"):
            continue
        src = source_of(n)
        rel_ids[src] = set()
        for rel in parsed[n].iter(NS_RELS + "Relationship"):
            rel_ids[src].add(rel.get("Id"))
            if rel.get("TargetMode") == "External":
                continue
            count += 1
            target = resolve(src, rel.get("Target", ""))
            if target not in names:
                broken.append(f"{n} -> {rel.get('Target')} ({target})")
    results.append(("every relationship target exists", not broken, "; ".join(broken) or f"{count} relationships"))

    unresolved = []
    for n, root in parsed.items():
        for rel in root.iter(NS_VISIO + "Rel"):
            rid = rel.get(NS_R_ID)
            if rid not in rel_ids.get(n, set()):
                unresolved.append(f"{n}: {rid}")
    results.append(("every <Rel r:id> resolves", not unresolved, "; ".join(unresolved) or "ok"))

    if svg_sha:
        svgs = [n for n in names if n.lower().endswith(".svg")]
        mismatched = [n for n in svgs if hashlib.sha256(zf.read(n)).hexdigest() != svg_sha]
        ok = bool(svgs) and not mismatched
        results.append(("embedded SVG equals source SHA-256", ok,
                        f"mismatch: {mismatched}" if mismatched else (f"{len(svgs)} SVG part(s), sha256 {svg_sha}" if svgs else "no SVG part")))
    return results


LOCKS = ("LockAspect", "LockRotate", "LockFlipX", "LockFlipY", "LockCrop")


def rel_targets(zf: zipfile.ZipFile, part: str) -> dict[str, str]:
    """Relationship id -> resolved target part, for one part."""
    rels = rels_part_for(part)
    if rels not in zf.namelist():
        return {}
    root = ET.fromstring(zf.read(rels))
    return {r.get("Id"): resolve(part, r.get("Target", "")) for r in root.iter(NS_RELS + "Relationship")}


def expected_rows(path: Path, rows: list[dict[str, str]]) -> tuple[str, list[dict[str, str]]]:
    by_stem = {stencil_stem(r["category"]): r["category"] for r in rows}
    category = by_stem.get(path.stem)
    if category is None:
        return "whole manifest", rows
    return category, [r for r in rows if r["category"] == category]


def check_manifest(path: Path, rows: list[dict[str, str]]) -> tuple[list[tuple[str, bool, str]], str, int, int]:
    """Results, the scope, the expected count and the master count."""
    scope, want = expected_rows(path, rows)
    zf = zipfile.ZipFile(path)
    masters_part = "visio/masters/masters.xml"
    if masters_part not in zf.namelist():
        return [("masters part present", False, "no visio/masters/masters.xml")], scope, len(want), 0
    master_rels = rel_targets(zf, masters_part)
    masters = []  # (name, master part)
    for m in ET.fromstring(zf.read(masters_part)).iter(NS_VISIO + "Master"):
        rel = m.find(NS_VISIO + "Rel")
        masters.append((m.get("NameU"), master_rels.get(rel.get(NS_R_ID)) if rel is not None else None))

    names = [n for n, _ in masters]
    want_by_name = {r["master_name"]: r for r in want}
    missing = sorted(set(want_by_name) - set(names))
    extra = sorted(set(names) - set(want_by_name))
    dupes = sorted({n for n in names if names.count(n) > 1})
    results = [
        (f"master count equals manifest ({scope})", len(masters) == len(want), f"{len(masters)} masters, {len(want)} rows"),
        ("no missing or extra master names", not (missing or extra or dupes),
         f"missing {missing}; extra {extra}; duplicated {dupes}" if (missing or extra or dupes) else "names match"),
    ]

    sha_bad, no_png, cat_bad, lock_bad = [], [], [], []
    for name, part in masters:
        row = want_by_name.get(name)
        if row is None or part is None or part not in zf.namelist():
            continue
        shape = ET.fromstring(zf.read(part)).find(f".//{NS_VISIO}Shape")
        cells = {c.get("N"): c.get("V") for c in shape.findall(NS_VISIO + "Cell")}
        if any(cells.get(lock) != "1" for lock in LOCKS):
            lock_bad.append(name)
        prop = {r.get("N"): r for r in shape.iter(NS_VISIO + "Row") if r.get("N")}
        cat_cell = prop.get("Category").find(NS_VISIO + "Cell[@N='Value']") if "Category" in prop else None
        if cat_cell is None or cat_cell.get("V") != row["category"]:
            cat_bad.append(name)
        svg = rel_targets(zf, part).get("rId1")
        if svg is None or svg not in zf.namelist() or hashlib.sha256(zf.read(svg)).hexdigest() != row["sha256"]:
            sha_bad.append(name)
            continue
        png = next(iter(rel_targets(zf, svg).values()), None)
        if png is None or png not in zf.namelist() or not zf.read(png).startswith(b"\x89PNG\r\n\x1a\n"):
            no_png.append(name)
    checked = len([n for n, _ in masters if n in want_by_name])
    results += [
        ("each master's SVG matches its manifest SHA-256", not sha_bad, f"mismatch: {sha_bad}" if sha_bad else f"{checked} SVGs match"),
        ("each SVG has a PNG fallback", not no_png, f"missing: {no_png}" if no_png else f"{checked} fallbacks"),
        ("shape data Category equals the manifest", not cat_bad, f"wrong: {cat_bad}" if cat_bad else "ok"),
        ("aspect, rotate, flip and crop locked", not lock_bad, f"unlocked: {lock_bad}" if lock_bad else "ok"),
    ]
    return results, scope, len(want), len(masters)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("packages", nargs="+")
    parser.add_argument("--svg", help="source SVG; embedded SVG parts must match its SHA-256")
    parser.add_argument("--manifest", help="manifest or sample CSV; masters must match its rows (check 7)")
    args = parser.parse_args()
    svg_sha = hashlib.sha256(Path(args.svg).read_bytes()).hexdigest() if args.svg else None
    rows = read_manifest(Path(args.manifest)) if args.manifest else None

    failed = False
    summary = []
    for pkg in args.packages:
        print(f"== {Path(pkg).name}")
        results = check(Path(pkg), svg_sha)
        if rows is not None:
            more, scope, want, have = check_manifest(Path(pkg), rows)
            results += more
            summary.append((Path(pkg).name, scope, want, have))
        for label, ok, detail in results:
            failed |= not ok
            print(f"  {'PASS' if ok else 'FAIL'}  {label}: {detail}")

    if rows is not None:
        checked = {scope for _, scope, _, _ in summary}
        categories = sorted({r["category"] for r in rows})
        if checked & set(categories):
            uncovered = [c for c in categories if c not in checked]
            failed |= bool(uncovered)
            print(f"{'PASS' if not uncovered else 'FAIL'}  every manifest category has a stencil: "
                  + (f"none for {uncovered}" if uncovered else f"{len(categories)} categories"))
        print("\npackage | scope | manifest rows | masters")
        for name, scope, want, have in summary:
            print(f"{name} | {scope} | {want} | {have}")
        print(f"total | | {sum(w for _, _, w, _ in summary)} | {sum(h for _, _, _, h in summary)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
