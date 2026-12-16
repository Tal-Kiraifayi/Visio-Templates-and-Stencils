# Testing the prototype on a machine that has Visio

The stencil is built without Visio (design C), on any computer, with Python and Edge. Opening it needs Visio: desktop Visio, or Visio for the web with Plan 2 for a custom stencil. This is the checklist for whoever opens it. Allow about 10 minutes.

## Get the files

From this repository's `out/` folder (download each file from GitHub, or clone the repository):

- `out/Azure-Prototype-test.vsdx`: a drawing with one page holding one Virtual Machine icon.
- `out/Azure-Prototype.vssx`: a stencil with one master, "Virtual Machine".

## Checks, in order

| # | Do | Pass when |
|---|---|---|
| 1 | Open `Azure-Prototype-test.vsdx` in Visio | It opens with no repair or error message |
| 2 | Look at the page | The Virtual Machine icon shows, not a blank box or a broken-image mark |
| 3 | Zoom to 400% | The icon stays sharp (the SVG is used), not blocky (only the PNG fallback is drawn). Write down which |
| 4 | Drag a corner handle | The icon resizes in proportion only; it can't be stretched out of shape |
| 5 | Right-click the shape, then Data, then Shape Data | Service name "Virtual Machine", category "compute", icon set "V25" |
| 6 | In Visio desktop: More Shapes, Open Stencil, choose `Azure-Prototype.vssx`. In Visio for the web with Plan 2: import the stencil | It opens with no repair message and shows one master, "Virtual Machine" |
| 7 | Drag the master onto a new page | The same icon appears, and checks 3 to 5 hold |
| 8 | Draw a connector to the shape | Note whether it glues to the shape. No connection points have been added yet, so it may only glue to the shape's edge |

## Report back

For each check: pass or fail, the Visio version (File, Account, About), and a screenshot of any error message. A failure on check 1 or 6 means a part of the file is wrong. The builder's "not proven" list in `tools/README.md` names the likely suspects: the stencil content type, the minimal stylesheet and the window settings.

Don't change the file in Visio and send it back as the fix. A copy saved by Visio is still useful as a reference, though: commit it to `reference/` so the builder can be compared against what Visio itself writes.
