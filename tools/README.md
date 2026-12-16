# Design C prototype: one icon, written without Visio

Status: prototype, 2026-12-16. One master (Azure V25 `compute/10021-icon-service-Virtual-Machine.svg`). Not yet opened in any Visio.

## Run

Python 3.10 or later, standard library only. Paths are relative to the repository root; the icon zip is downloaded and extracted outside the repository.

```sh
# 1. Fallback PNG (optional but needed for display, see below). Rendered by headless Microsoft Edge
#    from a wrapper page that shows the SVG at 256 x 256 px (square icon, so proportional):
#    <img src="icon.svg" style="width:256px;height:256px">
msedge --headless=new --default-background-color=00000000 --window-size=256,256 --screenshot=icon.png wrap.html

# 2. Build out/Azure-Prototype.vssx and out/Azure-Prototype-test.vsdx
python tools/build_stencil.py --svg <icons>/compute/10021-icon-service-Virtual-Machine.svg \
    --fallback-png icon.png --category compute --icon-set-version V25 --out-dir out

# 3. Check both packages
python tools/check_package.py out/Azure-Prototype.vssx out/Azure-Prototype-test.vsdx --svg <same svg>
```

Source icon SHA-256: `092d18ffadec9ec0e5af129186dc7bc2a80544011e55f965604ed4b13873e0fc` (1,330 bytes).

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
- **The stencil content type** `application/vnd.ms-visio.stencil.main+xml`: [MS-VSDX] covers drawings only. Hypothesis.
- **How Visio desktop itself stores an inserted SVG.** Desktop Visio might write a different `ForeignType` or a native vector form. Compare with a design A file when one exists.
- **Whether desktop Visio accepts `ForeignType="Object"` without OLE data.** [MS-VSDX] describes the web renderer.
- **The fallback PNG** is a raster made outside the stdlib (headless Edge), not by `build_stencil.py`. A stdlib-only build needs a pre-rendered PNG or EMF per icon.
- No connection points yet; the minimal stylesheet and windows part are guesses at the minimum Visio accepts.
