"""Root decision 0031 here (docs/decisions/0003): nothing of this repo writes under ACC (the Desktop Connector folder synced
to every colleague) or next to its own DLL or script. Logs and temporary files go to %TEMP%\\Cemengal\\Civil3DMCP. A new
write fails here until it goes through CEM_CSharpExtended's CemTempFolder or is listed below, with its reason."""

import re

from ..paths import REPO, csharp, source
from .repo_files import code_files, code_lines, without_comments

ALLOWED = {
    "plugin/Civil3dMcpPlugin/ViewCapture.cs": [
        r"scaled\.Save\(file, ImageFormat\.Png\)",  # the screenshot, at a CemTempFolder path (checked below)
    ],
    "plugin/Civil3dMcpPlugin/DrawingFile.cs": [
        r"acDoc\.Save\(\);",  # civil3d_save in place: the user's drawing, where it already is
        r"acDoc\.SaveAs\(SavePath\.Validate\(path\)\)",  # civil3d_save as: where the user asked, never under ACC
    ],
    "plugin/Civil3dMcpPlugin/LocalSocket.cs": [r"new MemoryStream\(\)"],
    "setup_claude.ps1": [
        r"New-Item -ItemType Directory -Force \$logs",  # %TEMP%\Cemengal\Civil3DMCP
        r"Start-Transcript -Path \$log -Append",  # the setup log, there
        r"-m venv \(Join-Path \$server \"\.venv\"\)",  # the server's environment, ignored by git
        r"Copy-Item \$src \$refs -Force",  # build input: Civil 3D's reference DLLs into C_References, ignored by git
        r"New-Item -ItemType Directory -Force \$contents",  # deploy: the per-user bundle
        r"Copy-Item \(Join-Path \$out \"\*\"\) \$contents",  # deploy: the published plugin into the bundle
        r"Set-Content -Encoding UTF8 \(Join-Path \$bundle \"PackageContents\.xml\"\)",  # deploy: the bundle's manifest
        r"Copy-Item \$cfg \"\$cfg\.bak-cem-civil3dmcp\" -Force",  # settings: a backup of the Claude config
        r"\[IO\.File\]::WriteAllText\(\$new,",  # settings: the Claude config the user asked setup to change, first beside it
        r"\[IO\.File\]::Replace\(\$new, \$cfg,",  # and then in its place
    ],
    "server/bench/templates.py": [
        r"skill\.path\.write_text\(marked",  # --mark-verified rewrites a template's verified: line (a source edit)
    ],
    "server/bench/live.py": [
        r"acc\.mkdir\(",  # an empty folder named as ACC's in %TEMP%\Cemengal\Civil3DMCP\Bench, to see it refused
    ],
    "server/bench/lab.py": [
        r"FOLDER\.mkdir\(",  # %TEMP%\Cemengal\Civil3DMCP\Bench
        r"file\.write_(bytes|text)\(",  # under FOLDER only
    ],
}
WRITE = {
    ".cs": r"\bFile\.(Write|Append|Create|Copy|Move|Open|Replace)\w*\(|new (FileStream|StreamWriter|MemoryStream)\(|Directory\.CreateDirectory\(|\.Save\(|\.SaveAs\(|GetTempPath\(|SpecialFolder\.",
    ".py": r"\bopen\(|\.write_(text|bytes)\(|\.mkdir\(|makedirs\(|shutil\.(copy|move)|\.rename\(|\.replace\(Path",
    ".ps1": r"(?i)\b(Start-Transcript|Out-File|Set-Content|Add-Content|Copy-Item|New-Item|Move-Item)\b|::(Write|Append|Replace)\w*\(|\s>>?\s*\"?(?!nul\b|\$null\b)[%$A-Za-z]|-m venv",
    ".bat": r"(?i)\s>>?\s*\"?(?!nul\b)[%$A-Za-z]",
}


def offenders(suffix: str) -> list[str]:
    return [str(line) for line in code_lines(suffix) if re.search(WRITE[suffix], line.code)
            and not any(re.search(allowed, line.code) for allowed in ALLOWED.get(line.path, []))]


def test_nothing_writes_but_the_listed_places():
    assert [hit for suffix in WRITE for hit in offenders(suffix)] == []


def test_every_listed_place_is_still_there():
    lines = code_lines()
    gone = [(path, allowed) for path, places in ALLOWED.items() for allowed in places
            if not any(line.path == path and re.search(allowed, line.code) for line in lines)]
    assert gone == []


def test_no_code_names_an_acc_path_but_the_rule_that_refuses_it():
    hits = [line for line in code_lines() if re.search(r"ACCDocs|\\DC\\", line.code, re.I)]
    assert [(line.path, line.code.strip()) for line in hits] == [
        ("plugin/Civil3dMcpPlugin/SavePath.cs", 'private const string AccFolder = "ACCDocs";'),
        ("server/bench/live.py", 'acc = FOLDER / "ACCDocs" / "Project"')]  # an empty folder of that name in %TEMP%, to see it refused


def test_the_plugin_never_derives_a_path_from_its_own_assembly():
    own = r"\bAssembly\.Location|GetExecutingAssembly\(\)|AppContext\.BaseDirectory|AppDomain\.CurrentDomain\.BaseDirectory|\bCodeBase\b"
    assert [str(line) for line in code_lines(".cs") if re.search(own, line.code)] == []


def test_the_screenshot_and_the_log_go_through_cem_temp_folder():
    assert 'var file = CemTempFolder.NewArtifactFile(PluginRuntime.TempApp, "Screenshots", "capture", ".png");' in csharp("plugin/Civil3dMcpPlugin/ViewCapture.cs")
    runtime = csharp("plugin/Civil3dMcpPlugin/PluginRuntime.cs")
    assert 'public const string TempApp = "Civil3DMCP";' in runtime and 'CemTempFolder.AppendLog(TempApp, "plugin",' in runtime


def test_the_bundle_ships_the_shared_libraries():
    project, setup = source("plugin/Civil3dMcpPlugin/Civil3dMcpPlugin.csproj"), source("setup_claude.ps1")
    for name in ("CEM_CSharpExtended", "CEM_CSharpExtended.Connection.Service"):
        assert f'<ProjectReference Include="..\\..\\..\\..\\CEM_CSharpExtended\\{name}\\{name}.csproj" />' in project
        assert f'"{name}.dll"' in setup
    assert 'Copy-Item (Join-Path $out "*") $contents -Recurse' in setup


def test_the_scan_sees_code_and_not_comments():
    assert {"setup_claude.ps1", "plugin/Civil3dMcpPlugin/PluginEntry.cs", "server/cem_civil3d_mcp/cli.py", "server/run_service.sh"} <= {
        path.relative_to(REPO).as_posix() for path in code_files()}
    assert without_comments('"""doc\n8080"""\nx = "8766"  # 8080\n', ".py").split() == ["x", "=", '"8766"']
    assert without_comments("a(); // 8080\n/* 8080\n*/ b(\"http://x\");", ".cs").split() == ["a();", "b(\"http://x\");"]
