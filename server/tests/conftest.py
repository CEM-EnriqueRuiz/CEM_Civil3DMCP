"""Shared setup: async tests run on asyncio, and no test goes through this computer's own proxy or settings."""

import pytest


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def nothing_of_this_computer(monkeypatch):
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "WS_PROXY", "WSS_PROXY", "CIVIL3D_HOST", "CIVIL3D_PORT", "CIVIL3D_CONNECT_TIMEOUT",
                 "CIVIL3D_COMMAND_TIMEOUT", "CEM_CIVIL3DMCP_HUB_URL", "CEM_CIVIL3DMCP_SESSION"):
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.lower(), raising=False)
    monkeypatch.setenv("NO_PROXY", "*")
