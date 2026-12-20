"""setup_claude.ps1 and the person's Claude configuration, which holds other servers' tokens (#70, SEC-2 and QA-5 of the review
of 2026-12-20): never shown nor logged, and changed whole or not at all.

The script's own beginning, its part 6 and its end run as they are written, on folders made here; its other parts install
packages and build the plugin, so they never run."""

import json
import os
import subprocess
from pathlib import Path

import pytest
import win32con
import win32file

from .paths import source

SECRET = "invented-token-of-another-server"
PYTHON = r"C:\x\server\.venv\Scripts\python.exe"
OTHER = {"command": "npx", "args": ["-y", "x", "--key", SECRET], "env": {"API_KEY": SECRET}}
UNREADABLE = {
    "cut": '{"mcpServers": {"other": {"env": {"K": "%s"}}' % SECRET,
    "a comma too many": '{"mcpServers": {"other": {"env": {"K": "%s",,}}}}' % SECRET,
    "the same name twice": '{"mcpServers": {"a": {"env": {"K": "%s"}}, "A": {}}}' % SECRET,
    "only text": '"%s"' % SECRET,
    "a list": '[{"K": "%s"}]' % SECRET,
    "empty": "",
}


class Setup:
    """One computer: its Claude configuration, and what the script said on the screen and in its log."""

    def __init__(self, folder: Path, text: str):
        self.folder = folder
        self.config = folder / "Roaming" / "Claude" / "claude_desktop_config.json"
        self.config.parent.mkdir(parents=True)
        self.config.write_text(text, encoding="utf-8")
        self.copy = self.config.with_name(self.config.name + ".bak-cem-civil3dmcp")

    def run(self, port: int = 8766) -> int:
        script = source("setup_claude.ps1")
        log, python, claude = (script.index(part) for part in ("$logs = Join-Path", "# ---- 1. Python MCP server", "# ---- 6. Register with Claude"))
        given = f"$ErrorActionPreference = 'Stop'; $Port = {port}; $DefaultPort = 8766; $python = '{PYTHON}'; $repo = $contents = 'x'\n"
        part = self.folder / "part.ps1"
        part.write_text(given + script[log:python] + script[claude:], encoding="utf-8-sig")
        own = {"APPDATA": "Roaming", "LOCALAPPDATA": "Local", "TEMP": "Temp", "TMP": "Temp"}
        for name in own.values():
            (self.folder / name).mkdir(exist_ok=True)
        done = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(part)], cwd=self.folder,
                              env={**os.environ, **{name: str(self.folder / own[name]) for name in own}}, capture_output=True, text=True, errors="replace", timeout=120)
        self.screen = done.stdout + done.stderr
        self.log = next((self.folder / "Temp" / "Cemengal" / "Civil3DMCP").glob("setup-*.log")).read_text(encoding="utf-8-sig", errors="replace")
        return done.returncode

    def beside(self) -> set[str]:
        return {file.name for file in self.config.parent.iterdir()}


def held(file: Path, share: int):
    """The file as another program has it open."""
    return win32file.CreateFile(str(file), win32con.GENERIC_READ, share, None, win32con.OPEN_EXISTING, 0, None)


def flat(text: str) -> str:
    return "".join(text.split())  # the screen and the log cut their lines anywhere


def assert_left_as_it_was(setup: Setup, text: str):
    assert setup.config.read_text(encoding="utf-8") == text
    assert SECRET not in flat(setup.screen) and SECRET not in flat(setup.log)


def test_its_entries_go_in_and_everything_else_stays(tmp_path):
    before = {"globalShortcut": "Ctrl+Ñ", "preferences": {"menuBarEnabled": False, "list": ["one"]}, "mcpServers": {"other": OTHER}}
    node = {"cem-civil3dmcp-local": {"command": r"C:\Program Files\nodejs\node.exe", "args": ["index.js"]}}
    text = json.dumps({**before, "mcpServers": {"other": OTHER, **node}}, ensure_ascii=False)
    setup = Setup(tmp_path, text)
    assert setup.run(port=8799) == 0, setup.screen
    start = ["-P", "-m", "cem_civil3d_mcp"]
    assert json.loads(setup.config.read_text(encoding="utf-8")) == {**before, "mcpServers": {
        "other": OTHER,
        "cem-civil3dmcp-default": {"command": PYTHON, "args": start, "env": {"CIVIL3D_PORT": "8799"}},
        "cem-civil3dmcp": {"command": PYTHON, "args": [*start, "--transport", "bridge"]}}}
    assert setup.copy.read_text(encoding="utf-8") == text
    assert setup.beside() == {setup.config.name, setup.copy.name}
    assert SECRET not in flat(setup.screen) and SECRET not in flat(setup.log)


@pytest.mark.parametrize("text", UNREADABLE.values(), ids=UNREADABLE)
def test_a_configuration_it_cannot_read_is_named_and_never_shown(tmp_path, text):
    setup = Setup(tmp_path, text)
    setup.copy.write_text("a good copy of before", encoding="utf-8")
    assert setup.run() == 1
    assert_left_as_it_was(setup, text)
    assert flat(f"SETUP FAILED: {setup.config} could not be read as valid JSON") in flat(setup.screen)
    assert setup.copy.read_text(encoding="utf-8") == "a good copy of before"


def test_a_configuration_another_program_holds_is_named_too(tmp_path):
    text = json.dumps({"mcpServers": {"other": OTHER}})
    setup = Setup(tmp_path, text)
    handle = held(setup.config, share=0)
    try:
        assert setup.run() == 1
    finally:
        handle.Close()
    assert_left_as_it_was(setup, text)
    assert flat(f"SETUP FAILED: {setup.config} could not be read as valid JSON") in flat(setup.screen)


def test_the_configuration_changes_in_one_step(tmp_path):
    """Written over, a write cut half way would leave half a file. A second name of the same file tells one from the other."""
    text = json.dumps({"mcpServers": {"other": OTHER}})
    setup = Setup(tmp_path, text)
    second = tmp_path / "second-name.json"
    os.link(setup.config, second)
    assert setup.run() == 0, setup.screen
    assert "cem-civil3dmcp" in setup.config.read_text(encoding="utf-8")
    assert second.read_text(encoding="utf-8") == text


def test_a_change_that_fails_leaves_the_configuration_and_nothing_beside_it(tmp_path):
    text = json.dumps({"mcpServers": {"other": OTHER}})
    setup = Setup(tmp_path, text)
    handle = held(setup.config, share=win32con.FILE_SHARE_READ | win32con.FILE_SHARE_WRITE)  # it can be read, not replaced
    try:
        assert setup.run() == 1
    finally:
        handle.Close()
    assert_left_as_it_was(setup, text)
    assert setup.beside() == {setup.config.name, setup.copy.name}  # no other file with the tokens
