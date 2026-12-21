"""The client of the plugin's local socket: JSON-RPC 2.0 to 127.0.0.1:8766, with the socket's token.

The default mode's way in (stdio): this computer's Civil 3D without a CEM sign-in. One TCP connection per request, as
before: the request is one JSON object, the plugin answers with another and closes. The socket runs a lector's commands
only (plugin/Civil3dMcpPlugin/ReadOnlyCommands.cs), whoever calls it.

- The token is the file the plugin writes when it opens the socket, readable by this Windows user only. It is read on
  every call, so a Civil 3D that restarted needs nothing, and it never reaches a log line or an error.
- CIVIL3D_PORT, CIVIL3D_CONNECT_TIMEOUT and CIVIL3D_COMMAND_TIMEOUT (both in ms) work as in the Node server. CIVIL3D_HOST
  may only name this computer, since each request carries the token.
"""

import asyncio
import json
import os
import uuid
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from cem_mcp_service.errors import SoftwareError
from cem_mcp_service.js_json import JsJson
from cem_mcp_service.protected_file import ProtectedFile
from cem_mcp_service.texts import Texts

from .profile import CIVIL3D


class LocalPort:
    """Where the plugin listens: 8766, or CIVIL3D_PORT. 8080 is the Revit MCP's: with Civil 3D there, a Revit call reached
    Civil 3D. The plugin (PortSetting.cs) and setup_claude.ps1 use the same default; tests pin all three."""

    DEFAULT = 8766

    @classmethod
    def resolve(cls, value: str | None) -> int:
        text = (value or "").strip()
        port = int(text) if text.isascii() and text.isdigit() else 0
        return port if 1 <= port <= 65535 else cls.DEFAULT


class LocalConnection:
    AUTH_PARAM = "auth"  # CEM_CSharpExtended's CemLocalToken.AuthParam
    UNAUTHORIZED = -33200  # CEM_CSharpExtended's CemJsonRpcGate
    LOOPBACK = ("localhost", "127.0.0.1")

    def __init__(self, env: Mapping[str, str] = os.environ, token_file: Path | None = None):
        self.host = env.get("CIVIL3D_HOST") or "localhost"
        self.port = LocalPort.resolve(env.get("CIVIL3D_PORT"))
        self.connect_ms = self._milliseconds(env.get("CIVIL3D_CONNECT_TIMEOUT"), 5000)
        self.command_ms = self._milliseconds(env.get("CIVIL3D_COMMAND_TIMEOUT"), int(CIVIL3D.call_timeout * 1000))
        self.token_file = token_file or CIVIL3D.user_dir(env) / "token"

    @staticmethod
    def _milliseconds(value: str | None, default: int) -> int:
        text = (value or "").strip()
        return int(text) if text.isascii() and text.isdigit() and int(text) > 0 else default

    async def call(self, command: str, params: dict | None = None) -> Any:
        """The command's result, or SoftwareError with a message a person can act on."""
        if self.host not in self.LOOPBACK:
            raise SoftwareError(f"CIVIL3D_HOST must be this computer (localhost or 127.0.0.1), not {self.host}: "
                                "each request carries the plugin's token")
        reader, writer = await self._connect()
        try:
            request = {"jsonrpc": "2.0", "method": command, "params": {**(params or {}), self.AUTH_PARAM: self._token()}, "id": uuid.uuid4().hex}
            writer.write(JsJson.dumps(request).encode("utf-8"))
            await writer.drain()
            answer = await asyncio.wait_for(reader.read(-1), self.command_ms / 1000)
        except asyncio.TimeoutError:
            raise SoftwareError(f"Command timed out after {self.command_ms}ms: {command}") from None
        except OSError:
            answer = b""
        finally:
            writer.close()
        return self._result(answer, command)

    def _token(self) -> str:
        try:
            token = ProtectedFile.read_text(self.token_file)
        except OSError:
            token = ""
        if not token:
            raise SoftwareError(f"Cannot read the Civil 3D MCP token at {self.token_file}. Make sure Civil 3D is running with the "
                                "MCP plugin loaded, as this same Windows user (C3DMCPSTATUS says it, C3DMCPSTART starts it).")
        return token

    async def _connect(self):
        try:
            return await asyncio.wait_for(asyncio.open_connection("127.0.0.1", self.port, limit=2**24), self.connect_ms / 1000)
        except asyncio.TimeoutError:
            raise SoftwareError(f"Connection to Civil 3D plugin timed out after {self.connect_ms}ms. "
                                f"Verify the plugin is running on {self.host}:{self.port}.") from None
        except OSError:
            raise SoftwareError(f"Failed to connect to Civil 3D plugin at {self.host}:{self.port}. "
                                "Open Civil 3D: its MCP loads with it. If it is already open, "
                                "press CEM_Civil3DMCP (Cemengal tab, panel CEM_AI): the button opens the local port and asks you to sign in.") from None

    def _result(self, answer: bytes, command: str) -> Any:
        try:
            response = json.loads(answer)
        except ValueError:
            raise SoftwareError(f"Civil 3D closed the connection before answering: {command}") from None
        error = response.get("error")
        if not error:
            return response.get("result")
        error = error if isinstance(error, dict) else {}
        if error.get("code") == self.UNAUTHORIZED:
            raise SoftwareError(f"Civil 3D refused the request: the token in {self.token_file} is not that of the plugin listening on "
                                f"port {self.port}. Run C3DMCPSTOP and C3DMCPSTART in Civil 3D.")
        raise SoftwareError(error.get("message") or Texts(CIVIL3D).relay_unknown_error())
