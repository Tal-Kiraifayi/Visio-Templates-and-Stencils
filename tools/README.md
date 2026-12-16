# Design C: Azure icons written as Visio stencils without Visio

Status, 2026-12-16: the prototype (one master), every Azure V25 icon as one stencil per category, and a 40-icon test sample. None has been opened in Visio yet.

## Tools

Python 3.10 or later. Everything is standard library except the fallback rendering, which needs Microsoft Edge. The icon zips are downloaded and extracted outside the repository and read as data; nothing in them is run.

| Script | Does |
|---|---|
| `make_manifest.py` | Writes the baseline `manifest/icons-V25.csv`: category, file name, master name, SHA-256 for every SVG. Two files in one category that would give the same master name get their numeric id in brackets, for example "Workspaces (00330)" |
| `render_fallbacks.py` | Makes each icon's fallback PNG with headless Edge, as the prototype did: the SVG in an `<img>` sized to 256 px on the long side, the other side from the viewBox ratio, transparent background. Checks each PNG's size from its header; failures are skipped and listed |
| `build_stencil.py` | Writes the packages. Prototype mode (`--svg`), every icon (`--manifest`: `stencils/Azure-<Category>.vssx`, one master per SVG) and the sample (`--sample`: `out/Azure-Sample.vssx` and `out/Azure-Sample-test.vsdx`, a labelled grid). Each SVG is checked against its manifest SHA-256 before it is embedded |
| `check_package.py` | Checks packages without Visio; with `--manifest` it proves the masters match the manifest (below) |

## Run

```sh
ICONS=<extracted zip>/Azure_Public_Service_Icons/Icons
python tools/make_manifest.py --icons-root "$ICONS" --out manifest/icons-V25.csv
python tools/render_fallbacks.py --manifest manifest/icons-V25.csv --icons-root "$ICONS" --out-dir <png folder>
python tools/build_stencil.py --manifest manifest/icons-V25.csv --icons-root "$ICONS" --fallback-dir <png folder>
python tools/check_package.py stencils/*.vssx --manifest manifest/icons-V25.csv

# The sample mixes sets; each set other than Azure gets a --source-root (same for render_fallbacks.py)
python tools/build_stencil.py --sample manifest/sample-V25.csv --icons-root "$ICONS" \
    --source-root entra=<Entra folder> --source-root m365-svg=<M365 SVG folder> --fallback-dir <png folder>
python tools/check_package.py out/Azure-Sample.vssx out/Azure-Sample-test.vsdx --manifest manifest/sample-V25.csv

# The prototype, as before
python tools/build_stencil.py --svg "$ICONS/compute/10021-icon-service-Virtual-Machine.svg" \
    --fallback-png <its png> --category compute --icon-set-version V25 --out-dir out
```

Source icon SHA-256 of the prototype: `092d18ffadec9ec0e5af129186dc7bc2a80544011e55f965604ed4b13873e0fc` (1,330 bytes). Its fallback PNG from `render_fallbacks.py` is byte-identical to the prototype's.

## The manifest check (`check_package.py --manifest`)

A stencil named `Azure-<Category>.vssx` is held to its category's rows; any other package (the sample) to every row of the CSV given. Per package it proves: master count equals the row count; no missing, extra or duplicated master names; each master's embedded SVG, reached through its relationships, matches the row's SHA-256; each SVG has a PNG fallback; shape data Category equals the row's category; the aspect, rotate, flip and crop locks are set. When category stencils are checked, every manifest category must have one. Tampered copies (one SVG byte added, one fallback removed, one master renamed) each fail the matching check.

## Format reference: Microsoft's own stencils

Read on 2026-12-16 from the Microsoft 365 architecture Visio stencils and templates (2024; 20 `.vssx`, 4 `.vstx`), unzipped read-only. Findings (fact):

