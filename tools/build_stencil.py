"""Write a Visio stencil (.vssx) and a test drawing (.vsdx) holding one icon master.

Design C prototype: the package is written directly as Open Packaging Conventions
XML parts, with no Visio application. Python standard library only.

The SVG is embedded byte for byte as an image part. [MS-VSDX] 2.2.6 lists the
image formats a shape can show directly (BMP, EMF, GIF, JPEG, PNG, TIFF); SVG is
not one of them, so the shape uses ForeignType="Object" and the SVG part carries
a relationship to a fallback image ([MS-VSDX] ForeignData_Type and "Fallback
Image"). Pass --fallback-png to add one; without it a spec-following renderer
draws nothing.

Usage:
    python tools/build_stencil.py --svg <icon.svg> [--fallback-png <icon.png>]
        [--name "Virtual Machine"] [--category compute] [--icon-set-version V25]
        [--out-dir out]
"""

from __future__ import annotations

import argparse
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
CT_STENCIL = "application/vnd.ms-visio.stencil.main+xml"  # not in [MS-VSDX]; hypothesis, see tools/README.md
CT_MASTERS = "application/vnd.ms-visio.masters+xml"
CT_MASTER = "application/vnd.ms-visio.master+xml"
CT_PAGES = "application/vnd.ms-visio.pages+xml"
CT_PAGE = "application/vnd.ms-visio.page+xml"
CT_WINDOWS = "application/vnd.ms-visio.windows+xml"
CT_CORE = "application/vnd.openxmlformats-package.core-properties+xml"
CT_APP = "application/vnd.openxmlformats-officedocument.extended-properties+xml"

XML_DECL = "<?xml version='1.0' encoding='utf-8' ?>\n"
ICON_WIDTH_IN = 0.5  # drawn size of the icon's longer side, in inches; scaling is proportional


@dataclass(frozen=True)
class Icon:
    svg_bytes: bytes
    fallback_png: bytes | None
    name: str
    category: str
    icon_set_version: str
    width_in: float
    height_in: float


def name_from_file(svg_path: Path) -> str:
    """'10021-icon-service-Virtual-Machine.svg' -> 'Virtual Machine'."""
    stem = re.sub(r"^\d+-icon-service-", "", svg_path.stem)
    return stem.replace("-", " ").strip()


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


def load_icon(args: argparse.Namespace) -> Icon:
    svg_path = Path(args.svg)
    svg_bytes = svg_path.read_bytes()
    aspect = svg_aspect(svg_bytes)
    width, height = (ICON_WIDTH_IN, ICON_WIDTH_IN * aspect) if aspect <= 1 else (ICON_WIDTH_IN / aspect, ICON_WIDTH_IN)
    fallback = Path(args.fallback_png).read_bytes() if args.fallback_png else None
    if fallback is not None and not fallback.startswith(b"\x89PNG\r\n\x1a\n"):
        raise SystemExit("--fallback-png is not a PNG file")
    return Icon(svg_bytes, fallback, args.name or name_from_file(svg_path), args.category,
                args.icon_set_version, width, height)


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
             + cell("Angle", 0) + cell("FlipX", 0) + cell("FlipY", 0)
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


def masters_xml(icon: Icon, base_id: str, unique_id: str) -> str:
    page_sheet = ("<PageSheet LineStyle='0' FillStyle='0' TextStyle='0'>"
                  + cell("PageWidth", icon.width_in) + cell("PageHeight", icon.height_in)
                  + cell("PageScale", 1, unit="IN_F") + cell("DrawingScale", 1, unit="IN_F") + "</PageSheet>")
    return (f"{XML_DECL}<Masters xmlns={quoteattr(NS_VISIO)} xmlns:r={quoteattr(NS_R)} xml:space='preserve'>"
            f"<Master ID='1' NameU={quoteattr(icon.name)} Name={quoteattr(icon.name)}"
            f" BaseID={quoteattr(base_id)} UniqueID={quoteattr(unique_id)} MatchByName='0'"
            f" IconSize='1' PatternFlags='0' Prompt='' Hidden='0' IconUpdate='1' AlignName='2' MasterType='2'>"
            f"{page_sheet}<Rel r:id='rId1'/></Master></Masters>")


