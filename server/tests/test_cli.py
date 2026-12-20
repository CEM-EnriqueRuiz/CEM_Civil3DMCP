"""The command line: what each transport starts, and what it refuses before anything listens."""

import subprocess
import sys

import pytest

from cem_mcp_service.hub_bridge import HubBridge

from cem_civil3d_mcp import cli
from cem_civil3d_mcp.profile import CIVIL3D


def test_stdio_is_the_default_and_the_service_has_its_port():
    options = cli.parse_arguments([])
    assert (options.transport, options.port, options.cem_api_cert) == ("stdio", 7447, None)
    for wrong in (["--transport", "http"], ["--transp", "stdio"], ["--host", "0.0.0.0"]):
        with pytest.raises(SystemExit):
            cli.parse_arguments(wrong)


def test_each_transport_starts_its_own(monkeypatch):
    started = []
    monkeypatch.setattr(cli.ReadOnlyMcpServer, "run", lambda self, transport: started.append(transport))
    monkeypatch.setattr(HubBridge, "run", lambda self: started.append(self.url))
    cli.main([])
    cli.main(["--transport", "bridge"])
    monkeypatch.setenv(CIVIL3D.url_env, "http://localhost:7447/civil3d/mcp")
    cli.main(["--transport", "bridge"])
    assert started == ["stdio", "https://vpn.cemengal.app/civil3d/mcp", "http://localhost:7447/civil3d/mcp"]


@pytest.mark.parametrize("arguments, env, why", [
    (["--transport", "service"], {}, "certificate is missing"),
    (["--transport", "service", "--cem-api-cert", "missing.pem"], {}, "certificate is missing: missing.pem"),
    (["--transport", "bridge"], {CIVIL3D.url_env: "http://example.com/civil3d/mcp"}, "CEM_CIVIL3DMCP_HUB_URL must be an https address"),
])
def test_what_it_refuses(arguments, env, why, monkeypatch, capsys):
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    with pytest.raises(SystemExit) as stopped:
        cli.main(arguments)
    assert stopped.value.code == 2 and why in capsys.readouterr().err


def test_without_the_shared_core_one_line_says_how_to_install_it():
    code = ("import importlib.util as u; real = u.find_spec\n"
            "u.find_spec = lambda name, *a: None if name == 'cem_mcp_service' else real(name, *a)\nimport cem_civil3d_mcp")
    run = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert run.returncode == 1 and run.stderr.strip().count("\n") == 0 and "pip install -e <CEM_PythonExtended>/software_mcp -e ." in run.stderr
