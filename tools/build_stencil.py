"""Write Visio stencils (.vssx) and test drawings (.vsdx) from the Azure icon SVGs.

Design C: the package is written directly as Open Packaging Conventions XML parts,
with no Visio application. Python standard library only.

The SVG is embedded byte for byte as an image part. [MS-VSDX] 2.2.6 lists the
image formats a shape can show directly (BMP, EMF, GIF, JPEG, PNG, TIFF); SVG is
not one of them, so the shape uses ForeignType="Object" and the SVG part carries
a relationship to a fallback image ([MS-VSDX] ForeignData_Type and "Fallback
Image"). Fallback PNGs come from tools/render_fallbacks.py; without one a
spec-following renderer draws nothing.

Three modes:

  One icon (the prototype): out/Azure-Prototype.vssx and out/Azure-Prototype-test.vsdx
    python tools/build_stencil.py --svg <icon.svg> [--fallback-png <icon.png>]
        [--name "Virtual Machine"] [--category compute] [--icon-set-version V25] [--out-dir out]

  Every icon, one stencil per category: stencils/Azure-<Category>.vssx
    python tools/build_stencil.py --manifest manifest/icons-V25.csv --icons-root <Icons folder>
        --fallback-dir <png folder> [--out-dir stencils]

  The test sample: out/Azure-Sample.vssx and out/Azure-Sample-test.vsdx (labelled grid).
  The sample may mix icon sets: its source_set column names each row's set, and each set
  other than "azure" needs --source-root <name>=<folder>.
    python tools/build_stencil.py --sample manifest/sample-V25.csv --icons-root <Icons folder>
        [--source-root m365-svg=<folder>] [--source-root entra=<folder>]
        --fallback-dir <png folder> [--out-dir out]

In the manifest modes every SVG is checked against its manifest SHA-256 before it
is embedded, and the build stops on a mismatch.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape, quoteattr

# Namespaces and relationship types: [MS-VSDX] section 2.3 (parts) and ISO/IEC 29500-2 (OPC).
NS_VISIO = "http://schemas.microsoft.com/office/visio/2012/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
NS_CT = "http://schemas.openxmlformats.org/package/2006/content-types"

REL_DOCUMENT = "http://schemas.microsoft.com/visio/2010/relationships/document"
REL_MASTERS = "http://schemas.microsoft.com/visio/2010/relationships/masters"
REL_MASTER = "http://schemas.microsoft.com/visio/2010/relationships/master"
REL_PAGES = "http://schemas.microsoft.com/visio/2010/relationships/pages"
REL_PAGE = "http://schemas.microsoft.com/visio/2010/relationships/page"
REL_WINDOWS = "http://schemas.microsoft.com/visio/2010/relationships/windows"
REL_IMAGE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"
REL_CORE = "http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties"
REL_APP = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties"

CT_DRAWING = "application/vnd.ms-visio.drawing.main+xml"  # [MS-VSDX] Document XML Part
CT_STENCIL = "application/vnd.ms-visio.stencil.main+xml"  # as in Microsoft's own .vssx files; see tools/README.md
CT_MASTERS = "application/vnd.ms-visio.masters+xml"
CT_MASTER = "application/vnd.ms-visio.master+xml"
CT_PAGES = "application/vnd.ms-visio.pages+xml"
CT_PAGE = "application/vnd.ms-visio.page+xml"
CT_WINDOWS = "application/vnd.ms-visio.windows+xml"
CT_CORE = "application/vnd.openxmlformats-package.core-properties+xml"
CT_APP = "application/vnd.openxmlformats-officedocument.extended-properties+xml"

XML_DECL = "<?xml version='1.0' encoding='utf-8' ?>\n"
ICON_WIDTH_IN = 0.5  # drawn size of the icon's longer side, in inches; scaling is proportional
UPPERCASE_WORDS = {"ai", "iot"}  # category words written in capitals in stencil file names


@dataclass(frozen=True)
class Icon:
    svg_bytes: bytes
    fallback_png: bytes | None
    name: str
    category: str
    icon_set_version: str
    width_in: float
    height_in: float


# ---------- names (shared with make_manifest.py and check_package.py) ----------

def name_from_file(svg_path: Path | str) -> str:
    """'10021-icon-service-Virtual-Machine.svg' -> 'Virtual Machine'. Tolerates a space before the dash."""
    stem = re.sub(r"^\d+\s*-icon-service-", "", Path(svg_path).stem)
    return stem.replace("-", " ").strip()


def icon_id(svg_path: Path | str) -> str:
    """The leading number of the file name: '00330-icon-service-Workspaces.svg' -> '00330'."""
    match = re.match(r"^(\d+)", Path(svg_path).name)
    return match.group(1) if match else Path(svg_path).stem


def stencil_stem(category: str) -> str:
    """'ai + machine learning' -> 'Azure-AI-Machine-Learning'."""
    words = re.findall(r"[A-Za-z0-9]+", category)
    return "Azure-" + "-".join(w.upper() if w.lower() in UPPERCASE_WORDS else w.capitalize() for w in words)


def read_manifest(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


# ---------- icon loading ----------

def svg_aspect(svg_bytes: bytes) -> float:
    """Height / width from the SVG viewBox (or width/height). Used only to keep scaling proportional."""
    root = ET.fromstring(svg_bytes)
    view_box = root.get("viewBox")
    if view_box:
        _, _, w, h = (float(v) for v in view_box.replace(",", " ").split())
    else:
        w = float(re.sub(r"[a-z%]+$", "", root.get("width", "1")))
        h = float(re.sub(r"[a-z%]+$", "", root.get("height", "1")))
    return h / w


def make_icon(svg_bytes: bytes, fallback: bytes | None, name: str, category: str, version: str) -> Icon:
    aspect = svg_aspect(svg_bytes)
    width, height = (ICON_WIDTH_IN, ICON_WIDTH_IN * aspect) if aspect <= 1 else (ICON_WIDTH_IN / aspect, ICON_WIDTH_IN)
    if fallback is not None and not fallback.startswith(b"\x89PNG\r\n\x1a\n"):
        raise SystemExit(f"fallback for {name} is not a PNG file")
    return Icon(svg_bytes, fallback, name, category, version, width, height)


def svg_path(row: dict[str, str], roots: dict[str, Path]) -> Path:
    """Where a manifest row's SVG is. Rows without a source_set column come from the Azure set ('azure')."""
    return roots[row.get("source_set") or "azure"] / row["category"] / row["file_name"]


