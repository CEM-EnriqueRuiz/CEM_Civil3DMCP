"""The live bench's laboratory, on this computer only: the real Civil3DMCP service on its port, beside a stand-in for
CEM_API's `/auth/me` that knows one invented person, with one invented token per role. No real account is ever used.

Civil 3D attaches as that person with the session of `sign_in()`, which must be there before the plugin loads. `sign_out()`
deletes what sign_in created. Everything else the bench writes goes to %TEMP%\\Cemengal\\Civil3DMCP\\Bench.

`python -m bench.lab` runs the laboratory until Ctrl-C, for a hand test; `--timeout 5` gives a call five seconds.
"""

import argparse
import asyncio
import base64
import contextlib
import functools
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from cem_civil3d_mcp import cli
from cem_civil3d_mcp.profile import CIVIL3D
from cem_civil3d_mcp.service import Civil3dMcpService

FOLDER = Path(tempfile.gettempdir()) / "Cemengal" / "Civil3DMCP" / "Bench"
USER_FOLDER = CIVIL3D.user_dir()  # %LOCALAPPDATA%\Cemengal\Civil3DMCP, where the plugin looks
LIBRARY = Path(__file__).resolve().parents[4] / "CEM_CSharpExtended" / "CEM_CSharpExtended.Connection.Service"
TOKENS = {role: f"bench-invented-{role}-0123456789abcdef" for role in ("lector", "editor", "admin")}


def keep(name: str, content: str | bytes) -> Path:
    """A file of this bench."""
    file = FOLDER / name
    FOLDER.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        file.write_bytes(content)
    else:
        file.write_text(content, encoding="utf-8", newline="\n")
    return file


class CemApiStandIn(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        role = next((r for r, token in TOKENS.items() if self.headers.get("Authorization") == f"Bearer {token}"), None)
        known = self.path == "/auth/me" and role is not None
        body = json.dumps({"id": 1, "email": "bench@example.com", "full_name": "Bench", "is_active": True, "role": role} if known else {}).encode()
        self.send_response(200 if known else 401)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:
        pass


class Lab:
    """`with Lab() as lab`: the stand-in and the service, the same process NES runs, answering on 127.0.0.1:7447."""

    def __init__(self, call_timeout: float | None = None):
        self.call_timeout = call_timeout

    def __enter__(self) -> "Lab":
        cert, key = keep("cert.pem", ""), keep("key.pem", "")
        openssl = shutil.which("openssl") or r"C:\Program Files\Git\mingw64\bin\openssl.exe"
        subprocess.run([openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=localhost",
                        "-addext", "subjectAltName=DNS:localhost,IP:127.0.0.1", "-keyout", str(key), "-out", str(cert)], check=True, capture_output=True)
        self._cem_api = ThreadingHTTPServer(("127.0.0.1", 0), CemApiStandIn)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert, key)
        self._cem_api.socket = context.wrap_socket(self._cem_api.socket, server_side=True)
        threading.Thread(target=self._cem_api.serve_forever, daemon=True).start()
        service = [sys.executable, "-m", "bench.lab", "--service", "--timeout", str(self.call_timeout or CIVIL3D.call_timeout), "--cert", str(cert)]
        self._service = subprocess.Popen(service, env={**os.environ, "CEM_API_PORT": str(self._cem_api.server_port)}, cwd=Path(__file__).resolve().parents[1])
        self._wait_for_service()
        return self

    def __exit__(self, *exc) -> None:
        self._service.terminate()
        self._service.wait(20)
        self._cem_api.shutdown()

    def _wait_for_service(self) -> None:
        for _ in range(100):
            with contextlib.suppress(httpx.HTTPError):
                httpx.get(f"http://127.0.0.1:{CIVIL3D.default_port}{CIVIL3D.mcp_path}", trust_env=False)
                return
            if self._service.poll() is not None:
                raise SystemExit(f"the service did not start (is port {CIVIL3D.default_port} free?)")
            time.sleep(0.2)
        raise SystemExit("the service does not answer")

    @contextlib.asynccontextmanager
    async def client(self, role: str, session: str | None = None):
        """An MCP client with that role, on one Civil 3D when `session` names it."""
        headers = {"Authorization": f"Bearer {TOKENS[role]}", **({CIVIL3D.session_header: session} if session else {})}
        async with httpx.AsyncClient(headers=headers, timeout=CIVIL3D.bridge_timeout, trust_env=False) as http:
            async with streamable_http_client(f"http://127.0.0.1:{CIVIL3D.default_port}{CIVIL3D.mcp_path}", http_client=http) as (read, write, _):
                async with ClientSession(read, write) as mcp:
                    await mcp.initialize()
                    yield Client(mcp)


