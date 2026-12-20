"""What the plugin (C#, which runs only inside Civil 3D) and the server must agree on, read in their source."""

import re

from cem_civil3d_mcp.connection import LocalPort
from cem_civil3d_mcp.profile import CIVIL3D
from cem_civil3d_mcp.tools import ALL_TOOLS

from ..paths import csharp, source
from .repo_files import code_lines


def quoted(text: str) -> list[str]:
    return re.findall(r'"(\w+)"', text)


def test_the_local_socket_runs_the_commands_of_the_lectors_tools_and_no_other():
    listed = re.search(r"string\[\] All =\s*\[([^\]]*)\]", csharp("plugin/Civil3dMcpPlugin/ReadOnlyCommands.cs"))
    assert sorted(quoted(listed[1])) == sorted(tool.command for tool in ALL_TOOLS if tool.role == "lector" and tool.command)


def test_the_plugin_runs_the_command_of_every_tool_and_no_other():
    switch = re.findall(r'^\s*"(\w+)" => ', csharp("plugin/Civil3dMcpPlugin/CommandDispatcher.cs"), flags=re.M)
    assert sorted(switch) == sorted({tool.command for tool in ALL_TOOLS if tool.command})


def test_the_plugins_link_goes_to_the_profiles_service():
    app = re.search(r'CemServiceApp App = new\("(\w+)", "([^"]+)", (\d+), "(\w+)", "([^"]+)"\)', csharp("plugin/Civil3dMcpPlugin/ServiceLink.cs"))
    assert app.groups() == (CIVIL3D.user_folder[1], CIVIL3D.path_prefix, str(CIVIL3D.default_port), CIVIL3D.service_label, CIVIL3D.app)
    assert f"ConcurrentCalls = {CIVIL3D.concurrent_calls}," in csharp("plugin/Civil3dMcpPlugin/ServiceLink.cs")
    assert f'[CommandMethod("{CIVIL3D.button}"' in csharp("plugin/Civil3dMcpPlugin/PluginEntry.cs")


def test_a_session_that_cannot_be_saved_connects_nothing():
    """What it says is SessionSaveTests.cs's; that C3DMCPSIGNIN says it and stops there is read here: the rest opens a window."""
    link = csharp("plugin/Civil3dMcpPlugin/ServiceLink.cs")
    assert link.count(".SaveSignIn(") == 1
    assert re.search(r"if \(SessionSave\.Failure\(\(\) => Files\.SaveSignIn\([^)]*\)\) is \{ \} (\w+)\) return \1;\s*var outcome = Start\(signIn\);", link)


def test_only_the_gate_with_the_token_and_the_list_opens_the_local_socket():
    runtime = csharp("plugin/Civil3dMcpPlugin/PluginRuntime.cs")
    assert "new CemJsonRpcGate((request, _) => RunAsync(request, local: true), Token, ReadOnlyCommands.All, ReadOnlyCommands.Refusal, Log)" in runtime
    assert "new LocalSocket(Port, gate.ProcessAsync)" in runtime and runtime.count("new LocalSocket(") == 1
    # A second Civil 3D that cannot open the port must not replace the first one's token.
    assert runtime.index("socket.Start()") < runtime.index("Token.Issue()")
    assert "if (local) ReadOnlyCommands.Require(method, parameters);" in csharp("plugin/Civil3dMcpPlugin/CommandDispatcher.cs")
    assert "IPAddress.Loopback" in csharp("plugin/Civil3dMcpPlugin/LocalSocket.cs")


def test_one_command_runs_one_write():
    assert "public void McpExecCommand() => CivilExecution.RunNextWrite();" in csharp("plugin/Civil3dMcpPlugin/PluginEntry.cs")


def test_the_plugin_the_server_and_setup_agree_on_port_8766():
    assert "public const int Default = 8766;" in csharp("plugin/Civil3dMcpPlugin/PortSetting.cs")
    assert 'PortSetting.Resolve(Environment.GetEnvironmentVariable("CIVIL3D_PORT"))' in csharp("plugin/Civil3dMcpPlugin/PluginRuntime.cs")
    assert LocalPort.DEFAULT == 8766
    setup = source("setup_claude.ps1")
    assert "[int]$Port = 8766" in setup and "$DefaultPort = 8766" in setup
    # Only another port is kept: a value left behind would move the plugin and not the server.
    assert re.search(r'if \(\$Port -ne \$DefaultPort\)[^\n]*\{[^\n]*SetEnvironmentVariable\("CIVIL3D_PORT", "\$Port", "User"\)', setup)


def test_no_code_falls_back_to_the_revit_mcps_8080():
    assert [line for line in code_lines() if re.search(r"\b8080\b", line.code)] == []