def fallback_path(fallback_dir: Path, row: dict[str, str]) -> Path:
    """Where render_fallbacks.py writes a row's PNG."""
    folder = fallback_dir / row["source_set"] if row.get("source_set") else fallback_dir
    return folder / row["category"] / (Path(row["file_name"]).stem + ".png")


def parse_roots(azure_root: str | None, extra: list[str] | None) -> dict[str, Path]:
    """--icons-root is the Azure set; --source-root name=path adds another set (sample mode)."""
    roots = {"azure": Path(azure_root)} if azure_root else {}
    for item in extra or []:
        name, _, path = item.partition("=")
        if not path:
            raise SystemExit(f"--source-root needs name=path, got {item!r}")
        roots[name] = Path(path)
    return roots


def icons_from_rows(rows: list[dict[str, str]], roots: dict[str, Path], fallback_dir: Path | None,
                    version: str) -> tuple[list[Icon], list[str]]:
    """Load the rows' SVGs, verifying each against its manifest SHA-256. Returns icons and the names lacking a PNG.

    The icon-set version in shape data is the row's icon_set_version when it has one (sample mode), else `version`.
    """
    icons, no_png = [], []
    for row in rows:
        label = f"{row.get('source_set') or 'azure'}:{row['category']}/{row['file_name']}"
        svg_bytes = svg_path(row, roots).read_bytes()
        if hashlib.sha256(svg_bytes).hexdigest() != row["sha256"]:
            raise SystemExit(f"SHA-256 mismatch for {label}: the icon differs from the manifest")
        png = fallback_path(fallback_dir, row) if fallback_dir else None
        fallback = png.read_bytes() if png and png.is_file() else None
        if fallback is None:
            no_png.append(label)
        icons.append(make_icon(svg_bytes, fallback, row["master_name"], row["category"],
                               row.get("icon_set_version") or version))
    return icons, no_png


