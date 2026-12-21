"""The client of the plugin's local socket, against a stand-in on a free port."""

import asyncio
import json

import pytest

from cem_mcp_service.errors import SoftwareError

from cem_civil3d_mcp.connection import LocalConnection, LocalPort

from .parts import TOKEN, FakePlugin

pytestmark = pytest.mark.anyio


async def test_the_port_is_8766_never_the_revit_mcps_8080():
    assert LocalPort.DEFAULT == 8766 and LocalConnection({}).port == 8766
    assert LocalPort.resolve("18766") == 18766 and LocalPort.resolve(" 9001 ") == 9001


@pytest.mark.parametrize("value", [None, "", "abc", "0", "-1", "65536", "80.5", "8766x", "８０８０"])
async def test_a_value_that_is_not_a_port_is_the_default(value):
    assert LocalPort.resolve(value) == 8766


async def test_the_limits_are_the_profiles_or_the_variables():
    assert (LocalConnection({}).connect_ms, LocalConnection({}).command_ms) == (5000, 360_000)
    set_by_hand = LocalConnection({"CIVIL3D_CONNECT_TIMEOUT": "150", "CIVIL3D_COMMAND_TIMEOUT": "x"})
    assert (set_by_hand.connect_ms, set_by_hand.command_ms) == (150, 360_000)


async def test_each_request_carries_the_token_and_gets_its_result(tmp_path):
    async with FakePlugin(tmp_path, lambda request: {"result": request["params"]["code"]}) as plugin:
        text = "Vía ñ €" * 5000  # more than one read on either side
        assert await plugin.connection().call("executeCode", {"code": text}) == text
    assert plugin.requests[0]["params"] == {"code": text, "auth": TOKEN}
    assert text.encode() in plugin.raw[0]  # sent as it is, not escaped


async def test_a_plugin_that_restarted_is_reached_with_its_new_token(tmp_path):
    async with FakePlugin(tmp_path) as plugin:
        connection = plugin.connection()
        plugin.token_file.write_text("an older token")
        with pytest.raises(SoftwareError, match="C3DMCPSTOP and C3DMCPSTART") as refused:
            await connection.call("listSurfaces")
        assert "an older token" not in str(refused.value) and TOKEN not in str(refused.value)
        plugin.token_file.write_text(TOKEN)
        assert await connection.call("listSurfaces") is None


async def test_without_a_token_nothing_is_sent(tmp_path):
    async with FakePlugin(tmp_path) as plugin:
        plugin.token_file.unlink()
        with pytest.raises(SoftwareError, match="Cannot read the Civil 3D MCP token at .*C3DMCPSTATUS"):
            await plugin.connection().call("listSurfaces")
    assert plugin.requests == []


async def test_with_civil_3d_closed_it_says_to_open_it_and_where_its_button_is(tmp_path):
    async with FakePlugin(tmp_path) as plugin:
        connection = plugin.connection()
    with pytest.raises(SoftwareError) as refused:
        await connection.call("listSurfaces")
    assert str(refused.value) == (f"Failed to connect to Civil 3D plugin at localhost:{plugin.port}. "
                                  "Open Civil 3D: its MCP loads with it. If it is already open, press CEM_Civil3DMCP (Cemengal tab, panel "
                                  "CEM_AI): the button opens the local port and asks you to sign in.")


@pytest.mark.parametrize("host", ["192.168.0.109", "example.com", "localhost.example.com", "::1"])
async def test_the_token_never_leaves_this_computer(host, tmp_path):
    async with FakePlugin(tmp_path) as plugin:
        with pytest.raises(SoftwareError, match="CIVIL3D_HOST must be this computer"):
            await plugin.connection(CIVIL3D_HOST=host).call("listSurfaces")
        assert await plugin.connection(CIVIL3D_HOST="127.0.0.1").call("listSurfaces") is None
    assert len(plugin.requests) == 1


async def test_a_command_that_takes_too_long_says_so(tmp_path):
    async with FakePlugin(tmp_path, lambda request: None) as plugin:
        with pytest.raises(SoftwareError, match="^Command timed out after 200ms: listSurfaces$"):
            await plugin.connection(CIVIL3D_COMMAND_TIMEOUT="200").call("listSurfaces")


async def test_a_civil_3d_that_closes_before_answering_is_an_error(tmp_path):
    async def hang_up(reader, writer):
        await reader.read(100)
        writer.close()
    server = await asyncio.start_server(hang_up, "127.0.0.1", 0)
    (tmp_path / "token").write_text(TOKEN)
    connection = LocalConnection({"CIVIL3D_PORT": str(server.sockets[0].getsockname()[1])}, token_file=tmp_path / "token")
    with pytest.raises(SoftwareError, match="closed the connection before answering: listSurfaces"):
        await connection.call("listSurfaces")
    server.close()


async def test_the_token_file_is_the_one_the_plugin_writes():
    assert LocalConnection({"LOCALAPPDATA": r"C:\Users\x\AppData\Local"}).token_file.as_posix() == "C:/Users/x/AppData/Local/Cemengal/Civil3DMCP/token"


async def test_the_request_is_json_rpc(tmp_path):
    async with FakePlugin(tmp_path) as plugin:
        await plugin.connection().call("listSurfaces")
    request = json.loads(plugin.raw[0])
    assert list(request) == ["jsonrpc", "method", "params", "id"] and request["jsonrpc"] == "2.0" and len(request["id"]) == 32
