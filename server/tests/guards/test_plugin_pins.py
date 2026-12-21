"""What the plugin (C#, which runs only inside Civil 3D) and the server must agree on, read in their source."""

import re
import xml.etree.ElementTree as ET

from cem_civil3d_mcp.connection import LocalPort
from cem_civil3d_mcp.profile import CIVIL3D
from cem_civil3d_mcp.server import ReadOnlyMcpServer
from cem_civil3d_mcp.tools import ALL_TOOLS

from ..paths import PLUGIN, csharp, source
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


def constant(name: str) -> str:
    """A text of RibbonPlace.cs, with the constants it is made of."""
    value = re.search(rf'public const string {name} = (\$?)"([^"]*)";', csharp("plugin/Civil3dMcpPlugin/RibbonPlace.cs"))
    return re.sub(r"\{(\w+)\}", lambda inner: constant(inner[1]), value[2]) if value[1] else value[2]


def test_every_text_that_says_how_to_sign_in_names_the_button_where_it_is():
    assert (constant("ButtonName"), constant("TabTitle"), constant("PanelTitle")) == (CIVIL3D.button, "Cemengal", "CEM_AI")
    where = f"{CIVIL3D.button} (Cemengal tab, panel CEM_AI)"
    assert constant("Where") == where
    assert CIVIL3D.sign_in == f"in Civil 3D, press {where} and sign in"
    assert f"press {where}" in ReadOnlyMcpServer.REFUSAL and f"press {where}" in source("server/cem_civil3d_mcp/connection.py")
    assert f"press {where}" in source("setup_claude.ps1") and f"**`{CIVIL3D.button}`**" in source("README.md")
    assert f"the {CIVIL3D.button} button" in CIVIL3D.sessions_tool_description


def test_the_person_reads_spanish_and_the_agent_english():
    """The dialogs, the button's help and the command line are the person's (#76); an error of a call is the agent's."""
    assert constant("WhereToPress") == f"{CIVIL3D.button} (pestaña Cemengal, panel CEM_AI)"
    assert {line.path for line in code_lines(".cs") if re.search(r"RibbonPlace\.Where\b", line.code)} == {"plugin/Civil3dMcpPlugin/ReadOnlyCommands.cs"}
    assert csharp("plugin/Civil3dMcpPlugin/ServiceLink.cs").count("pulse {RibbonPlace.WhereToPress}") == 3
    said = re.compile(r'Notices\.(?:Say|Post)\(|Civil3D MCP(?::| \{)|MainInstruction|ToolTip =|new TaskDialogButton\(|Dialog\(|new\(SignInEnd\.')
    english = re.compile(r"\b(the|is|are|not|and|with|sign|press|run|port|closed|connected|failed|could|session|service|already|this)\b", flags=re.I)
    hits = []
    for line in code_lines(".cs"):
        if said.search(line.code) and "/Civil3dMcpPlugin/" in line.path:
            for text in re.findall(r'"([^"]*)"', line.code):
                if english.search(re.sub(r"\{[^{}]*\}", "", text)):
                    hits.append(f"{line.path}: {text}")
    assert hits == []


def test_the_choice_says_what_every_program_says():
    """«Iniciar sesión» and «Cerrar la conexión»: the words of Revit, Navisworks and AutoCAD for the same choice (#76)."""
    choices = re.findall(r'new TaskDialogButton\((\w+), (\$?"[^"]*")\)', csharp("plugin/Civil3dMcpPlugin/ButtonHost.cs"))
    assert choices == [("SignInId", '"Iniciar sesión"'), ("CloseId", '"Cerrar la conexión"')]


def test_why_it_is_not_connected_is_the_newest_reason_and_never_a_port_it_does_not_have():
    link = csharp("plugin/Civil3dMcpPlugin/ServiceLink.cs")
    assert re.search(r"NotConnectedBecause => Link\.Detail is \{ \} detail \? [^;]* : Because\(Link\.EndedBecause\);", link)
    assert "SignInResult.WithoutService(PluginRuntime.SocketIsOpen)" in link
    # The window too: a second Civil 3D, without a port of its own, gets no choice before it.
    assert "CemServiceLoginDialog.Ask(window, App, Files.ReadChoice(), NotConnectedBecause)" in link


def test_the_four_commands_of_a_person_are_still_there():
    entry = csharp("plugin/Civil3dMcpPlugin/PluginEntry.cs")
    assert re.findall(r'CommandMethod\("(C3DMCP\w+)"', entry) == ["C3DMCPSIGNIN", "C3DMCPSTART", "C3DMCPSTOP", "C3DMCPSTATUS"]