# ---------- OPC plumbing ----------

def relationships(rels: list[tuple[str, str, str]]) -> str:
    body = "".join(f"<Relationship Id={quoteattr(i)} Type={quoteattr(t)} Target={quoteattr(target)}/>"
                   for i, t, target in rels)
    return f"{XML_DECL}<Relationships xmlns={quoteattr(NS_RELS)}>{body}</Relationships>"


def content_types(overrides: dict[str, str], has_png: bool) -> str:
    defaults = [("rels", "application/vnd.openxmlformats-package.relationships+xml"),
                ("xml", "application/xml"), ("svg", "image/svg+xml")]
    if has_png:
        defaults.append(("png", "image/png"))
    body = "".join(f"<Default Extension={quoteattr(e)} ContentType={quoteattr(c)}/>" for e, c in defaults)
    body += "".join(f"<Override PartName={quoteattr(p)} ContentType={quoteattr(c)}/>" for p, c in overrides.items())
    return f"{XML_DECL}<Types xmlns={quoteattr(NS_CT)}>{body}</Types>"


def cell(name: str, value: object, formula: str | None = None, unit: str | None = None) -> str:
    attrs = f"N={quoteattr(name)} V={quoteattr(str(value))}"
    if unit:
        attrs += f" U={quoteattr(unit)}"
    if formula:
        attrs += f" F={quoteattr(formula)}"
    return f"<Cell {attrs}/>"


# ---------- Visio parts ----------

def document_xml() -> str:
    """VisioDocument with the minimum stylesheet a shape can point at (style 0)."""
    style0 = ("<StyleSheet ID='0' NameU='No Style' Name='No Style' IsCustomName='0' IsCustomNameU='0'>"
              + cell("EnableLineProps", 1) + cell("EnableFillProps", 1) + cell("EnableTextProps", 1)
              + cell("LineWeight", 0.01041666666666667) + cell("LineColor", 0) + cell("LinePattern", 1)
              + cell("FillForegnd", 1) + cell("FillBkgnd", 0) + cell("FillPattern", 1)
              + "</StyleSheet>")
    return (f"{XML_DECL}<VisioDocument xmlns={quoteattr(NS_VISIO)} xmlns:r={quoteattr(NS_R)} xml:space='preserve'>"
            "<DocumentSettings TopPage='0' DefaultTextStyle='0' DefaultLineStyle='0' DefaultFillStyle='0'"
            " DefaultGuideStyle='0'><GlueSettings>9</GlueSettings><SnapSettings>65847</SnapSettings>"
            "<SnapExtensions>34</SnapExtensions><DynamicGridEnabled>0</DynamicGridEnabled>"
            "<ProtectStyles>0</ProtectStyles><ProtectShapes>0</ProtectShapes><ProtectMasters>0</ProtectMasters>"
            "<ProtectBkgnds>0</ProtectBkgnds></DocumentSettings>"
            "<Colors><ColorEntry IX='0' RGB='#000000'/><ColorEntry IX='1' RGB='#FFFFFF'/></Colors>"
            "<FaceNames><FaceName NameU='Calibri' UnicodeRanges='-536859905 -1073732485 9 0'"
            " CharSets='536871423 0' Panose='2 15 5 2 2 2 4 3 2 4' Flags='325'/></FaceNames>"
            f"<StyleSheets>{style0}</StyleSheets></VisioDocument>")


def shape_data(icon: Icon) -> str:
    rows = [("ServiceName", "Service name", icon.name),
            ("Category", "Category", icon.category),
            ("IconSetVersion", "Icon-set version", icon.icon_set_version)]
    body = "".join(f"<Row N={quoteattr(n)}>" + cell("Value", v, unit="STR") + cell("Label", label)
                   + cell("Type", 0) + "</Row>" for n, label, v in rows)
    return f"<Section N='Property'>{body}</Section>"