def pages_xml() -> str:
    page_sheet = ("<PageSheet LineStyle='0' FillStyle='0' TextStyle='0'>"
                  + cell("PageWidth", 8.5) + cell("PageHeight", 11) + cell("PageScale", 1, unit="IN_F")
                  + cell("DrawingScale", 1, unit="IN_F") + cell("DrawingSizeType", 0) + "</PageSheet>")
    return (f"{XML_DECL}<Pages xmlns={quoteattr(NS_VISIO)} xmlns:r={quoteattr(NS_R)} xml:space='preserve'>"
            f"<Page ID='0' NameU='Page-1' Name='Page-1'>{page_sheet}<Rel r:id='rId1'/></Page></Pages>")


def page_xml(icon: Icon) -> str:
    """One instance of master 1; everything else (image, shape data) is inherited from the master."""
    instance = (f"<Shape ID='1' NameU={quoteattr(icon.name)} Name={quoteattr(icon.name)} Type='Foreign' Master='1'>"
                + cell("PinX", 4.25) + cell("PinY", 5.5) + "</Shape>")
    return (f"{XML_DECL}<PageContents xmlns={quoteattr(NS_VISIO)} xmlns:r={quoteattr(NS_R)} xml:space='preserve'>"
            f"<Shapes>{instance}</Shapes></PageContents>")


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


def core_xml(title: str) -> str:
    return (f"{XML_DECL}<cp:coreProperties xmlns:cp='http://schemas.openxmlformats.org/package/2006/metadata/core-properties'"
            " xmlns:dc='http://purl.org/dc/elements/1.1/' xmlns:dcterms='http://purl.org/dc/terms/'"
            " xmlns:xsi='http://www.w3.org/2001/XMLSchema-instance'>"
            f"<dc:title>{escape(title)}</dc:title><dc:subject>Azure architecture icons (Microsoft), design C prototype</dc:subject>"
            "</cp:coreProperties>")


def app_xml() -> str:
    return (f"{XML_DECL}<Properties xmlns='http://schemas.openxmlformats.org/officeDocument/2006/extended-properties'"
            " xmlns:vt='http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes'>"
            "<Application>build_stencil.py</Application><Template></Template><DocSecurity>0</DocSecurity>"
            "</Properties>")


# ---------- package assembly ----------

def common_parts(icon: Icon, base_id: str, unique_id: str) -> dict[str, bytes | str]:
    """Masters, the master, the embedded SVG and its optional fallback: identical in both files."""
    parts: dict[str, bytes | str] = {
        "visio/masters/masters.xml": masters_xml(icon, base_id, unique_id),
        "visio/masters/_rels/masters.xml.rels": relationships([("rId1", REL_MASTER, "master1.xml")]),
        "visio/masters/master1.xml": master_xml(icon),
        "visio/masters/_rels/master1.xml.rels": relationships([("rId1", REL_IMAGE, "../media/image1.svg")]),
        "visio/media/image1.svg": icon.svg_bytes,
    }
    if icon.fallback_png is not None:
        parts["visio/media/image2.png"] = icon.fallback_png
        parts["visio/media/_rels/image1.svg.rels"] = relationships([("rId1", REL_IMAGE, "image2.png")])
    return parts


def write_package(path: Path, parts: dict[str, bytes | str], overrides: dict[str, str], has_png: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types(overrides, has_png))
        for name, data in parts.items():
            zf.writestr(name, data.encode("utf-8") if isinstance(data, str) else data)


