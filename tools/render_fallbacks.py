"""Render each icon's fallback PNG with headless Microsoft Edge, as the prototype did.

For each manifest row, a wrapper page shows the SVG in an <img> sized so the long
side is 256 px and the other side keeps the viewBox ratio (proportional only), on
a transparent background; Edge screenshots it at exactly that size. The result is
checked (PNG signature, width and height from its header). Failures are skipped
and listed, and written to <out-dir>/failures.txt.

This is the one step outside the standard library: it needs Edge (msedge.exe).
The icons are read as data by Edge's image decoder; no script in an SVG loaded
through <img> runs.

Usage:
    python tools/render_fallbacks.py --manifest manifest/icons-V25.csv --icons-root <Icons folder>
        [--source-root <name>=<folder> ...] --out-dir <png folder> [--edge <path to msedge.exe>] [--jobs 6] [--force]
"""

from __future__ import annotations

import argparse
import shutil
import struct
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from html import escape
from pathlib import Path

from build_stencil import fallback_path, parse_roots, read_manifest, svg_aspect, svg_path

LONG_SIDE_PX = 256
EDGE_CANDIDATES = [Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
                   Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")]


def target_size(svg_bytes: bytes) -> tuple[int, int]:
    aspect = svg_aspect(svg_bytes)
    if aspect <= 1:
        return LONG_SIDE_PX, max(1, round(LONG_SIDE_PX * aspect))
    return max(1, round(LONG_SIDE_PX / aspect)), LONG_SIDE_PX


def png_size(data: bytes) -> tuple[int, int] | None:
    if not data.startswith(b"\x89PNG\r\n\x1a\n") or data[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", data[16:24])


def render_one(edge: Path, svg: Path, png: Path, force: bool) -> str | None:
    """Returns None on success, else the reason it failed."""
    try:
        width, height = target_size(svg.read_bytes())
    except Exception as exc:  # unreadable or unparsable SVG
        return f"cannot read size: {exc}"
    if not force and png.is_file() and png_size(png.read_bytes()) == (width, height):
        return None
    png.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        wrapper = Path(tmp) / "wrap.html"
        wrapper.write_text(
            "<!DOCTYPE html><html><head><style>html,body{margin:0;padding:0;background:transparent;"
            "overflow:hidden}img{display:block}</style></head><body>"
            f"<img src=\"{escape(svg.resolve().as_uri())}\" style=\"width:{width}px;height:{height}px\">"
            "</body></html>", encoding="utf-8")
        cmd = [str(edge), "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
               "--force-device-scale-factor=1", f"--user-data-dir={Path(tmp) / 'profile'}",
               "--default-background-color=00000000", f"--window-size={width},{height}",
               f"--screenshot={png.resolve()}", wrapper.as_uri()]
        try:
            subprocess.run(cmd, capture_output=True, timeout=60, check=False)
        except subprocess.TimeoutExpired:
            return "Edge timed out"
    if not png.is_file():
        return "no PNG written"
    size = png_size(png.read_bytes())
    if size != (width, height):
        png.unlink()
        return f"PNG size {size}, expected {(width, height)}"
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--icons-root", required=True)
    parser.add_argument("--source-root", action="append", metavar="NAME=PATH",
                        help="root of another icon set named in a source_set column (sample)")
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--edge", help="path to msedge.exe (default: the standard install locations)")
    parser.add_argument("--jobs", type=int, default=6)
    parser.add_argument("--force", action="store_true", help="re-render PNGs that already exist")
    args = parser.parse_args()

    edge = Path(args.edge) if args.edge else next((p for p in EDGE_CANDIDATES if p.is_file()), None)
    if edge is None and shutil.which("msedge"):
        edge = Path(shutil.which("msedge"))
    if edge is None or not edge.is_file():
        raise SystemExit("Microsoft Edge not found; pass --edge")

    rows = read_manifest(Path(args.manifest))
    roots, out = parse_roots(args.icons_root, args.source_root), Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    jobs = [(f"{r.get('source_set') or 'azure'}:{r['category']}/{r['file_name']}", svg_path(r, roots),
             fallback_path(out, r)) for r in rows]
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = list(pool.map(lambda j: (j[0], render_one(edge, j[1], j[2], args.force)), jobs))
    failures = [(k, why) for k, why in results if why]
    (out / "failures.txt").write_text("".join(f"{k}\t{why}\n" for k, why in failures), encoding="utf-8")
    print(f"rendered {len(results) - len(failures)} of {len(results)}; {len(failures)} failed")
    for k, why in failures:
        print(f"  FAIL {k}: {why}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