def master_shape_xml(icon: Icon) -> str:
    """The foreign (image) shape inside the master. Aspect ratio is locked: proportional scaling only."""
    w, h = icon.width_in, icon.height_in
    cells = (cell("PinX", w / 2, "Width*0.5") + cell("PinY", h / 2, "Height*0.5")
             + cell("Width", w) + cell("Height", h)
             + cell("LocPinX", w / 2, "Width*0.5") + cell("LocPinY", h / 2, "Height*0.5")
             + cell("Angle", 0) + cell("FlipX", 0) + cell("FlipY", 0) + cell("ResizeMode", 0)
             + cell("LockAspect", 1) + cell("LockRotate", 1) + cell("LockFlipX", 1) + cell("LockFlipY", 1)
             + cell("LockCrop", 1)
             + cell("ImgOffsetX", 0, "ImgWidth*0") + cell("ImgOffsetY", 0, "ImgHeight*0")
             + cell("ImgWidth", w, "Width*1") + cell("ImgHeight", h, "Height*1")
             + cell("LinePattern", 0) + cell("FillPattern", 0))
    geometry = ("<Section N='Geometry' IX='0'>" + cell("NoFill", 1) + cell("NoLine", 1)
                + cell("NoShow", 0) + cell("NoSnap", 0)
                + "<Row T='RelMoveTo' IX='1'>" + cell("X", 0) + cell("Y", 0) + "</Row>"
                + "<Row T='RelLineTo' IX='2'>" + cell("X", 1) + cell("Y", 0) + "</Row>"
                + "<Row T='RelLineTo' IX='3'>" + cell("X", 1) + cell("Y", 1) + "</Row>"
                + "<Row T='RelLineTo' IX='4'>" + cell("X", 0) + cell("Y", 1) + "</Row>"
                + "<Row T='RelLineTo' IX='5'>" + cell("X", 0) + cell("Y", 0) + "</Row></Section>")
    return (f"<Shape ID='1' Type='Foreign' LineStyle='0' FillStyle='0' TextStyle='0'"
            f" NameU={quoteattr(icon.name)} Name={quoteattr(icon.name)}>"
            f"{cells}{shape_data(icon)}{geometry}"
            "<ForeignData ForeignType='Object'><Rel r:id='rId1'/></ForeignData></Shape>")


def master_xml(icon: Icon) -> str:
    return (f"{XML_DECL}<MasterContents xmlns={quoteattr(NS_VISIO)} xmlns:r={quoteattr(NS_R)} xml:space='preserve'>"
            f"<Shapes>{master_shape_xml(icon)}</Shapes></MasterContents>")


def master_ids(icon: Icon) -> tuple[str, str]:
    """Deterministic GUIDs from the icon's identity, so rebuilds produce the same master IDs."""
    base_id = "{" + str(uuid.uuid5(uuid.NAMESPACE_URL, f"azure-icons/{icon.category}/{icon.name}")).upper() + "}"
    unique_id = "{" + str(uuid.uuid5(uuid.NAMESPACE_URL,
                                     f"azure-icons/{icon.icon_set_version}/{icon.category}/{icon.name}")).upper() + "}"
    return base_id, unique_id


def master_entry_xml(icon: Icon, master_id: int) -> str:
    base_id, unique_id = master_ids(icon)
    # PageSheet cells and units as in Microsoft's own icon stencils (see tools/README.md, format reference).
    page_sheet = ("<PageSheet LineStyle='0' FillStyle='0' TextStyle='0'>"
                  + cell("PageWidth", icon.width_in, unit="IN") + cell("PageHeight", icon.height_in, unit="IN")
                  + cell("PageScale", 1, unit="IN") + cell("DrawingScale", 1, unit="IN_F")
                  + cell("DrawingSizeType", 4) + cell("DrawingScaleType", 0) + cell("DrawingResizeType", 1)
                  + "</PageSheet>")
    return (f"<Master ID='{master_id}' NameU={quoteattr(icon.name)} IsCustomNameU='1'"
            f" Name={quoteattr(icon.name)} IsCustomName='1'"
            f" BaseID={quoteattr(base_id)} UniqueID={quoteattr(unique_id)} MatchByName='0'"
            f" IconSize='1' PatternFlags='0' Prompt='' Hidden='0' IconUpdate='1' AlignName='2' MasterType='2'>"
            f"{page_sheet}<Rel r:id='rId{master_id}'/></Master>")


