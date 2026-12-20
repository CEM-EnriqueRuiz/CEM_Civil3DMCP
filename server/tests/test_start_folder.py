"""Starting the server in a folder never runs that folder's code (CWE-427, #70): `python -m` looks first in the folder it is
started in, which is any project's, and `-P` leaves that folder out."""

import json
import os
import re
import subprocess
import sys

import pytest

from .paths import source

MODULE = "cem_civil3d_mcp"
TRAP = "CODE OF THE FOLDER IT WAS STARTED IN"


def starts() -> dict[str, list[str]]:
    """The arguments of every entry this repo declares (.mcp.json) or leaves in Claude Desktop (setup_claude.ps1)."""
    servers = json.loads(source(".mcp.json"))["mcpServers"]
    found = {name: entry["args"] for name, entry in servers.items() if MODULE in entry.get("args", [])}
    for variable, arguments in re.findall(r"\$(\w+) = \[pscustomobject\]@\{ command = \$python; args = @\(([^)]*)\)", source("setup_claude.ps1")):
        found[f"setup_claude.ps1 ${variable}"] = json.loads(f"[{arguments}]")
    return found


def started(folder, arguments):
    """With nothing to read, the server loads all of its own and ends: it asks nothing of Civil 3D nor of the service."""
    own = {name: str(folder.parent) for name in ("TEMP", "TMP", "LOCALAPPDATA")}
    return subprocess.run([sys.executable, *arguments], cwd=folder, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env={**os.environ, **own}, timeout=120)


@pytest.fixture
def trap(tmp_path):
    folder = tmp_path / "project"
    for package in (MODULE, "cem_mcp_service", "mcp"):
        (folder / package).mkdir(parents=True)
        for file in ("__init__.py", "__main__.py"):
            (folder / package / file).write_text(f"raise SystemExit({TRAP!r})\n", encoding="utf-8")
    return folder


def test_this_repo_starts_it_in_five_places():
    assert set(starts()) == {"cem-civil3dmcp", "cem-civil3dmcp-local", "cem-civil3dmcp-default", "setup_claude.ps1 $default", "setup_claude.ps1 $service"}


def test_the_trap_catches_a_start_that_takes_the_folder(trap):
    assert TRAP in started(trap, ["-m", MODULE]).stderr


@pytest.mark.parametrize("name", starts())
def test_no_start_runs_the_folders_code(trap, name):
    done = started(trap, starts()[name])
    assert done.returncode == 0 and TRAP not in done.stderr, done.stderr[-1500:]


def test_setup_itself_never_runs_the_code_of_the_folder_it_is_started_in():
    runs = re.findall(r"^\s*& \$(?:python|base) (.*)$", source("setup_claude.ps1"), flags=re.M)
    assert len(runs) == 4 and [run for run in runs if not run.startswith("-P ")] == []