class Client:
    def __init__(self, mcp: ClientSession):
        self.mcp = mcp

    async def ask(self, tool: str, **arguments) -> tuple[bool, str, list]:
        """Whether it went well, the text, and every block."""
        answer = await self.mcp.call_tool(tool, arguments)
        return not answer.isError, "\n".join(b.text for b in answer.content if b.type == "text"), answer.content

    async def get(self, tool: str, **arguments):
        """The result as JSON; an error of the tool is an exception with its words."""
        good, text, _ = await self.ask(tool, **arguments)
        if not good:
            raise RuntimeError(text)
        return json.loads(text)

    async def send(self, text: str) -> None:
        """Types `text` on the command line. It runs after this call: wait for its effect with `until`."""
        await self.get("civil3d_query", code=f"Document.SendStringToExecute({json.dumps(text)}, true, false, false); return 0;")

    async def until(self, expected, read, seconds: float = 20):
        """What `read` gives once it is `expected`, or the last it gave when the time is up."""
        end = time.monotonic() + seconds
        while (value := await read()) != expected and time.monotonic() < end:
            await asyncio.sleep(0.5)
        return value

    async def windows(self, count: int = 1, seconds: float = 600) -> list[str]:
        """The ids of the Civil 3D windows, once there are that many."""
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            _, text, _ = await self.ask(CIVIL3D.sessions_tool)
            ids = re.findall(r"\b[0-9a-f]{32}\b", text)
            if len(ids) >= count:
                return ids
            await asyncio.sleep(2)
        raise SystemExit(f"{count} Civil 3D did not attach in {seconds:.0f} s")


def sign_in() -> None:
    """The invented admin's session for this computer's service, written by the library the plugin uses. It stops when this
    Windows user already has files of the plugin: they are not the bench's."""
    if USER_FOLDER.exists():
        raise SystemExit(f"{USER_FOLDER} is already there: it is not the bench's. Nothing was changed.")
    _library("$files.SaveSignIn((New-Object CEM_CSharpExtended.Connection.Service.CemServiceSignIn "
             f"([CEM_CSharpExtended.Connection.Service.CemServiceChoice]::ThisComputer, '{TOKENS['admin']}')))")


def sign_out() -> None:
    """Deletes the files sign_in and the plugin left there, by their names, and the folder when nothing else is in it."""
    for file in USER_FOLDER.glob("*") if USER_FOLDER.is_dir() else []:
        if re.fullmatch(r"service\.json|token|session-token(\.[0-9a-f]{32})?", file.name):
            file.unlink()
    with contextlib.suppress(OSError):
        USER_FOLDER.rmdir()


def _library(command: str) -> None:
    built = sorted(LIBRARY.glob("bin/*/net48/CEM_CSharpExtended.Connection.Service.dll"))
    if not built:
        raise SystemExit(f"build {LIBRARY.name} for net48 first")
    app = (f"'{CIVIL3D.user_folder[1]}', '{CIVIL3D.path_prefix}', {CIVIL3D.default_port}, '{CIVIL3D.service_label}', '{CIVIL3D.app}'")
    # PowerShell has no binding redirects: each dependency is the one beside the library, whatever version was asked for.
    beside = ("using System; using System.IO; using System.Reflection; public static class Beside { public static void Resolve(string folder) { "
              "AppDomain.CurrentDomain.AssemblyResolve += (s, e) => { var file = Path.Combine(folder, new AssemblyName(e.Name).Name + \".dll\"); "
              "return File.Exists(file) ? Assembly.LoadFrom(file) : null; }; } }")
    script = (f"$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'; Add-Type -TypeDefinition '{beside}'; [Beside]::Resolve('{built[-1].parent}'); Add-Type -Path '{built[-1]}'; "
              f"$files = New-Object CEM_CSharpExtended.Connection.Service.CemServiceFiles (New-Object CEM_CSharpExtended.Connection.Service.CemServiceApp ({app})); {command}")
    encoded = base64.b64encode(script.encode("utf-16-le")).decode()  # no quotes for the command line to change
    subprocess.run(["powershell", "-NoProfile", "-OutputFormat", "Text", "-EncodedCommand", encoded], check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--timeout", type=float, default=CIVIL3D.call_timeout, help="seconds for a call")
    parser.add_argument("--service", action="store_true", help=argparse.SUPPRESS)  # the service's own process
    parser.add_argument("--cert", help=argparse.SUPPRESS)
    options = parser.parse_args()
    if options.service:
        cli.Civil3dMcpService = functools.partial(Civil3dMcpService, profile=replace(CIVIL3D, call_timeout=options.timeout, bridge_timeout=None))
        cli.main(["--transport", "service", "--cem-api-cert", options.cert])
        return
    sign_in()
    try:
        with Lab(options.timeout):
            print("Load the plugin in Civil 3D now; Ctrl-C ends the bench.")
            with contextlib.suppress(KeyboardInterrupt):
                threading.Event().wait()
    finally:
        sign_out()


if __name__ == "__main__":
    main()