- **Stencil content type** `application/vnd.ms-visio.stencil.main+xml` on `/visio/document.xml`: the same as ours. Templates use `application/vnd.ms-visio.template.main+xml`.
- **No Microsoft file embeds an SVG.** Every icon master is native Visio geometry: a group of shapes with Bezier geometry rows, using a stylesheet named "Default Svg Style". So Microsoft drew its icon stencils by importing SVGs and converting them to shapes, and ships no SVG image parts. The question "how does Visio store an SVG image?" is therefore not settled by these files.
- **Images Visio writes** (in the templates' pages): PNG as `ForeignType='Bitmap' CompressionType='PNG'`, BMP as `ForeignType='Bitmap'`, EMF as `ForeignType='EnhMetaFile'` with `MappingMode`, `ExtentX`, `ExtentY`. Foreign shapes carry the same `ImgOffsetX/Y`, `ImgWidth/Height` formulas as ours, plus `ResizeMode` and an empty `ClippingPath`.
- **Stencil parts:** `document.xml`, masters, one `pages.xml` holding one page with no page part, an empty `windows.xml` (`ClientWidth='0' ClientHeight='0'`), a theme, and core, app and custom properties.
- **Masters:** `IsCustomNameU='1'` and `IsCustomName='1'`; master PageSheet with units (`U='IN'`), `DrawingSizeType` 4, `DrawingScaleType` 0, `DrawingResizeType` 1; an `<Icon>` (base64 bitmap for the stencil pane).
- **document.xml:** a full stylesheet set (No Style, Text Only, None, Normal, Guide, Theme, Default Svg Style), default styles pointing at Normal (3), more colours and a theme.

Changed in the builder to match (2026-12-16):

| Change | Why |
|---|---|
| Stencils now carry `pages.xml` (one page, no page part) and an empty `windows.xml`, with their relationships and content types | Microsoft's stencils have them; a stencil without them was a guess |
| Master entries add `IsCustomNameU`/`IsCustomName`; master PageSheet adds units and `DrawingSizeType`, `DrawingScaleType`, `DrawingResizeType` as Microsoft writes them | Same structure as Visio's own masters |
| The image shape adds `ResizeMode` 0 | Present on every Microsoft foreign shape |
| The content-type comment now cites Microsoft's files, not a hypothesis | Confirmed |

Not changed, on purpose: no theme part, no master `<Icon>` (Visio draws the stencil pane from the shape; hypothesis), the single "No Style" stylesheet, and the SVG storage (`ForeignType='Object'` plus fallback), which these files can't confirm. If Visio rejects the SVG form, the proven fallback is a PNG master (`ForeignType='Bitmap' CompressionType='PNG'`), which loses sharpness; the route Microsoft itself took is converting each SVG to native geometry (a larger piece of work).

## How the icon is stored

| Choice | Source |
|---|---|
| Package parts, content types and relationship types (document, masters, master, pages, page, windows, image) | [MS-VSDX] part sections, for example [Master XML Part](https://learn.microsoft.com/openspecs/sharepoint_protocols/ms-vsdx/10b28d2f-d32d-4b8c-96f5-dad13d32dd11), [Masters XML Part](https://learn.microsoft.com/openspecs/sharepoint_protocols/ms-vsdx/ac2cee21-ca0e-459b-85e3-35908a476f70), [Image Part](https://learn.microsoft.com/openspecs/sharepoint_protocols/ms-vsdx/949e69ec-fcd6-4ca0-be82-c30421c1f9a0); [Introduction to the Visio file format](https://learn.microsoft.com/office/client-developer/visio/introduction-to-the-visio-file-formatvsdx) |
| Shape `Type="Foreign"` with a `ForeignData` child; size from `ImgWidth`/`ImgHeight` | [MS-VSDX] [Image](https://learn.microsoft.com/openspecs/sharepoint_protocols/ms-vsdx/c7915a6e-1cd8-4633-ad57-261c2da081ae) |
| SVG is **not** a directly supported image format (BMP, EMF, GIF, JPEG, PNG, TIFF only), so `ForeignType="Object"` | [MS-VSDX] [ForeignData_Type](https://learn.microsoft.com/openspecs/sharepoint_protocols/ms-vsdx/c5a5df0c-02e6-4e72-9042-d5766f614cf5) |
| SVG part `/visio/media/image1.svg` (unchanged bytes) has an image relationship to `/visio/media/image2.png`, the fallback image | [MS-VSDX] [Fallback Image](https://learn.microsoft.com/openspecs/sharepoint_protocols/ms-vsdx/df1d23b8-6a30-4991-bfeb-062f265ab5a1) |
| `CompressionType` left out | [MS-VSDX]: unused and must be ignored |
| Proportional scaling only: `LockAspect`, `LockRotate`, `LockFlipX/Y`, `LockCrop` set to 1 | Azure icon terms (no crop, flip, rotate or distortion) |
| Shape data: service name, category, icon-set version | Design guide, phase 2 |
| The drawing's page holds one instance (`Master="1"`), so the master travels in the document stencil | [MS-VSDX] Master_Type, Page XML Part |

## What is proven (by `check_package.py`, on both files)

Zip opens with good CRCs; every XML part is well-formed; every part has a content type and no override is dangling; every relationship target exists; every `<Rel r:id>` resolves; the embedded SVG equals the source SHA-256. A deliberately broken copy (fallback removed, SVG altered) fails the last two checks.

## What is not proven

- **Any Visio opening the files.** Next step: open `out/Azure-Prototype-test.vsdx` in Visio for the web. The web cannot load custom `.vssx`, so the stencil is only tested through the drawing's document stencil.
- ~~The stencil content type~~: now confirmed from Microsoft's own stencils (format reference above).
- **How Visio desktop itself stores an inserted SVG.** Microsoft's own stencils don't say (they hold converted geometry, no SVG). Compare with a design A file, or a drawing saved by Visio after inserting one SVG, when one exists.
- **Whether desktop Visio accepts `ForeignType="Object"` without OLE data.** [MS-VSDX] describes the web renderer.
- **The fallback PNG** is a raster made outside the stdlib (headless Edge, `render_fallbacks.py`), not by `build_stencil.py`.
- No connection points yet; the minimal stylesheet is a guess at the minimum Visio accepts (the stencil windows part now matches Microsoft's).
