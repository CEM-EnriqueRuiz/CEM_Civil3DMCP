---
title: "Wiki log"
type: log
updated: 2026-11-08
sources: []
related:
  - index.md
tags: [log]
---

# Wiki log

This log is append-only. Each entry uses the heading `## [YYYY-MM-DD] ingest|decision|lint|query | title`.

## [2026-10-24] ingest | Bootstrap: onboarding, port 8766, the temp folder (root 0031), save-path check, tests and the wiki

The repo joins the Cemengal system: schema files, the `cem-civil3dmcp-dev` skill and this wiki, modelled on
CEM_NavisworksMCP's. The user's uncommitted Civil 3D 2027 work (to 2026-10-18) is recorded as found. New: port 8766
instead of the Revit MCP's 8080 ([0002](decisions/0002-own-port-8766.md)); screenshots and every script's output in
`%TEMP%\Cemengal\Civil3DMCP` through CEM_CSharpExtended's `CemTempFolder` and `tools/cem-temp.cjs`
([0003](decisions/0003-no-acc-writes-temp-folder.md)); Save As only to an absolute path
([0005](decisions/0005-save-only-where-the-user-asked.md)); `npm test` and an xunit project
([0006](decisions/0006-tests-node-and-xunit.md)). Live run through the MCP server on the test drawing, with no
watcher event under ACC ([live MCP test](workflows/live-mcp-test.md)). Details in
[sources/commits/2026-10](sources/commits/2026-10.md), upstream history in [2026-05](sources/commits/2026-05.md).

## [2026-10-25] ingest | CEM-EnriqueRuiz/CEM_API#82 nothing written into ACC, port 8766, the temp folder and the onboarding

The user tested pass 1 and sent the issue link, so the fork's first Cemengal commit carries the user's Civil 3D 2027
work together with #82. New source page [CEM_API#82](sources/issues/CEM-EnriqueRuiz-CEM_API-82.md), with every
decision, its reasons and the rejected alternatives. Moved there from [2026-10](sources/commits/2026-10.md), which
keeps the user's earlier work. The user's decisions of 2026-10-25: keep every change. The MCPs have no exception to
root 0031, so the strict rule applies here. [0003](decisions/0003-no-acc-writes-temp-folder.md) now names
`CemTempFolder.UserTempPath`. The [live MCP test](workflows/live-mcp-test.md) no longer names the project
drawing. [File writes](concepts/file-writes.md) and [upstream and fork](concepts/upstream-and-fork.md) record the
commit. `tests/acad_running.txt`, an old harness output, is ignored. All decisions were already `current`.

## [2026-11-03] ingest | The civil3d MCP server declared in .mcp.json (no issue)

The user asked for each repo's `.mcp.json` to declare the servers its development needs, and to commit this without an
issue link. `.mcp.json` gains the project-level `civil3d` entry with the relative path `build/index.js`, and
`.claude/settings.local.json` enables it. Decisions and the rejected absolute path and user-level registration are in
[sources/commits/2026-11](sources/commits/2026-11.md). [Connect an agent](workflows/connect-an-agent.md) now gives the
project entry and the build it needs.

## [2026-11-05] ingest | Overnight maintenance review

The user reviewed the overnight maintenance review and chose to commit it with no issue link and without the QA and
security reviews. Applied:
- the old harness outputs moved out of the checkout, with their `.gitignore` lines;
- the dead `test_plugin.js` and `tests/kill_stale_acad.bat` deleted;
- the false "Connection timed out" warning after every successful call fixed (`ConnectionManager`);
- `civil3d_skills get` returns each parameter's type, `required` and description as declared (it returned optional
  strings);
- comments that contradicted the wiki corrected.

[Known gaps](concepts/known-gaps.md) gains the risks found by reading the code, including the NETLOAD hint and
"pending: 0". The changes, the decisions, the verification (node 32/32, xunit 24/24) and the proposals P1–P9, which
were not applied, are in [sources/commits/2026-11](sources/commits/2026-11.md).

## [2026-11-08] ingest | CEMENGAL/CEM_CSharpExtended#1 compile migration to CEM_CSharpExtended.IO

CEM_CSharpExtended's core now mirrors the BCL's namespaces (root 0041), so `CemTempFolder` moves from `.Hosting` to
`.IO`. Here that is the compile migration only (the contract's A16, clean cutover with no forwarders):
`ViewCapture.cs` uses `CEM_CSharpExtended.IO`, and `tools/cem-temp.cjs`, the [overview](overview.md),
[0003](decisions/0003-no-acc-writes-temp-folder.md) and the `cem-civil3dmcp-dev` skill name `IO.CemTempFolder`. New
source page [CEM_CSharpExtended#1](sources/issues/CEMENGAL-CEM_CSharpExtended-1.md). Committed at the user's request
before the independent reviews and the final live check finished; those open items and the full plugin build, which
needs the Civil 3D 2027 references, are in [known gaps](concepts/known-gaps.md).

## [2026-11-08] ingest | CEMENGAL/CEM_CSharpExtended#1 the C# procedure in the skill and the wiki

Docs only. Any C# here now follows CEM_CSharpExtended's
[C# procedure](../../../CEM_CSharpExtended/docs/workflows/csharp-procedure.md) (load `cem-csharp-mirror` first; root
0041): a hard rule in the `cem-civil3dmcp-dev` skill, one line in `CLAUDE.md` and `AGENTS.md`, hard rule 8 and a
C# row in the [index](index.md), a pointer in the [plugin](modules/plugin.md) page, and a section in
[CEM_CSharpExtended#1](sources/issues/CEMENGAL-CEM_CSharpExtended-1.md).

## [2026-11-28] ingest | CEMENGAL/CEM_Workspace#12 the MCP entry follows the repo's name

Root 0050 point 8: the MCP entry `civil3d` becomes `cem-civil3dmcp-local` in `.mcp.json`, `.claude/settings.local.json`
and `setup_claude.ps1` (which now removes a stale `civil3d` entry from the Claude Desktop config and backs up to
`.bak-cem-civil3dmcp-local`), and the server names itself `cem-civil3dmcp` (`src/index.ts`). The Revit MCP is
`cem-revitmcp-local` in [ports](concepts/ports.md) and [0002](decisions/0002-own-port-8766.md). Tests first: the new
`mcp-names.test.mjs` and a server-name check in `skills-tool.test.mjs`. Tool names, the port, the npm package name
and history are unchanged. Source page [CEM_Workspace#12](sources/issues/CEMENGAL-CEM_Workspace-12.md).
