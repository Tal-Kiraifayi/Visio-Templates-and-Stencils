# Visio templates and stencils

Making CAF-style Azure architecture diagrams in Microsoft Visio: the resources in a cloud environment and how they connect to each other, the way the Azure Architecture Center draws them.

Status: started 2026-12-16. Built without Visio (design C), not yet opened in Visio: one stencil per Azure V25 icon category in `stencils/` (721 masters, notice in `stencils/NOTICE.md`), a 40-icon test sample and the one-icon prototype in `out/`. Tools and how they work: `tools/README.md`.

## The problem

Microsoft publishes the Azure architecture icons as SVG files only. In its words: "There are no plans to provide these icons as Visio stencils." ([Azure icons](https://learn.microsoft.com/azure/architecture/icons/), checked 2026-12-16)

## Scope

- Turning the Azure SVG icon set into Visio masters and stencils (`.vssx`), with useful shape data and connection points.
- A template (`.vstx`) for CAF-style diagrams: landing zone, subscription, virtual network and subnet containers, and connector styles.
- The file format (Open Packaging Conventions), and what can be generated or checked in code.

## Constraints from the icon terms

Fact, from the [Azure icons page](https://learn.microsoft.com/azure/architecture/icons/) on 2026-12-16:

- The icons may be used "in architectural diagrams, training materials, or documentation", and copied, distributed and displayed only for that use. Microsoft reserves all other rights.
- Don't crop, flip or rotate the icons, and don't distort or change their shape.
- Don't use Microsoft product icons to represent your own product or service.

Decision (owner, 2026-12-16): the finished stencils are published here, so others, and the owner when working with other people, can reuse them without repeating the conversion. The icon set is large, which is the point of publishing it once. In the owner's words: "The only intent for these stencils is if somebody else wants to reuse them so that they don't have to do this process again themselves, or for me to be able to use it with other people."

How, to stay inside the terms:

- The stencils exist only to make architecture diagrams, the permitted use. Nothing is sold or packaged into a product.
- Icons are kept as Microsoft draws them: resized proportionally only, never cropped, flipped, rotated or distorted.
- A notice beside the stencils says the icons are Microsoft's, used under the Azure icon terms (linked), and are not covered by this repository's license.
- Precedent: the community [Microsoft Integration and Azure Stencils Pack for Visio](https://github.com/sandroasp/Microsoft-Integration-and-Azure-Stencils-Pack-for-Visio) has published Azure icon stencils publicly for years.

## Sources

- [Azure architecture icons](https://learn.microsoft.com/azure/architecture/icons/)
- [Architecture design diagrams, Azure Well-Architected Framework](https://learn.microsoft.com/azure/well-architected/architect-role/design-diagrams)
- [Microsoft 365 architecture templates and icons](https://learn.microsoft.com/microsoft-365/solutions/architecture-icons-templates) (ships Visio stencils, a model to compare against)

## License

None yet, on purpose; chosen once the final contents are known. It will cover only this repository's own work (template, shape data, connection points, build tooling), never Microsoft's icons.

## Rules

- **Public repository.** No personal data, local paths, employer or client details, or secrets.
- Prefer stock, supported Microsoft methods; a bespoke script says why.

## Guides

- [Converting the Azure icons to Visio stencils, with GitHub Agentic Workflows](docs/stencil-conversion-with-agentic-workflows.md)
- [Testing the prototype on a machine that has Visio](docs/test-on-a-visio-machine.md)
