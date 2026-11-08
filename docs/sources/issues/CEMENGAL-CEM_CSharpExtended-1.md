---
title: "CEMENGAL/CEM_CSharpExtended#1: C# libraries mirror the native library; here, the compile migration to CEM_CSharpExtended.IO"
type: source
updated: 2026-11-08
sources: [https://github.com/CEMENGAL/CEM_CSharpExtended/issues/1, plugin/Civil3dMcpPlugin/ViewCapture.cs, tools/cem-temp.cjs, ../../CEM_CSharpExtended/CEM_CSharpExtended/IO/CemTempFolder.cs]
related: [../../decisions/0003-no-acc-writes-temp-folder.md, ../../concepts/known-gaps.md, ../../overview.md, CEM-EnriqueRuiz-CEM_API-82.md, ../../../../../docs/decisions/0041-csharp-libraries-mirror-the-native-one.md, ../../../../../CEM_CSharpExtended/docs/decisions/0036-libraries-mirror-the-native-library.md]
tags: [issue, cem_csharpextended, naming, migration, cross-repo]
---

# CEMENGAL/CEM_CSharpExtended#1

**Issue:** https://github.com/CEMENGAL/CEM_CSharpExtended/issues/1, "C# libraries mirror the native library
(X extension): core, Excel, IFC, Navisworks extended and Revit add-ins". The rule is root
[0041](../../../../../docs/decisions/0041-csharp-libraries-mirror-the-native-one.md) and CROSS_REPO §6/§6b; the
library side is CEM_CSharpExtended's
[0036](../../../../../CEM_CSharpExtended/docs/decisions/0036-libraries-mirror-the-native-library.md). Implemented on
2026-11-07 (pass 1) and committed on 2026-11-08, before the independent reviews finished (see below).

## What was asked

CEM_CSharpExtended's core now mirrors the BCL's namespaces. `CemTempFolder` has no native anchor, so it keeps its
`Cem` name, but it moves from `CEM_CSharpExtended.Hosting` to `CEM_CSharpExtended.IO`. For the three MCP repos the
issue asks only for the **compile migration** to the new names.

## What changed here

- `plugin/Civil3dMcpPlugin/ViewCapture.cs`: `using CEM_CSharpExtended.Hosting;` becomes `using CEM_CSharpExtended.IO;`.
  The call (`CemTempFolder.NewArtifactFile(...)`) and its behaviour are unchanged.
- `tools/cem-temp.cjs`: its header comment names `IO.CemTempFolder`.
- The [overview](../../overview.md), [0003](../../decisions/0003-no-acc-writes-temp-folder.md) (text and its source
  path `IO/CemTempFolder.cs`) and the `cem-civil3dmcp-dev` skill name `IO.CemTempFolder`.

The plugin used nothing else from the moved namespaces (`DependencyResolver`, `CemUserHome`, `Text`, `Folders`).

## Decisions

| Decision | Reason | Rejected |
|---|---|---|
| Compile migration only: the namespace in the one `using` and the docs | The architect's contract A16: the MCP repos follow the moved names, and nothing else changes in this feature | Refactoring this repo's own helpers onto the new library types at the same time |
| Clean cutover, no old name kept | Root 0015 and root 0019 §3 (contract A4): every consumer migrates in the same feature | `[Obsolete]` forwarders in `CEM_CSharpExtended.Hosting` |

## The C# procedure (docs only)

The user asked for the new way to proceed to be written into every repo's wiki and skills, so that any agent writing
C# here uses the mirror structure for new code and migrates old names in what it touches. The canonical copy is
CEM_CSharpExtended's [C# procedure](../../../../../CEM_CSharpExtended/docs/workflows/csharp-procedure.md) and its
`cem-csharp-mirror` skill; this repo points to it (one copy, CROSS_REPO): a hard rule in the `cem-civil3dmcp-dev`
skill, one line in `CLAUDE.md` and `AGENTS.md`, hard rule 8 and a "Before you change X" row in the
[index](../../index.md), and a pointer in the [plugin](../../modules/plugin.md) page. No code, script or test changed.

| Decision | Reason | Rejected |
|---|---|---|
| Point to the canonical skill and page | One copy of each rule (CROSS_REPO) | Copying the procedure into this wiki |
| Reusable helpers go to CEM_CSharpExtended | Civil 3D has no `*_Extended` library; the plugin holds MCP policy only (root 0041 §4) | Creating a Civil 3D `*_Extended` now, with nothing to put in it |

## Verification

Pass 1 ran the repo's suites. The full plugin build (`dotnet build plugin\Civil3dMcpPlugin`) needs the Civil 3D 2027
reference assemblies, which an older environmental limit leaves out of reach on the build machine without Civil 3D,
so the changed `using` was not proven by a full build here. Pass 2 (this commit) changed no code.

## Open items at push time

The user pushed before the independent QA and security reviews and the final live check finished, because a
teammate is starting a new project on this foundation. Open at push time (from the issue): the final independent
live check, the security review and the acceptance run; and, in other repos, five Navisworks tools still
referencing CEM_Rules, `WriteTable` failing on a sheet title with an edge apostrophe or a cell over 32,767
characters, a text cell starting with `'` losing it in the xlsx, and Revit not checked live. Here they are recorded in
[known gaps](../../concepts/known-gaps.md).
