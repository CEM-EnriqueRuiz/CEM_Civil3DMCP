"""How the server is installed, declared and started: the three entries, the installer, the shared core, the service's start
script, and nothing left of the Node server it replaced (#70)."""

import json
import re
import subprocess
import tomllib

from cem_civil3d_mcp.profile import CIVIL3D

from ..paths import REPO, SERVER, source

PYTHON = "${CEM_CIVIL3DMCP_PYTHON:-server\\.venv\\Scripts\\python.exe}"
RUN = ["-P", "-m", "cem_civil3d_mcp"]  # -P: never the code of the folder it starts in (test_start_folder.py)
BRIDGE = [*RUN, "--transport", "bridge"]


def test_mcp_json_declares_the_three_entries():
    """cem-civil3dmcp is the service in production; -local, the one on this computer; -default, no service and no account."""
    servers = json.loads(source(".mcp.json"))["mcpServers"]
    assert {name: entry for name, entry in servers.items() if "civil3d" in name} == {
        "cem-civil3dmcp-default": {"type": "stdio", "command": PYTHON, "args": RUN},
        "cem-civil3dmcp-local": {"type": "stdio", "command": PYTHON, "args": BRIDGE,
                                 "env": {CIVIL3D.url_env: f"http://localhost:{CIVIL3D.default_port}{CIVIL3D.mcp_path}"}},
        "cem-civil3dmcp": {"type": "stdio", "command": PYTHON, "args": BRIDGE},
    }


def test_setup_registers_the_two_a_person_uses_and_removes_the_node_one():
    setup = source("setup_claude.ps1")
    assert 'args = @("-P", "-m", "cem_civil3d_mcp") }' in setup and 'args = @("-P", "-m", "cem_civil3d_mcp", "--transport", "bridge") }' in setup
    assert re.findall(r'-NotePropertyName "([\w-]+)" -NotePropertyValue \$\w+ -Force', setup) == ["cem-civil3dmcp-default", "cem-civil3dmcp"]
    assert 'foreach ($old in "civil3d", "cem-civil3dmcp-local")' in setup


def test_nothing_tells_anyone_to_build_or_run_the_node_server():
    node = re.compile(r"\bnpm\s+(install|ci|run|test|i)\b|build[/\\]+index\.js|\bpackage(-lock)?\.json\b|tsconfig\.json|cem-temp\.cjs|\.(test\.mjs|cjs)\b")
    listed = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=REPO, capture_output=True, text=True, check=True).stdout
    hits = []
    for path in listed.splitlines():
        file = REPO / path
        if not file.is_file() or path == "server/tests/guards/test_install.py" or file.suffix == ".png":
            continue
        hits += [f"{path}:{n}" for n, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1) if node.search(line)]
    assert hits == []


def test_the_shared_core_is_never_a_declared_dependency():
    # It is not on PyPI: pip could fetch a stranger's package of that name.
    project = tomllib.loads((SERVER / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    declared = [*project["dependencies"], *(d for extra in project["optional-dependencies"].values() for d in extra)]
    assert [d for d in declared if d.startswith("cem")] == []


def test_the_service_starts_with_the_shared_script_and_the_profiles_names():
    script = source("server/run_service.sh")
    assert 'SHARED="$HERE/../../../CEM_PythonExtended/software_mcp/run_service.sh"' in script
    assert (f"--module cem_civil3d_mcp --label {CIVIL3D.service_label} --path {CIVIL3D.path_prefix} --port {CIVIL3D.default_port} "
            f'--env CEM_CIVIL3DMCP --server-dir "$HERE" "$@"') in script
