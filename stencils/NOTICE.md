# Notice: the icons are Microsoft's

The icons inside the stencils and drawings in this repository (`stencils/*.vssx` and `out/*.vssx`, `out/*.vsdx`) are Microsoft's. They are used under Microsoft's icon terms and are **not** covered by this repository's license, which covers only this repository's own work (the build and check tools, shape data, layout and documentation).

| Icon set | Where it is used | Terms |
|---|---|---|
| Azure architecture icons (V25) | Every stencil in `stencils/`; most of the sample | [Azure architecture icons](https://learn.microsoft.com/azure/architecture/icons/) |
| Microsoft Entra architecture icons (October 2023) | One master in the sample (Microsoft Entra ID) | [Microsoft Entra architecture icons](https://learn.microsoft.com/entra/architecture/architecture-icons) |
| Microsoft 365 architecture icons (2024) | Two masters in the sample (Building, Desktop Tower) | [Microsoft 365 architecture icons and templates](https://learn.microsoft.com/microsoft-365/solutions/architecture-icons-templates) |

Each set is published for use "in architectural diagrams, training materials, or documentation". Microsoft reserves all other rights. These stencils exist only for that use: making architecture diagrams.

How the icons are handled:

- Each SVG is embedded byte for byte, unchanged. Its SHA-256 is recorded in `manifest/` and checked by `tools/check_package.py`.
- The PNG fallback beside each SVG is a rendering of the same icon, resized proportionally only (256 px on the long side).
- Every master locks its aspect ratio, rotation, flips and cropping, so the icons can be resized proportionally only: never cropped, flipped, rotated or distorted.
- Don't use these icons to represent your own product or service.
