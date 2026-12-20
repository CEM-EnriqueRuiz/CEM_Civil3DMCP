"""The thirteen tools: who may call each, what each sends to the plugin, and the input each refuses."""

import pytest

from cem_mcp_service.roles import ArgumentRole, Role

from cem_civil3d_mcp.tools import ALL_TOOLS

from .parts import FakePlugin, said

pytestmark = pytest.mark.anyio
TOOLS = {tool.name: tool for tool in ALL_TOOLS}
READS = {
    "civil3d_health": "getCivil3DHealth", "civil3d_drawing_info": "getDrawingInfo", "civil3d_list_surfaces": "listSurfaces",
    "civil3d_list_alignments": "listAlignments", "civil3d_list_corridors": "listCorridors",
    "civil3d_list_pipe_networks": "listPipeNetworks", "civil3d_query_entities": "queryEntities", "civil3d_list_styles": "listStyles",
}


async def test_the_role_of_each_tool():
    assert {tool.name: tool.role for tool in ALL_TOOLS} == {
        **dict.fromkeys(READS, "lector"), "civil3d_skills": "lector", "civil3d_screenshot": "lector",
        "civil3d_save": "editor", "civil3d_query": "admin", "civil3d_execute": "admin",
    }


@pytest.mark.parametrize("value, role", [(False, "lector"), (True, "editor"), (None, "editor"), ("false", "editor"), (0, "editor")])
async def test_moving_the_view_is_an_editors(value, role):
    assert Role.for_call(TOOLS["civil3d_screenshot"], {"zoomExtents": value}) == ArgumentRole(role, "zoomExtents" if role == "editor" else None)


async def test_a_screenshot_that_moves_nothing_is_a_lectors():
    assert Role.for_call(TOOLS["civil3d_screenshot"], {"mode": "window"}) == ArgumentRole("lector")


@pytest.mark.parametrize("name, command", READS.items())
async def test_a_read_tool_sends_its_command_and_gives_its_answer(name, command, tmp_path):
    async with FakePlugin(tmp_path, lambda request: {"result": {"count": 0}}) as plugin:
        answer = await TOOLS[name].run(plugin.connection(), {})
    assert answer[0].text == '{\n  "count": 0\n}'
    assert plugin.requests[0]["method"] == command and list(plugin.requests[0]["params"]) == ["auth"]


async def test_the_filters_reach_the_plugin(tmp_path):
    sent = {"limit": 5, "typeFilter": "Line", "layerFilter": "C-*", "window": [0, 0.5, 10, 20]}
    async with FakePlugin(tmp_path) as plugin:
        await TOOLS["civil3d_query_entities"].run(plugin.connection(), sent)
        await TOOLS["civil3d_list_styles"].run(plugin.connection(), {"filter": "Surface"})
    assert [{k: v for k, v in r["params"].items() if k != "auth"} for r in plugin.requests] == [sent, {"filter": "Surface"}]


@pytest.mark.parametrize("name", READS)
async def test_a_read_tools_failure_is_an_error_with_its_own_words(name, tmp_path):
    async with FakePlugin(tmp_path, lambda request: {"error": {"code": "CIVIL3D.NO_DRAWING", "message": "No active drawing is open in Civil 3D."}}) as plugin:
        answer = await TOOLS[name].run(plugin.connection(), {})
    assert answer.isError and said(answer) == f"{TOOLS[name].failure}: No active drawing is open in Civil 3D."


@pytest.mark.parametrize("name, arguments, why", [
    ("civil3d_query", {}, "(root): 'code' is a required property"),
    ("civil3d_query", {"code": 5}, "code: 5 is not of type 'string'"),
    ("civil3d_execute", {"code": "x", "description": None}, "description: None is not of type 'string'"),
    ("civil3d_screenshot", {"mode": "x"}, "mode: 'x' is not one of ['view', 'drawing', 'window']"),
    ("civil3d_screenshot", {"width": 10}, "width: 10 is less than the minimum of 200"),
    ("civil3d_screenshot", {"zoomExtents": "yes"}, "zoomExtents: 'yes' is not of type 'boolean'"),
    ("civil3d_skills", {"action": "x"}, "action: 'x' is not one of ['list', 'search', 'get']"),
    ("civil3d_save", {"path": 1}, "path: 1 is not of type 'string'"),
    ("civil3d_query_entities", {"limit": 1001}, "limit: 1001 is greater than the maximum of 1000"),
    ("civil3d_query_entities", {"limit": 0}, "limit: 0 is less than the minimum of 1"),
    ("civil3d_query_entities", {"window": [0, 0, "a", 1]}, "window.2: 'a' is not of type 'number'"),
])
async def test_input_the_schema_refuses_never_reaches_civil_3d(name, arguments, why, tmp_path):
    async with FakePlugin(tmp_path) as plugin:
        with pytest.raises(ValueError) as refused:
            await TOOLS[name].run(plugin.connection(), arguments)
    assert str(refused.value) == f"Input validation error: Invalid arguments for tool {name}: {why}"
    assert plugin.requests == []


async def test_a_name_the_schema_does_not_have_is_dropped(tmp_path):
    # A plugin that ignored case would take it for the zoomExtents nobody checked.
    async with FakePlugin(tmp_path, lambda request: {"error": {"message": "x"}}) as plugin:
        await TOOLS["civil3d_screenshot"].run(plugin.connection(), {"ZoomExtents": True})
    assert plugin.requests[0]["params"] == {"mode": "view", "zoomExtents": False, "auth": plugin.requests[0]["params"]["auth"]}


async def test_the_templates_need_no_civil_3d():
    assert TOOLS["civil3d_skills"].needs_application is False
    assert [tool.name for tool in ALL_TOOLS if getattr(tool, "needs_application", True) is False] == ["civil3d_skills"]
