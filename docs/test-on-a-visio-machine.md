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

## Sample: 40 icons, one row each

The sample lets a problem be traced to one icon. It holds the owner's focus (landing zone and CAF pieces, networking and network appliances, hybrid and on-premises) plus the quirk cases found in the SVGs (very wide or tall view boxes, a missing viewBox, a clip path, a mask, a `<style>` element, the largest and smallest files). Each row's reason is recorded in `manifest/sample-V25.csv`. No SVG in the Azure set has embedded text, fonts or raster images, so those cases can't be sampled.

Files, from `out/`:

- `out/Azure-Sample-test.vsdx`: one page with every sample master placed once, in a grid of five columns, the name under each icon.
- `out/Azure-Sample.vssx`: the stencil with the same 40 masters.

Do checks 1 to 8 above with these two files first, then tick each icon below on the drawing. "Shows": the icon appears, not a blank box. "Sharp at 400%": zoom to 400% and write S (sharp, the SVG is drawn) or B (blocky, only the PNG fallback is drawn). "Resizes in proportion": drag a corner handle; it can't be stretched out of shape.

| # | Name | Set: category | Why chosen | Shows | Sharp at 400% | Resizes in proportion |
|---|---|---|---|---|---|---|
| 1 | Management Groups | Azure V25: general | CAF/landing zone: management group hierarchy; linear gradient | | | |
| 2 | Subscriptions | Azure V25: general | CAF/landing zone: subscription; radial gradient | | | |
| 3 | Resource Groups | Azure V25: general | CAF/landing zone: resource group; no gradient (flat fills) | | | |
| 4 | Landing Zone | Azure V25: new icons | CAF/landing zone: the Azure landing zone icon | | | |
| 5 | Policy | Azure V25: management + governance | CAF/landing zone: Azure Policy | | | |
| 6 | Enterprise Applications | Azure V25: identity | Identity (Entra); quirk: clip path | | | |
| 7 | external id | Azure V25: identity | Identity (Entra External ID); quirk: wide view box (height/width 0.852), lower-case file name | | | |
| 8 | Key Vaults | Azure V25: security | CAF/landing zone: Key Vault; radial gradient | | | |
| 9 | Log Analytics Workspaces | Azure V25: monitor | CAF/landing zone: Log Analytics / Monitor | | | |
| 10 | Microsoft Defender for Cloud | Azure V25: security | CAF/landing zone: Defender for Cloud (stands for Defender and Sentinel; Sentinel left out to keep the sample small) | | | |
| 11 | Virtual Networks | Azure V25: networking | Networking: virtual network; transform | | | |
| 12 | Subnet | Azure V25: networking | Networking: subnet; transform | | | |
| 13 | Network Security Groups | Azure V25: networking | Networking: NSG | | | |
| 14 | Route Tables | Azure V25: networking | Networking: route table | | | |
| 15 | Firewalls | Azure V25: networking | Networking appliance: Azure Firewall | | | |
| 16 | Application Gateways | Azure V25: networking | Networking appliance: Application Gateway (WAF); transform | | | |
| 17 | Front Door and CDN Profiles | Azure V25: networking | Networking: Front Door | | | |
| 18 | Load Balancers | Azure V25: networking | Networking: Load Balancer | | | |
| 19 | Virtual Network Gateways | Azure V25: networking | Networking/hybrid: VPN (and ExpressRoute) gateway | | | |
| 20 | Virtual WAN Hub | Azure V25: networking | Networking: Virtual WAN hub | | | |
| 21 | DNS Zones | Azure V25: networking | Networking: DNS zones (no separate Private DNS icon in V25); radial gradient | | | |
| 22 | Private Endpoints | Azure V25: other | Networking: private endpoint / Private Link; transform | | | |
| 23 | Bastions | Azure V25: networking | Networking: Bastion; transform | | | |
| 24 | NAT | Azure V25: networking | Networking: NAT gateway; transform | | | |
| 25 | DDoS Protection Plans | Azure V25: networking | Networking: DDoS protection | | | |
| 26 | VNet Appliance | Azure V25: networking | Networking appliance: closest to a network virtual appliance; no gradient | | | |
| 27 | ExpressRoute Circuits | Azure V25: networking | Hybrid: ExpressRoute circuit; transform | | | |
| 28 | ExpressRoute Direct | Azure V25: other | Hybrid: ExpressRoute Direct | | | |
| 29 | Local Network Gateways | Azure V25: networking | Hybrid: local network gateway (the on-premises VPN device); transform | | | |
| 30 | Server Farm | Azure V25: general | Hybrid/on-premises: the Azure set's only server-like shape | | | |
| 31 | Azure Arc | Azure V25: management + governance | Hybrid: Azure Arc | | | |
| 32 | Intune Trends | Azure V25: management + governance | Quirk: the only SVG with a <style> element (CSS classes) | | | |
| 33 | Power Platform | Azure V25: analytics | Quirk: mask | | | |
| 34 | Defender Industrial Robot | Azure V25: other | Quirk: tallest view box (height/width 1.111) | | | |
| 35 | Defender Pneumatic Device | Azure V25: other | Quirk: largest file (46,239 bytes) | | | |
| 36 | Azure Databricks | Azure V25: analytics | Quirk: smallest file (456 bytes) | | | |
| 37 | Foundry Control Plane | Azure V25: ai + machine learning | Quirk: no viewBox (size from width/height only) | | | |
| 38 | Microsoft Entra ID | Entra Oct 2023: Microsoft Entra color icons SVG | CAF/landing zone: Entra ID tenant; the Azure V25 set has no Entra ID product icon | | | |
| 39 | Building (M365) | M365 2024: 48x48 Dark Blue Icon | On-premises: generic building / datacenter or office stand-in; not in the Azure set | | | |
| 40 | Desktop Tower (M365) | M365 2024: 48x48 Dark Blue Icon | On-premises: generic server stand-in (tower); not in the Azure set | | | |

Report any row that fails with its number and name: the builder treats every icon the same way, so a failure on one icon points at that icon's SVG features (listed in its "Why chosen").

### What the icon sets lack for on-premises modelling

Searched by file name across the Azure V25, Microsoft 365, Entra, Power Platform, Dynamics 365 and Fabric sets on 2026-12-16. None of them has: a physical server or server rack, a datacenter, a router, a network switch, a hardware firewall, an SD-WAN or MPLS/WAN cloud, a storage array or SAN, or a branch-office shape. A separate Private DNS zone icon and an Entra ID icon are not in the Azure V25 set (the Entra set has Entra ID).

Nearest stand-ins, all in the sample: Building and Desktop Tower (Microsoft 365 set); Server Farm, Local Network Gateways and VNet Appliance (Azure set). Other candidates not sampled: On-Premises Data Gateways, Exchange On-Premises Access, SCVMM Management Servers, Azure Stack HCI and Virtual Router (Azure set); Building Multiple, Building Retail, Laptop, Person, Globe, Cloud and Lock Shield (Microsoft 365 set).

Microsoft's own Microsoft 365 Visio stencils (2024) hold the same generic shapes as native Visio masters (Building, Building Multiple, Building Retail, Database, Globe, Cloud, Desktop Tower and others, in blue and purple variants), so for on-premises shapes those stencils can be used directly in Visio today. They add no server rack, router, switch or firewall either.
