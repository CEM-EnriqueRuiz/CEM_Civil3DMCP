"""What the tests share: a stand-in for the plugin's local socket, and the real service with an invented identity and
WebSocket clients as the Civil 3D windows. Nothing leaves this computer, and every token is invented."""

import asyncio
import json
import threading
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from websockets.sync.client import connect as ws_connect

from cem_mcp_service.cem_api_identity import CemUser

from cem_civil3d_mcp.connection import LocalConnection
from cem_civil3d_mcp.profile import CIVIL3D
from cem_civil3d_mcp.service import Civil3dMcpService

TOKEN = "invented-local-token"
S1, S2 = "1" * 32, "2" * 32


class FakePlugin:
    """The plugin's local socket: one JSON object per connection, refused with -33200 without its token."""

    def __init__(self, folder: Path, answer: Callable[[dict], dict | None] = lambda request: {"result": None}):
        self.answer = answer  # {"result": ...}, {"error": {...}}, or None: never answers
        self.requests: list[dict] = []
        self.raw: list[bytes] = []
        self._unanswered = []  # kept, or the connection would close when its writer is collected
        self.token_file = folder / "token"
        self.token_file.write_text(TOKEN, encoding="utf-8")

    async def __aenter__(self) -> "FakePlugin":
        self._server = await asyncio.start_server(self._serve, "127.0.0.1", 0)
        self.port = self._server.sockets[0].getsockname()[1]
        return self

    async def __aexit__(self, *exc) -> None:
        self._server.close()
        for writer in self._unanswered:
            writer.close()

    def connection(self, **env: str) -> LocalConnection:
        return LocalConnection({"CIVIL3D_PORT": str(self.port), **env}, token_file=self.token_file)

    async def _serve(self, reader, writer) -> None:
        raw = b""
        while True:
            raw += await reader.read(65536)
            try:
                request = json.loads(raw)
                break
            except ValueError:
                continue
        self.raw.append(raw)
        self.requests.append(request)
        answer = {"error": {"code": -33200, "message": "Unauthorized"}}
        if request["params"].get("auth") == TOKEN:
            answer = self.answer(request)
        if answer is not None:
            writer.write(json.dumps({"jsonrpc": "2.0", "id": request["id"], **answer}).encode("utf-8"))
            writer.close()
        else:
            self._unanswered.append(writer)


class Identity:
    USERS = {f"tok-{role}": CemUser(n, f"{role}@example.com", role, role) for n, role in enumerate(("lector", "editor", "admin"), 1)}

    async def whoami(self, token: str) -> CemUser | None:
        return self.USERS.get(token)


class Service:
    """The real service on a free loopback port."""

    def __init__(self, **numbers: Any):
        self.service = Civil3dMcpService(Identity(), profile=replace(CIVIL3D, **numbers))
        listener = self.service.bind(0)
        self.base = f"127.0.0.1:{listener.getsockname()[1]}"
        self.server = self.service.uvicorn_server(port=listener.getsockname()[1])
        self.thread = threading.Thread(target=self.server.run, kwargs={"sockets": [listener]}, daemon=True)
        self.thread.start()
        wait_until(lambda: self.server.started)

    def __enter__(self) -> "Service":
        return self

    def __exit__(self, *exc) -> None:
        self.server.should_exit = True
        self.thread.join(10)

    async def ask(self, role: str, action: Callable, session: str | None = None) -> Any:
        headers = {"Authorization": f"Bearer tok-{role}", **({CIVIL3D.session_header: session} if session else {})}
        async with httpx.AsyncClient(headers=headers, timeout=20) as http:
            async with streamable_http_client(f"http://{self.base}{CIVIL3D.mcp_path}", http_client=http) as (read, write, _):
                async with ClientSession(read, write) as client:
                    await client.initialize()
                    return await action(client)

    async def call(self, role: str, name: str, arguments: dict | None = None, session: str | None = None):
        return await self.ask(role, lambda client: client.call_tool(name, arguments or {}), session)


class Window:
    """One Civil 3D attached to the service: records each command and answers it."""

    def __init__(self, service: Service, role: str, session: str = S1, answer: Callable[[dict], dict | None] = lambda r: {"result": None}):
        self.commands: list[dict] = []
        self.answer = answer
        self._connection = ws_connect(f"ws://{service.base}{CIVIL3D.connect_path}?session={session}",
                                      additional_headers={"Authorization": f"Bearer tok-{role}"}, open_timeout=10, proxy=None)
        self.socket = self._connection.__enter__()
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()
        registry = service.service.registry
        wait_until(lambda: any(r.session_id == session for n in (1, 2, 3) for r in registry.sessions(n)))

    def _serve(self) -> None:
        for message in self.socket:
            request = json.loads(message)
            self.commands.append(request)
            answer = self.answer(request)
            if answer is not None:
                self.reply(request, answer)

    def reply(self, request: dict, answer: dict) -> None:
        self.socket.send(json.dumps({"jsonrpc": "2.0", "id": request["id"], **answer}))

    def label(self, document: str) -> None:
        self.socket.send(json.dumps({"jsonrpc": "2.0", "method": "session/label", "params": {"machine": "PC", "pid": 7, "document": document}}))

    def close(self) -> None:
        self._connection.__exit__(None, None, None)
        self.thread.join(5)


def wait_until(ready: Callable[[], Any], seconds: float = 10) -> None:
    until = time.monotonic() + seconds
    while not ready():
        assert time.monotonic() < until, "it did not happen in time"
        time.sleep(0.01)


def said(result) -> str:
    return "\n".join(block.text for block in result.content if block.type == "text")
