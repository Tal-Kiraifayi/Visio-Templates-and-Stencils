# Converting the Azure icons to Visio stencils, with GitHub Agentic Workflows

The full walkthrough from start to finish: what to build, in what order, and where an agentic workflow (the "agent factory" approach) helps and where it can't. Written 2026-12-16. The facts are from Microsoft Learn and GitHub Agentic Workflows' documentation (v1.4.8). Claims are labelled **fact**, **estimate** or **hypothesis**.

The general pattern, for any project: `insights/github-agentic-workflows.md` in the owner's agentic standards repository (Tal-Kiraifayi/Claude).

## Decision (owner, 2026-12-16)

- **Design A, with Claude doing the hands-on steps.** Claude runs the conversion itself on the owner's PC, driving Visio through desktop control and running the scripts; the owner may watch. In the owner's words: "I would make a permanent notation that I would rather you take these manual actions proactively going forward, because frankly I'm multi-boxing here."
- **Design B: no.**
- **Design C: open.** It needs no skill from the owner: a Claude session writes the stencil builder and proves it against design A's output. Revisit once design A works.

## 1. The constraint that shapes everything

- **Fact:** Microsoft ships the Azure icons as SVG only, with "no plans to provide these icons as Visio stencils" ([Azure icons](https://learn.microsoft.com/azure/architecture/icons/)).
- **Fact:** Visio has no built-in batch import of SVG files into a stencil. The supported route is the Visio object model (VBA, PowerShell over COM, C#), which needs **Visio desktop on Windows** ([Q&A answer](https://learn.microsoft.com/answers/a/12395611), [About Automation](https://learn.microsoft.com/office/vba/visio/concepts/about-automation-visio)).
- **Fact:** an agentic workflow's agent runs on Linux in a Docker sandbox. Self-hosted runners "must be Linux with Docker support. macOS and Windows are not supported." One page allows `windows-latest` through WSL2, but the agent still runs inside Linux.
- **Fact:** Microsoft "does not currently recommend, and does not support" automating Office from unattended, non-interactive clients. Running unattended needs a separate unattended licence, and without one the app can't save. Microsoft names direct editing of the Open XML file formats as the supported way for a service to change Office files ([Considerations for unattended automation of Office](https://learn.microsoft.com/office/client-developer/integration/considerations-unattended-automation-office-microsoft-365-for-unattended-rpa), [Unattended RPA licensing](https://learn.microsoft.com/microsoft-365-apps/licensing-activation/overview-unattended)).

**So:** the agent can watch, plan, write and check, but it can't drive Visio. Each design below is a different answer to who runs the conversion.

## 2. Three designs

| | A. Agent watches, you convert (recommended) | B. Agent plus your PC as a runner | C. Fully headless |
|---|---|---|---|
| Who converts | You run the PowerShell script on your PC | A custom job on a self-hosted Windows runner (your PC) runs the same script | A Linux job writes `.vssx` files directly as XML, with no Visio |
| What the agent does | Spots a new icon release, lists what changed, opens an issue | The same, then checks the converted stencils and opens a pull request | The same, plus the whole rebuild |
| Visio needed | Yes, on your PC | Yes, on your PC, left signed in | No |
| Effort | Lowest | Medium | Highest: you build a stencil writer |
| Main risk | One manual step per release | Your PC runs code that GitHub sends it. **Not safe on a public repository** (section 6). Also unattended Office use (section 1) | Shapes may not match what Visio's own import makes; must be checked against design A's output |
| Verdict | Start here | Only with a private repository and an isolated machine; probably not worth it | A later step, if the manual run gets tiresome |

## 3. Design A, step by step

### Phase 1: prove it by hand (one evening)

1. Download the icon zip from the [Azure icons page](https://learn.microsoft.com/azure/architecture/icons/), after agreeing to its terms.
2. **Baseline:** count the SVG files in each category folder and save the counts as `manifest/icons-<version>.csv` (category, file name, SHA-256). This is the yardstick for every later check.
3. In Visio, import one SVG, make it a master in a new stencil, and check three things: it isn't distorted, it looks right at a standard size, and it connects cleanly. Write down the steps that worked.

### Phase 2: script the conversion (PowerShell over COM)

1. Write `src/Convert-AzureIcons.ps1`. For each category folder: create a stencil, and for each SVG import it, make a master named from the file name, and scale it proportionally only. Then save as `stencils/Azure-<category>.vssx`.
   - **Hypothesis**, to prove in step 3: the building blocks are `Page.Import` for the SVG, `Masters.Drop` for the master, and `Document.SaveAs` for the stencil. They're named from the object model reference and not yet tried on your Visio version.
   - Add shape data to each master: the service name, the category, the icon-set version.
2. Write `src/Test-Stencils.ps1`. It checks that every SVG in the manifest became exactly one master, that none are missing or extra, and that the names match.
3. Run both and fix until the check passes. Spot-check about 20 masters by eye.
4. Commit the script, the check, the manifest and the stencils. Add `stencils/NOTICE.md`: the icons are Microsoft's, used under the Azure icon terms (linked), and not covered by this repository's license.

You can have the script written by the new Visio session, or by GitHub Copilot agent mode in VS Code. Either way, you run it, because only your PC has Visio.

### Phase 3: the agentic workflow that watches for releases

What it does: once a week, it reads the Azure icons page. If the update table shows a new release, or the download link's version changed (for example `Azure_Public_Service_Icons_V25.zip` to `V26`), it opens one issue. The issue gives the new version, the page's change note, and the steps to run.

1. Install the extension: `gh extension install github/gh-aw`. You need `gh` signed in with the `repo` and `workflow` scopes; on Windows it runs through WSL.
2. Run `gh aw init` in the repository, then `gh aw new icon-release-watch`.
3. Write the workflow. This is a sketch: check the field names against the frontmatter reference when you build it.

```markdown
---
on:
  schedule: weekly on monday
  workflow_dispatch:
permissions:
  contents: read
engine: copilot
network:
  allowed:
    - defaults
    - learn.microsoft.com
    - arch-center.azureedge.net
safe-outputs:
  create-issue:
    max: 1
max-ai-credits: 100
timeout-minutes: 10
---

Read https://learn.microsoft.com/azure/architecture/icons/ and find the newest row in
the "Icon updates" table and the version in the "Download SVG icons" link.
Compare them with the version recorded in manifest/current-version.txt.
If they match, do nothing (noop).
If the page shows a newer release, open one issue titled
"Azure icons <version> released" that quotes the page's change note,
names the new download link, and lists the steps in docs/stencil-conversion-with-agentic-workflows.md, phase 2.
Do not download, convert or change any file.
```

4. Compile and commit: `gh aw compile --validate --strict --zizmor`, then commit both the `.md` file and the generated `.lock.yml`.
5. Try it first: `gh aw trial icon-release-watch --dry-run`. Then run it once with `staged: true` under `safe-outputs` and read the issue it *would* open. Then remove `staged`.
6. Set the engine's secret once: `gh aw secrets`, or Actions secrets in the repository settings. You enter the value; never paste it into chat or a file.
   - Copilot needs `COPILOT_GITHUB_TOKEN`, a fine-grained token with Copilot Requests.
   - Claude needs `ANTHROPIC_API_KEY`, or workload identity federation. A Claude subscription token is refused.

**Cost (estimate):** about 52 runs a year. Each is a couple of minutes of Actions time plus a small, capped amount of inference. On a public repository, standard GitHub-hosted runners are free.

**Better still (estimate):** a plain, non-agent step can compare the version string and write `noop`. The agent, and its cost, then runs only on the few weeks a release actually appears.

### Phase 4: each release from then on

1. The issue arrives.
2. Download the new zip, run `Convert-AzureIcons.ps1` and `Test-Stencils.ps1`, and update the manifest and `current-version.txt`.
3. Open a pull request that names the issue and shows the before and after master counts per category; close the issue.

## 4. Design B, briefly (if you ever want the conversion unattended)

- Register your PC as a self-hosted runner. Add a custom `jobs:` entry with `runs-on: [self-hosted, windows]` that runs the two scripts and uploads the stencils as an artifact. The agent job (Linux) then downloads the artifact, compares the counts with the manifest, and opens a pull request through `create-pull-request`.
- **Hypothesis:** the documentation lets custom jobs set their own `runs-on` and share artifacts with the agent. It doesn't say whether a custom job may use a Windows runner, so try it before relying on it.
- **Don't, on this repository:** GitHub advises against self-hosted runners on public repositories, because a pull request from anyone could run code on your PC. Design B needs a private repository, or a separate private build repository that publishes into this one.

## 5. Design C, briefly (the only fully automated route)

- **Fact:** a `.vssx` is an Open Packaging Conventions zip of XML parts (masters, pages, styles) and can be written without Visio. Direct file-format editing is the route Microsoft supports for unattended work (section 1).
- **Hypothesis:** each master can hold the SVG as an embedded image, unchanged, which also suits the icon terms' "don't change the shape". That avoids converting the SVG into Visio geometry.
- With that, a normal Linux job builds the stencils, and the agent reviews and opens the pull request on each release. The test is the same check as in design A.
- Build it only after design A works, and compare its stencils with design A's master by master.

## 6. Safety and terms checklist

- [ ] Icons only resized proportionally: no crop, flip, rotate or distortion (icon terms).
- [ ] `stencils/NOTICE.md` present; the repository license (when chosen) covers only our own work.
- [ ] Workflow: `strict: true`, `contents: read`, network limited to the two Microsoft hosts, one issue at most, credit and time caps set.
- [ ] The workflow never downloads or runs anything; it only reads the page and opens an issue.
- [ ] No self-hosted runner on this public repository.
- [ ] Engine secret entered by the owner in GitHub settings; never in a file, a commit or chat.

## 7. Definition of done

- Every SVG in the manifest is exactly one master in its category's stencil, checked by `Test-Stencils.ps1` (count per category, before and after).
- About 20 masters checked by eye for distortion and connection points.
- The stencils, notice, scripts and manifest committed; a README section on how to use the stencils.
- The watch workflow has run once staged and once for real, opening (or correctly not opening) an issue.

## Sources

- [Azure architecture icons](https://learn.microsoft.com/azure/architecture/icons/)
- [About Automation (Visio)](https://learn.microsoft.com/office/vba/visio/concepts/about-automation-visio), [Visio object model overview](https://learn.microsoft.com/visualstudio/vsto/visio-object-model-overview), [Programmatically create new Visio documents](https://learn.microsoft.com/visualstudio/vsto/how-to-programmatically-create-new-visio-documents)
- [Q&A: automating a stencil from 600 SVG icons](https://learn.microsoft.com/answers/a/12395611)
- [GitHub Agentic Workflows](https://github.com/github/gh-aw) and [its documentation](https://github.github.com/gh-aw/)
- [Security hardening for GitHub Actions: self-hosted runners](https://docs.github.com/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions#hardening-for-self-hosted-runners)