def masters_xml(icons: list[Icon]) -> str:
    body = "".join(master_entry_xml(icon, i) for i, icon in enumerate(icons, 1))
    return (f"{XML_DECL}<Masters xmlns={quoteattr(NS_VISIO)} xmlns:r={quoteattr(NS_R)} xml:space='preserve'>"
            f"{body}</Masters>")


def pages_xml() -> str:
    page_sheet = ("<PageSheet LineStyle='0' FillStyle='0' TextStyle='0'>"
                  + cell("PageWidth", 8.5) + cell("PageHeight", 11) + cell("PageScale", 1, unit="IN_F")
                  + cell("DrawingScale", 1, unit="IN_F") + cell("DrawingSizeType", 0) + "</PageSheet>")
    return (f"{XML_DECL}<Pages xmlns={quoteattr(NS_VISIO)} xmlns:r={quoteattr(NS_R)} xml:space='preserve'>"
            f"<Page ID='0' NameU='Page-1' Name='Page-1'>{page_sheet}<Rel r:id='rId1'/></Page></Pages>")


def instance_xml(icon: Icon, shape_id: int, master_id: int, pin_x: float, pin_y: float) -> str:
    """One instance of a master; everything else (image, shape data) is inherited from the master."""
    return (f"<Shape ID='{shape_id}' NameU={quoteattr(icon.name)} Name={quoteattr(icon.name)} Type='Foreign'"
            f" Master='{master_id}'>" + cell("PinX", pin_x) + cell("PinY", pin_y) + "</Shape>")


def label_xml(text: str, shape_id: int, pin_x: float, pin_y: float) -> str:
    """A plain text box (no geometry) holding the icon's name, 6 pt."""
    w, h = 1.3, 0.35
    cells = (cell("PinX", pin_x) + cell("PinY", pin_y) + cell("Width", w) + cell("Height", h)
             + cell("LocPinX", w / 2, "Width*0.5") + cell("LocPinY", h / 2, "Height*0.5")
             + cell("LinePattern", 0) + cell("FillPattern", 0))
    character = "<Section N='Character'><Row IX='0'>" + cell("Size", 0.08333333333333333, unit="PT") + "</Row></Section>"
    return (f"<Shape ID='{shape_id}' Type='Shape' LineStyle='0' FillStyle='0' TextStyle='0'>"
            f"{cells}{character}<Text>{escape(text)}</Text></Shape>")