def build_stencil(icon: Icon, path: Path, base_id: str, unique_id: str) -> None:
    parts = {
        "_rels/.rels": relationships([("rId1", REL_DOCUMENT, "visio/document.xml"),
                                      ("rId2", REL_CORE, "docProps/core.xml"),
                                      ("rId3", REL_APP, "docProps/app.xml")]),
        "docProps/core.xml": core_xml("Azure prototype stencil"),
        "docProps/app.xml": app_xml(),
        "visio/document.xml": document_xml(),
        "visio/_rels/document.xml.rels": relationships([("rId1", REL_MASTERS, "masters/masters.xml")]),
        **common_parts(icon, base_id, unique_id),
    }
    overrides = {"/visio/document.xml": CT_STENCIL, "/visio/masters/masters.xml": CT_MASTERS,
                 "/visio/masters/master1.xml": CT_MASTER, "/docProps/core.xml": CT_CORE, "/docProps/app.xml": CT_APP}
    write_package(path, parts, overrides, icon.fallback_png is not None)


def build_drawing(icon: Icon, path: Path, base_id: str, unique_id: str) -> None:
    parts = {
        "_rels/.rels": relationships([("rId1", REL_DOCUMENT, "visio/document.xml"),
                                      ("rId2", REL_CORE, "docProps/core.xml"),
                                      ("rId3", REL_APP, "docProps/app.xml")]),
        "docProps/core.xml": core_xml("Azure prototype test drawing"),
        "docProps/app.xml": app_xml(),
        "visio/document.xml": document_xml(),
        "visio/_rels/document.xml.rels": relationships([("rId1", REL_MASTERS, "masters/masters.xml"),
                                                        ("rId2", REL_PAGES, "pages/pages.xml"),
                                                        ("rId3", REL_WINDOWS, "windows.xml")]),
        "visio/windows.xml": windows_xml(),
        "visio/pages/pages.xml": pages_xml(),
        "visio/pages/_rels/pages.xml.rels": relationships([("rId1", REL_PAGE, "page1.xml")]),
        "visio/pages/page1.xml": page_xml(icon),
        "visio/pages/_rels/page1.xml.rels": relationships([("rId1", REL_MASTER, "../masters/master1.xml")]),
        **common_parts(icon, base_id, unique_id),
    }
    overrides = {"/visio/document.xml": CT_DRAWING, "/visio/masters/masters.xml": CT_MASTERS,
                 "/visio/masters/master1.xml": CT_MASTER, "/visio/pages/pages.xml": CT_PAGES,
                 "/visio/pages/page1.xml": CT_PAGE, "/visio/windows.xml": CT_WINDOWS,
                 "/docProps/core.xml": CT_CORE, "/docProps/app.xml": CT_APP}
    write_package(path, parts, overrides, icon.fallback_png is not None)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--svg", required=True, help="icon SVG, embedded unchanged")
    parser.add_argument("--fallback-png", help="PNG rendering of the same icon, used where SVG is not rendered")
    parser.add_argument("--name", help="master name (default: from the file name)")
    parser.add_argument("--category", default="compute")
    parser.add_argument("--icon-set-version", default="V25")
    parser.add_argument("--out-dir", default="out")
    args = parser.parse_args()

    icon = load_icon(args)
    # Deterministic GUIDs from the icon's identity, so rebuilds produce the same master IDs.
    base_id = "{" + str(uuid.uuid5(uuid.NAMESPACE_URL, f"azure-icons/{icon.category}/{icon.name}")).upper() + "}"
    unique_id = "{" + str(uuid.uuid5(uuid.NAMESPACE_URL, f"azure-icons/{icon.icon_set_version}/{icon.category}/{icon.name}")).upper() + "}"
    out = Path(args.out_dir)
    build_stencil(icon, out / "Azure-Prototype.vssx", base_id, unique_id)
    build_drawing(icon, out / "Azure-Prototype-test.vsdx", base_id, unique_id)
    if icon.fallback_png is None:
        print("warning: no --fallback-png; renderers that follow [MS-VSDX] will show nothing for the shape")
    print(f"wrote {out / 'Azure-Prototype.vssx'} and {out / 'Azure-Prototype-test.vsdx'} (master: {icon.name})")


if __name__ == "__main__":
    main()
