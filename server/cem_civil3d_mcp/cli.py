"""`python -m cem_civil3d_mcp`: the server's command line.

- `--transport stdio` (the default, the cem-civil3dmcp-default entry): this computer's Civil 3D through the plugin's local
  socket, with no account and a lector's tools only.
- `--transport service --cem-api-cert F [--port 7447]`: the Civil3DMCP service (service.py), on 127.0.0.1 only. It asks the
  CEM_API of this machine who each caller is. Started by run_service.sh.
- `--transport bridge` (the cem-civil3dmcp and cem-civil3dmcp-local entries): a stdio server that forwards each request to
  the service, with the session the plugin saved when its user signed in. CEM_CIVIL3DMCP_HUB_URL names a service other
  than production's, and CEM_CIVIL3DMCP_SESSION one of the person's Civil 3D windows.

Windows only, as Civil 3D and its files' permissions are.
"""

import argparse
import os
import signal
import sys

from cem_mcp_service.cem_api_identity import CemApiIdentity
from cem_mcp_service.hub_bridge import HubBridge

from .profile import CIVIL3D
from .server import ReadOnlyMcpServer
from .service import Civil3dMcpService


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="cem-civil3d-mcp", description="Cemengal's Civil 3D MCP server (cem-civil3dmcp).", allow_abbrev=False)
    parser.add_argument("--transport", choices=("stdio", "service", "bridge"), default="stdio", help="stdio (default), service or bridge")
    parser.add_argument("--port", type=int, default=CIVIL3D.default_port, help=f"service only: default {CIVIL3D.default_port}, on 127.0.0.1")
    parser.add_argument("--cem-api-cert", default=None, help="service only (required): the certificate the CEM_API of this machine presents")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    options = parse_arguments(argv)
    if sys.platform != "win32":
        _fail("the Civil 3D MCP server runs on Windows only")
    if options.transport == "service":
        _run_service(options)
    elif options.transport == "bridge":
        _run_bridge()
    else:
        ReadOnlyMcpServer(log_level="WARNING").run("stdio")


def _run_bridge() -> None:
    try:
        bridge = HubBridge.of(CIVIL3D).from_env(os.environ)  # the address is checked before anything runs
    except ValueError as error:
        _fail(str(error))
    print(f"Civil 3D MCP bridge to {bridge.url} (stdio)", file=sys.stderr)
    bridge.run()


def _run_service(options: argparse.Namespace) -> None:
    try:
        identity = CemApiIdentity.of(CIVIL3D).on_this_machine(options.cem_api_cert)
        service = Civil3dMcpService(identity, port=options.port)
    except ValueError as error:
        _fail(str(error))
    try:
        listener = service.bind(options.port)
    except OSError as error:
        _fail(f"cannot bind 127.0.0.1:{options.port} ({error.strerror or error}); is another service running on it?")
    service.log.configure(sys.stderr)
    for stop in ("SIGINT", "SIGTERM", "SIGBREAK"):
        if hasattr(signal, stop):
            signal.signal(getattr(signal, stop), _unwind)
    print(f"Civil3DMCP service on http://127.0.0.1:{options.port}{CIVIL3D.mcp_path} (Civil 3D {CIVIL3D.connect_path}); "
          f"who each token is, through {identity.base_url}", file=sys.stderr)
    try:
        service.uvicorn_server().run(sockets=[listener])
    except KeyboardInterrupt:
        pass
    finally:
        listener.close()


def _fail(message: str) -> None:
    print(f"cem-civil3d-mcp: {message}", file=sys.stderr)
    sys.exit(2)


def _unwind(signum, frame) -> None:
    raise KeyboardInterrupt