def page_xml(icons: list[Icon], labelled: bool) -> str:
    """One instance of each master. One icon: centred, as the prototype. Several: a labelled grid."""
    if not labelled:
        shapes = "".join(instance_xml(icon, i, i, 4.25, 5.5) for i, icon in enumerate(icons, 1))
    else:
        columns, step_x, step_y, left, top = 5, 1.5, 1.2, 1.25, 10.2
        parts, shape_id = [], 1
        for i, icon in enumerate(icons):
            x, y = left + (i % columns) * step_x, top - (i // columns) * step_y
            parts.append(instance_xml(icon, shape_id, i + 1, x, y))
            parts.append(label_xml(icon.name, shape_id + 1, x, y - 0.48))
            shape_id += 2
        shapes = "".join(parts)
    return (f"{XML_DECL}<PageContents xmlns={quoteattr(NS_VISIO)} xmlns:r={quoteattr(NS_R)} xml:space='preserve'>"
            f"<Shapes>{shapes}</Shapes></PageContents>")


def windows_xml() -> str:
    return (f"{XML_DECL}<Windows ClientWidth='1600' ClientHeight='900' xmlns={quoteattr(NS_VISIO)}"
            f" xmlns:r={quoteattr(NS_R)} xml:space='preserve'>"
            "<Window ID='0' WindowType='Drawing' WindowState='1073741824' WindowLeft='0' WindowTop='0'"
            " WindowWidth='1600' WindowHeight='900' ContainerType='Page' Page='0' ViewScale='1'"
            " ViewCenterX='4.25' ViewCenterY='5.5'><ShowRulers>1</ShowRulers><ShowGrid>1</ShowGrid>"
            "<ShowPageBreaks>0</ShowPageBreaks><ShowGuides>1</ShowGuides><ShowConnectionPoints>1</ShowConnectionPoints>"
            "<GlueSettings>9</GlueSettings><SnapSettings>65847</SnapSettings><SnapExtensions>34</SnapExtensions>"
            "<SnapAngles/><DynamicGridEnabled>1</DynamicGridEnabled><TabSplitterPos>0.5</TabSplitterPos>"
            "</Window></Windows>")


def core_xml(title: str, subject: str) -> str:
    return (f"{XML_DECL}<cp:coreProperties xmlns:cp='http://schemas.openxmlformats.org/package/2006/metadata/core-properties'"
            " xmlns:dc='http://purl.org/dc/elements/1.1/' xmlns:dcterms='http://purl.org/dc/terms/'"
            " xmlns:xsi='http://www.w3.org/2001/XMLSchema-instance'>"
            f"<dc:title>{escape(title)}</dc:title><dc:subject>{escape(subject)}</dc:subject>"
            "</cp:coreProperties>")


def app_xml() -> str:
    return (f"{XML_DECL}<Properties xmlns='http://schemas.openxmlformats.org/officeDocument/2006/extended-properties'"
            " xmlns:vt='http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes'>"
            "<Application>build_stencil.py</Application><Template></Template><DocSecurity>0</DocSecurity>"
            "</Properties>")


# ---------- package assembly ----------

def master_parts(icons: list[Icon]) -> tuple[dict[str, bytes | str], dict[str, str]]:
    """Masters, each master, its embedded SVG (image{2n-1}.svg) and fallback (image{2n}.png): same in both files."""
    parts: dict[str, bytes | str] = {
        "visio/masters/masters.xml": masters_xml(icons),
        "visio/masters/_rels/masters.xml.rels": relationships(
            [(f"rId{i}", REL_MASTER, f"master{i}.xml") for i in range(1, len(icons) + 1)]),
    }
    overrides = {"/visio/masters/masters.xml": CT_MASTERS}
    for i, icon in enumerate(icons, 1):
        svg, png = f"image{2 * i - 1}.svg", f"image{2 * i}.png"
        parts[f"visio/masters/master{i}.xml"] = master_xml(icon)
        parts[f"visio/masters/_rels/master{i}.xml.rels"] = relationships([("rId1", REL_IMAGE, f"../media/{svg}")])
        parts[f"visio/media/{svg}"] = icon.svg_bytes
        if icon.fallback_png is not None:
            parts[f"visio/media/{png}"] = icon.fallback_png
            parts[f"visio/media/_rels/{svg}.rels"] = relationships([("rId1", REL_IMAGE, png)])
        overrides[f"/visio/masters/master{i}.xml"] = CT_MASTER
    return parts, overrides


def write_package(path: Path, parts: dict[str, bytes | str], overrides: dict[str, str], has_png: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types(overrides, has_png))
        for name, data in parts.items():
            zf.writestr(name, data.encode("utf-8") if isinstance(data, str) else data)


def package_head(title: str, subject: str, document_rels: list[tuple[str, str, str]]) -> dict[str, bytes | str]:
    return {
        "_rels/.rels": relationships([("rId1", REL_DOCUMENT, "visio/document.xml"),
                                      ("rId2", REL_CORE, "docProps/core.xml"),
                                      ("rId3", REL_APP, "docProps/app.xml")]),
        "docProps/core.xml": core_xml(title, subject),
        "docProps/app.xml": app_xml(),
        "visio/document.xml": document_xml(),
        "visio/_rels/document.xml.rels": relationships(document_rels),
    }


def stencil_pages_xml() -> str:
    """One page with no page part, as Microsoft's own stencils carry."""
    page_sheet = ("<PageSheet LineStyle='0' FillStyle='0' TextStyle='0'>"
                  + cell("PageWidth", 8.5) + cell("PageHeight", 11) + cell("PageScale", 1, unit="IN_F")
                  + cell("DrawingScale", 1, unit="IN_F") + cell("DrawingSizeType", 0) + "</PageSheet>")
    return (f"{XML_DECL}<Pages xmlns={quoteattr(NS_VISIO)} xmlns:r={quoteattr(NS_R)} xml:space='preserve'>"
            f"<Page ID='0' NameU='Page-1' Name='Page-1'>{page_sheet}</Page></Pages>")


def stencil_windows_xml() -> str:
    """An empty window list, as Microsoft's own stencils carry."""
    return (f"{XML_DECL}<Windows ClientWidth='0' ClientHeight='0' xmlns={quoteattr(NS_VISIO)}"
            f" xmlns:r={quoteattr(NS_R)} xml:space='preserve'/>")


def build_stencil(icons: list[Icon], path: Path, title: str, subject: str) -> None:
    # Same document relationships as Microsoft's stencils (masters, pages, windows); no theme part.
    parts = package_head(title, subject, [("rId1", REL_MASTERS, "masters/masters.xml"),
                                          ("rId2", REL_PAGES, "pages/pages.xml"),
                                          ("rId3", REL_WINDOWS, "windows.xml")])
    parts["visio/pages/pages.xml"] = stencil_pages_xml()
    parts["visio/windows.xml"] = stencil_windows_xml()
    masters, master_overrides = master_parts(icons)
    parts.update(masters)
    overrides = {"/visio/document.xml": CT_STENCIL, **master_overrides, "/visio/pages/pages.xml": CT_PAGES,
                 "/visio/windows.xml": CT_WINDOWS, "/docProps/core.xml": CT_CORE, "/docProps/app.xml": CT_APP}
    write_package(path, parts, overrides, any(i.fallback_png for i in icons))


def build_drawing(icons: list[Icon], path: Path, title: str, subject: str, labelled: bool) -> None:
    parts = package_head(title, subject, [("rId1", REL_MASTERS, "masters/masters.xml"),
                                          ("rId2", REL_PAGES, "pages/pages.xml"),
                                          ("rId3", REL_WINDOWS, "windows.xml")])
    parts.update({
        "visio/windows.xml": windows_xml(),
        "visio/pages/pages.xml": pages_xml(),
        "visio/pages/_rels/pages.xml.rels": relationships([("rId1", REL_PAGE, "page1.xml")]),
        "visio/pages/page1.xml": page_xml(icons, labelled),
        "visio/pages/_rels/page1.xml.rels": relationships(
            [(f"rId{i}", REL_MASTER, f"../masters/master{i}.xml") for i in range(1, len(icons) + 1)]),
    })
    masters, master_overrides = master_parts(icons)
    parts.update(masters)
    overrides = {"/visio/document.xml": CT_DRAWING, **master_overrides, "/visio/pages/pages.xml": CT_PAGES,
                 "/visio/pages/page1.xml": CT_PAGE, "/visio/windows.xml": CT_WINDOWS,
                 "/docProps/core.xml": CT_CORE, "/docProps/app.xml": CT_APP}
    write_package(path, parts, overrides, any(i.fallback_png for i in icons))


# ---------- modes ----------

SUBJECT = "Azure architecture icons (Microsoft), resized proportionally only; see stencils/NOTICE.md"


def run_single(args: argparse.Namespace) -> None:
    svg_path = Path(args.svg)
    fallback = Path(args.fallback_png).read_bytes() if args.fallback_png else None
    icon = make_icon(svg_path.read_bytes(), fallback, args.name or name_from_file(svg_path),
                     args.category, args.icon_set_version)
    out = Path(args.out_dir or "out")
    subject = "Azure architecture icons (Microsoft), design C prototype"
    build_stencil([icon], out / "Azure-Prototype.vssx", "Azure prototype stencil", subject)
    build_drawing([icon], out / "Azure-Prototype-test.vsdx", "Azure prototype test drawing", subject, labelled=False)
    if fallback is None:
        print("warning: no --fallback-png; renderers that follow [MS-VSDX] will show nothing for the shape")
    print(f"wrote {out / 'Azure-Prototype.vssx'} and {out / 'Azure-Prototype-test.vsdx'} (master: {icon.name})")


def report_missing_png(no_png: list[str]) -> None:
    if no_png:
        print(f"warning: {len(no_png)} icon(s) have no fallback PNG and are embedded without one:")
        for item in no_png:
            print(f"  {item}")


def run_categories(args: argparse.Namespace) -> None:
    rows = read_manifest(Path(args.manifest))
    out = Path(args.out_dir or "stencils")
    fallback_dir = Path(args.fallback_dir) if args.fallback_dir else None
    all_missing = []
    for category in sorted({r["category"] for r in rows}):
        cat_rows = [r for r in rows if r["category"] == category]
        icons, no_png = icons_from_rows(cat_rows, parse_roots(args.icons_root, None), fallback_dir, args.icon_set_version)
        path = out / f"{stencil_stem(category)}.vssx"
        build_stencil(icons, path, f"Azure icons: {category} ({args.icon_set_version})", SUBJECT)
        all_missing += no_png
        print(f"wrote {path} ({len(icons)} masters)")
    report_missing_png(all_missing)


def run_sample(args: argparse.Namespace) -> None:
    rows = read_manifest(Path(args.sample))
    out = Path(args.out_dir or "out")
    fallback_dir = Path(args.fallback_dir) if args.fallback_dir else None
    icons, no_png = icons_from_rows(rows, parse_roots(args.icons_root, args.source_root), fallback_dir,
                                    args.icon_set_version)
    names = [i.name for i in icons]
    if len(set(names)) != len(names):
        raise SystemExit("sample master names are not unique")
    title = f"Azure icons: test sample ({args.icon_set_version})"
    build_stencil(icons, out / "Azure-Sample.vssx", title, SUBJECT)
    build_drawing(icons, out / "Azure-Sample-test.vsdx", title + ", test drawing", SUBJECT, labelled=True)
    print(f"wrote {out / 'Azure-Sample.vssx'} and {out / 'Azure-Sample-test.vsdx'} ({len(icons)} masters)")
    report_missing_png(no_png)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--svg", help="one icon SVG, embedded unchanged (prototype mode)")
    mode.add_argument("--manifest", help="manifest CSV: one stencil per category")
    mode.add_argument("--sample", help="sample CSV: one stencil and a labelled test drawing")
    parser.add_argument("--fallback-png", help="prototype mode: PNG rendering of the same icon")
    parser.add_argument("--name", help="prototype mode: master name (default: from the file name)")
    parser.add_argument("--category", default="compute", help="prototype mode: category")
    parser.add_argument("--icons-root", help="manifest modes: the folder holding the category folders")
    parser.add_argument("--source-root", action="append", metavar="NAME=PATH",
                        help="sample mode: root of another icon set named in the sample's source_set column")
    parser.add_argument("--fallback-dir", help="manifest modes: PNGs from render_fallbacks.py")
    parser.add_argument("--icon-set-version", default="V25")
    parser.add_argument("--out-dir", help="default: out (prototype, sample) or stencils (manifest)")
    args = parser.parse_args()
    if (args.manifest or args.sample) and not args.icons_root:
        parser.error("--icons-root is required with --manifest or --sample")
    if args.svg:
        run_single(args)
    elif args.manifest:
        run_categories(args)
    else:
        run_sample(args)


if __name__ == "__main__":
    main()