def test_only_a_person_opens_the_sign_in_window():
    """Every line that can lead to it, the whole list: only the button and C3DMCPSIGNIN start it, never the load of the
    plugin, a session that expires nor the ribbon (the main rule of CEMENGAL/CEM_Workspace#76)."""
    leads = re.compile(r"CemServiceLoginDialog|(?<!login\.)\bSignIn\b|\bSignInCommand\b|\bnew (ButtonPress|ButtonHost|PressCommand)\b|\bButtonPress \w+ =|"
                       r"\bPress\.|\.Press\b|SendStringToExecute")
    found: dict[str, list[str]] = {}
    for line in code_lines(".cs"):
        if leads.search(line.code):
            found.setdefault(line.path.removeprefix("plugin/Civil3dMcpPlugin/"), []).append(line.code.strip())
    assert found == {
        "ButtonHost.cs": [
            "public static readonly ButtonPress Press = new(new ButtonHost());",  # the only one, so that only one asks at a time
            "public SignInResult SignIn(bool withSavedSession) => ServiceLink.SignIn(App.MainWindow.Handle, withSavedSession);",
            "SignInId => ButtonChoice.SignIn,",
        ],
        "ButtonPress.cs": [
            "public enum ButtonChoice { Dismissed, SignIn, Close }",
            "SignInResult SignIn(bool withSavedSession);",
            "public void SignIn() => OneAtATime(() => civil3D.SignIn(withSavedSession: true).Message, Notice);",
            "ButtonChoice.SignIn => Words(civil3D.SignIn(withSavedSession: false)),",
            "var result = civil3D.SignIn(withSavedSession: true);",
        ],
        "CivilExecution.cs": ['doc.SendStringToExecute("_MCPEXEC ", true, false, false);'],  # never C3DMCPSIGNIN
        "PluginEntry.cs": ["public void SignInCommand() => ButtonHost.Press.SignIn();"],
        "RibbonHost.cs": ["CommandHandler = new PressCommand(),", "public void Execute(object? parameter) => ButtonHost.Press.Run();"],
        "ServiceLink.cs": [
            "public static SignInResult SignIn(IntPtr window, bool withSavedSession)",
            "var login = CemServiceLoginDialog.Ask(window, App, Files.ReadChoice(), NotConnectedBecause);",
        ],
    }


def test_autodesks_dlls_are_only_compiled_against():
    """None goes into the bundle, and setup copies each one the project names from the person's own Civil 3D."""
    references = ET.parse(PLUGIN / "Civil3dMcpPlugin.csproj").getroot().findall(".//Reference")
    assert [r.get("Include") for r in references if r.findtext("Private") != "False"] == []
    files = sorted(r.findtext("HintPath").rpartition("\\")[2].lower() for r in references)
    copied = re.search(r'foreach \(\$dll in ([^)]*AcDbMgd[^)]*)\)', source("setup_claude.ps1"))[1]
    assert files == sorted(name.lower() for name in re.findall(r'"([^"]+)"', copied)) and "adwindows.dll" in files


def test_only_a_civil_3d_that_can_load_the_dll_is_told_to():
    """Civil 3D 2025 and 2026 (R25) run on .NET 8, and 2027 (R26) on .NET 10: an older one cannot load the newer's DLL."""
    framework = ET.parse(PLUGIN / "Civil3dMcpPlugin.csproj").getroot().findtext(".//TargetFramework")
    series = re.search(r'<RuntimeRequirements [^>]*Platform="Civil3D" SeriesMin="([^"]+)"', source("setup_claude.ps1"))[1]
    assert series == {"net8.0-windows": "R25.0", "net10.0-windows": "R26.0"}[framework]


def test_health_names_civil_3d_and_not_autocad():
    """The PRODUCT variable says "AutoCAD" in Civil 3D too (seen in Civil 3D 2027, 2026-12-20)."""
    reads = csharp("plugin/Civil3dMcpPlugin/DrawingReads.cs")
    assert "product = Product()," in reads and '"ProductNameGlob"' in reads and '"PRODUCT"' not in reads


def test_the_buttons_icons_are_inside_the_dll():
    embedded = {e.get("LogicalName"): e.get("Include") for e in ET.parse(PLUGIN / "Civil3dMcpPlugin.csproj").getroot().findall(".//EmbeddedResource")}
    assert sorted(embedded) == ["CEM_Civil3DMCP16.png", "CEM_Civil3DMCP32.png"]
    for name, size in (("CEM_Civil3DMCP16.png", 16), ("CEM_Civil3DMCP32.png", 32)):
        image = (PLUGIN / embedded[name].replace("\\", "/")).read_bytes()
        assert image[:8] == b"\x89PNG\r\n\x1a\n" and image[16:24] == size.to_bytes(4, "big") * 2
    assert 'GetManifestResourceStream($"{RibbonPlace.ButtonName}{size}.png")' in csharp("plugin/Civil3dMcpPlugin/RibbonHost.cs")


def test_a_session_that_cannot_be_saved_connects_nothing():
    """What it says is SessionSaveTests.cs's; that the sign-in says it and stops there is read here: the rest opens a window."""
    link = csharp("plugin/Civil3dMcpPlugin/ServiceLink.cs")
    assert link.count(".SaveSignIn(") == 1
    assert re.search(r"if \(SessionSave\.Failure\(\(\) => Files\.SaveSignIn\([^)]*\)\) is \{ \} (\w+)\) return new\(SignInEnd\.NotSaved, \1\);\s*var outcome = Start\(signIn\);", link)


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


def test_what_waits_when_the_link_closes_is_told_so():
    """The link says it closed with a token; what a write does then is WriteQueueTests.cs's, and that it gets there is read here."""
    assert "(request, closed) => PluginRuntime.RunAsync(request, local: false, closed)" in csharp("plugin/Civil3dMcpPlugin/ServiceLink.cs")
    assert "CommandDispatcher.DispatchAsync(method, parameters, local, closed)" in csharp("plugin/Civil3dMcpPlugin/PluginRuntime.cs")
    execution = csharp("plugin/Civil3dMcpPlugin/CivilExecution.cs")
    assert ".WaitAsync(sent, StartTimeout, closed)" in execution and "if (closed.IsCancellationRequested) throw JsonRpcDispatchException.LinkClosed();" in execution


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
