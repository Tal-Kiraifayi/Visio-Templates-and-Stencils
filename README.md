# Visio templates and stencils

Making CAF-style Azure architecture diagrams in Microsoft Visio: the resources in a cloud environment and how they connect to each other, the way the Azure Architecture Center draws them.

Status: started 2026-12-16. Investigation; nothing built yet.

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

Open question: whether a stencil built from the icons can be published in this repository, or only the tooling and steps that build one from the user's own download. This decides what goes in the repository and its license.

## Sources

- [Azure architecture icons](https://learn.microsoft.com/azure/architecture/icons/)
- [Architecture design diagrams, Azure Well-Architected Framework](https://learn.microsoft.com/azure/well-architected/architect-role/design-diagrams)
- [Microsoft 365 architecture templates and icons](https://learn.microsoft.com/microsoft-365/solutions/architecture-icons-templates) (ships Visio stencils, a model to compare against)

## License

None yet, on purpose. It will be chosen once the final contents are known (see the open question above).

## Rules

- **Public repository.** No personal data, local paths, employer or client details, or secrets.
- Prefer stock, supported Microsoft methods; a bespoke script says why.
