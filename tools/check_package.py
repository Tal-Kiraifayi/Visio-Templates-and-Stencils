"""Check a Visio package (.vsdx/.vssx) without Visio. Python standard library only.

Checks (each prints PASS or FAIL; exit code 1 on any FAIL):
  1. the zip opens and every member's CRC is good
  2. every .xml and .rels part is well-formed XML
  3. every part has a content type ([Content_Types].xml Default or Override)
  4. every internal relationship target exists in the package
  5. every <Rel r:id> in a Visio part resolves to a relationship of that part
  6. (with --svg) every embedded .svg part is byte-identical to the source (SHA-256)

Usage:
    python tools/check_package.py <package> [<package> ...] [--svg <icon.svg>]
"""

from __future__ import annotations

import argparse
import hashlib
import posixpath
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("packages", nargs="+")
    parser.add_argument("--svg", help="source SVG; embedded SVG parts must match its SHA-256")
    args = parser.parse_args()
    svg_sha = hashlib.sha256(Path(args.svg).read_bytes()).hexdigest() if args.svg else None

    failed = False
    for pkg in args.packages:
        print(f"== {Path(pkg).name}")
        for label, ok, detail in check(Path(pkg), svg_sha):
            failed |= not ok
            print(f"  {'PASS' if ok else 'FAIL'}  {label}: {detail}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
