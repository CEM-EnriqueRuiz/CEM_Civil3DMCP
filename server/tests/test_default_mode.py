"""The default mode, stdio with no account (cem-civil3dmcp-default): a lector's tools, and nothing else, whatever is asked."""

import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from cem_civil3d_mcp import __version__
from cem_civil3d_mcp.server import ReadOnlyMcpServer
from cem_civil3d_mcp.tools import ALL_TOOLS

from .parts import FakePlugin, said

pytestmark = pytest.mark.anyio


async def test_it_shows_a_lectors_ten_tools_by_name():
    async with create_connected_server_and_client_session(ReadOnlyMcpServer()._mcp_server) as client:
        first = await client.initialize()
        listed = [tool.name for tool in (await client.list_tools()).tools]
    assert (first.serverInfo.name, first.serverInfo.version) == ("cem-civil3dmcp", __version__)
    assert listed == sorted(tool.name for tool in ALL_TOOLS if tool.role == "lector") and len(listed) == 10


@pytest.mark.parametrize("name, arguments, call", [
    ("civil3d_query", {"code": "return 1;"}, "civil3d_query"), ("civil3d_execute", {"code": "x"}, "civil3d_execute"),
    ("civil3d_save", {}, "civil3d_save"), ("civil3d_screenshot", {"zoomExtents": True}, "civil3d_screenshot with zoomExtents"),
])
async def test_the_rest_is_refused_before_it_reaches_civil_3d(name, arguments, call, tmp_path):
    async with FakePlugin(tmp_path) as plugin:
        async with create_connected_server_and_client_session(ReadOnlyMcpServer(plugin.connection())._mcp_server) as client:
            answer = await client.call_tool(name, arguments)
    assert answer.isError and plugin.requests == []
    assert said(answer).startswith(f"{call} is not read-only") and "press CEM_Civil3DMCP (Cemengal tab, panel CEM_AI)" in said(answer)


async def test_a_read_and_its_error_reach_the_client(tmp_path):
    answers = iter([{"result": {"count": 1}}, {"error": {"message": "No active drawing is open in Civil 3D."}}])
    async with FakePlugin(tmp_path, lambda request: next(answers)) as plugin:
        async with create_connected_server_and_client_session(ReadOnlyMcpServer(plugin.connection())._mcp_server) as client:
            good = await client.call_tool("civil3d_list_surfaces", {})
            bad = await client.call_tool("civil3d_list_surfaces", {})
            wrong = await client.call_tool("civil3d_query_entities", {"limit": 0})
            unknown = await client.call_tool("civil3d_nope", {})
    assert not good.isError and said(good) == '{\n  "count": 1\n}'
    assert bad.isError and said(bad) == "List surfaces failed: No active drawing is open in Civil 3D."
    assert wrong.isError and said(wrong).startswith("Input validation error: Invalid arguments for tool civil3d_query_entities: limit: 0")
    assert unknown.isError and said(unknown) == "Tool civil3d_nope not found"
    assert len(plugin.requests) == 2
