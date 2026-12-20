# Tests: traceability

One line per test file: what it verifies and why. Commands and scope: `CEM_Civil3DMCP box: workflows/test.md`
(the agent's knowledge is in its box on the CEM platform; see `AGENTS.md`).
Never shipped: the bundle is the plugin's publish output only, and the server's package is `cem_civil3d_mcp` only.

| Test | Verifies | Why |
|---|---|---|
| `server/tests/test_parity.py` | the five tools of before: names, descriptions, schemas, requests and answers, byte for byte with what the Node server gave (`fixtures/node-*.json`, captured from its source at e57b3f1), and the 48 templates; the one text reworded since is named in it | CEMENGAL/CEM_Workspace#70: the server changed language, not behaviour |
| `server/tests/test_tools.py` | each tool's role, its command, the input it refuses, unknown arguments dropped, `zoomExtents` an editor's | #70 |
| `server/tests/test_skills.py` | how a template file is read: each parameter's type, required and description | every parameter once came back as `string` (2026-11-05) |
| `server/tests/test_connection.py` | the local socket's client: port 8766 and `CIVIL3D_PORT`, the token on each request, this computer only, timeouts, a Civil 3D that is closed or restarted | docs/decisions/0002 (8080 is the Revit MCP's port; `abc` gave `NaN`); #70 (the token) |
| `server/tests/test_default_mode.py` | without an account, a lector's ten tools and nothing else | #70 |
| `server/tests/test_service.py` | the service: the profile, the tools by role, one call at a time, two windows as two sessions, nothing new after a write that timed out, templates with no Civil 3D; an error without words reads the same by the service and by the local mode | #70; the two said it in different words (QA, 2026-12-20) |
| `server/tests/test_setup_claude.py` | setup's part 6, run for real on folders of its own: only its entries change; a Claude config it cannot read is named, never shown nor logged, and left as it is with its earlier backup; the change is one step, and a failed one leaves nothing beside it | PowerShell 5.1's transcript keeps the text of a JSON it cannot read even when the error is caught (SEC-2, 2026-12-20) |
| `server/tests/test_start_folder.py` | the five entries, started for real, never run the code of the folder they start in (`-P`); setup's own Python starts carry it too | CWE-427 (SEC-2 of lot 2b, 2026-12-20) |
| `server/tests/test_cli.py` | what each transport starts and what it refuses; the line shown without the shared core | #70 |
| `server/tests/guards/test_plugin_pins.py` | plugin and server agree: the local socket's commands and the lector's tools, every command, the service's folder, route and port, port 8766 (no 8080); the socket opens only behind the gate; one MCPEXEC, one write; a session that cannot be saved connects nothing | #70, docs/decisions/0002 |
| `server/tests/guards/test_no_acc_writes.py` | no code names an ACC path (but the rule that refuses it) or derives a path from its assembly; every write is listed with its reason; the screenshot and the log use `CemTempFolder`; the bundle ships the shared libraries | docs/decisions/0003, root 0031 §7 |
| `server/tests/guards/test_install.py` | `.mcp.json`'s three entries, what setup registers and removes, nothing left of the Node server, the shared core never a declared dependency, the service's start script | root 0050 point 8; #68; #70 |
| `server/tests/guards/test_flow_coherence.py` | `flujo.fuente.json` is coherent by CEM_RAG's own checks | CEMENGAL/CEM_Workspace#55 |
| `plugin/Civil3dMcpPlugin.Tests/PortSettingTests.cs` | the plugin's `PortSetting` | docs/decisions/0002 |
| `plugin/Civil3dMcpPlugin.Tests/WriteQueueTests.cs` | one MCPEXEC runs one write; an abandoned one is passed over | two writes waiting became one undo step (red before the fix, 2026-12-19) |
| `plugin/Civil3dMcpPlugin.Tests/LocalSocketTests.cs` | a request arrives whole whatever the chunks, size limit, one listener per port, this computer only | a letter cut between two 8 KB chunks arrived broken |
| `plugin/Civil3dMcpPlugin.Tests/CommandTests.cs` | the JSON-RPC answer, the parameters and their bounds, the name filter, what the local socket refuses | #70 |
| `plugin/Civil3dMcpPlugin.Tests/SavePathTests.cs` | Save As path: absolute `.dwg`, existing folder, normalised; relative and drive-relative refused; ACC refused, also behind a junction or a `subst` drive | docs/decisions/0005; #70 |
| `plugin/Civil3dMcpPlugin.Tests/SessionSaveTests.cs` | a session `C3DMCPSIGNIN` cannot save is said with its reason, whatever failed, and no exception leaves the command | only one of its exceptions was caught (QA, 2026-12-20) |
| `plugin/Civil3dMcpPlugin.Tests/ScriptSandboxTests.cs` | what `ScriptSandbox` refuses today (characterisation, written after the code) | docs/modules/plugin.md |

The live benches (`server/bench`) drive a running Civil 3D and are not a test suite (docs/decisions/0006).
