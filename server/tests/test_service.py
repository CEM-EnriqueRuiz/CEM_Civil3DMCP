"""The Civil3DMCP service, as it runs on the server: the real one on a free port, invented people and Civil 3D windows.
What the core already proves (identity, sessions, Cloudflare, sizes) is not repeated; what Civil 3D's profile and tools
make of it is."""

import asyncio

import pytest

from cem_civil3d_mcp.profile import CIVIL3D
from cem_civil3d_mcp.tools import ALL_TOOLS

from .parts import S1, S2, FakePlugin, Service, Window, said, wait_until

pytestmark = pytest.mark.anyio
OWN = {"civil3d_sessions"}


@pytest.fixture(scope="module")
def service():
    with Service() as running:
        yield running


async def test_the_profile():
    assert (CIVIL3D.mcp_path, CIVIL3D.connect_path, CIVIL3D.default_port) == ("/civil3d/mcp", "/civil3d/connect", 7447)
    assert (CIVIL3D.concurrent_calls, CIVIL3D.call_timeout, CIVIL3D.hold_after_timeout) == (1, 360, True)
    assert CIVIL3D.bridge_timeout > 2 * CIVIL3D.call_timeout  # the call ahead of this one may take all its time
    assert (CIVIL3D.max_message_bytes, CIVIL3D.max_sessions, CIVIL3D.user_folder) == (16 * 1024 * 1024, 8, ("Cemengal", "Civil3DMCP"))


@pytest.mark.parametrize("role, count", [("lector", 10), ("editor", 11), ("admin", 13)])
async def test_each_role_sees_its_tools(service, role, count):
    listed = {tool.name for tool in (await service.ask(role, lambda client: client.list_tools())).tools} - OWN
    reached = {"lector": ("lector",), "editor": ("lector", "editor"), "admin": ("lector", "editor", "admin")}[role]
    assert listed == {tool.name for tool in ALL_TOOLS if tool.role in reached} and len(listed) == count


async def test_a_call_over_the_role_never_reaches_civil_3d(service):
    window = Window(service, "editor")
    try:
        for name in ("civil3d_query", "civil3d_execute"):
            refused = await service.call("editor", name, {"code": "x"})
            assert refused.isError and said(refused) == f"{name} needs the CEM role admin; editor@example.com is editor"
        assert window.commands == []
        assert not (await service.call("editor", "civil3d_save")).isError
        assert [c["method"] for c in window.commands] == ["saveDrawing"]
    finally:
        window.close()


async def test_a_lector_takes_a_screenshot_but_does_not_move_the_view(service):
    shot = {"mode": "view", "drawing": "a.dwg", "width": 1, "height": 1, "mimeType": "image/png", "savedTo": "x", "base64": "AA=="}
    window = Window(service, "lector", answer=lambda request: {"result": shot})
    try:
        refused = await service.call("lector", "civil3d_screenshot", {"zoomExtents": True})
        assert said(refused) == "civil3d_screenshot with zoomExtents needs the CEM role editor; lector@example.com is lector"
        assert window.commands == []
        seen = await service.call("lector", "civil3d_screenshot")
        assert [block.type for block in seen.content] == ["image", "text"]
    finally:
        window.close()


async def test_the_plugins_error_reaches_the_model_with_its_words(service):
    window = Window(service, "admin", answer=lambda request: {"error": {"code": "CIVIL3D.BUSY", "message": "Civil 3D did not start"}})
    try:
        failed = await service.call("admin", "civil3d_execute", {"code": "x"})
        assert failed.isError and said(failed) == "Execution failed: Civil 3D did not start"
    finally:
        window.close()


@pytest.mark.parametrize("error", [{"message": ""}, {"message": None}, {"code": "CIVIL3D.BUSY"}, "not an object"], ids=str)
async def test_an_error_without_words_reads_the_same_by_the_service_and_by_this_computer(service, error, tmp_path):
    window = Window(service, "lector", answer=lambda request: {"error": error})
    try:
        by_service = await service.call("lector", "civil3d_list_surfaces")
    finally:
        window.close()
    tool = next(tool for tool in ALL_TOOLS if tool.name == "civil3d_list_surfaces")
    async with FakePlugin(tmp_path, lambda request: {"error": error}) as plugin:
        here = await tool.run(plugin.connection(), {})
    assert here.isError and by_service.isError
    assert said(here) == said(by_service) and said(here).endswith(": Unknown error from Civil 3D")


async def test_with_no_civil_3d_only_the_templates_answer(service):
    refused = await service.call("lector", "civil3d_list_surfaces")
    assert said(refused) == "No Civil 3D is connected for lector@example.com: in Civil 3D, press CEM_Civil3DMCP (Cemengal tab, panel CEM_AI) and sign in"
    assert not (await service.call("lector", "civil3d_skills", {"action": "list"})).isError


async def test_two_windows_are_two_sessions_and_a_call_goes_to_the_chosen_one(service):
    first, second = Window(service, "lector", S1), Window(service, "lector", S2)
    try:
        second.label("b.dwg")
        sessions = None
        for _ in range(50):
            sessions = said(await service.call("lector", "civil3d_sessions"))
            if "b.dwg" in sessions:
                break
        assert S1 in sessions and S2 in sessions and "b.dwg" in sessions
        unbound = await service.call("lector", "civil3d_list_surfaces")
        assert unbound.isError and said(unbound).startswith("2 Civil 3D windows are connected") and "civil3d_use_session" in said(unbound)
        await service.call("lector", "civil3d_list_surfaces", session=S2)
        assert (len(first.commands), len(second.commands)) == (0, 1)
    finally:
        first.close()
        second.close()


async def test_after_a_write_that_timed_out_nothing_enters_until_it_answers():
    with Service(call_timeout=1) as service:
        window = Window(service, "admin", answer=lambda request: None)
        try:
            late = await service.call("admin", "civil3d_execute", {"code": "slow"})
            assert said(late) == "Execution failed: Command timed out after 1 s waiting for Civil 3D: executeCode"
            refused = await service.call("admin", "civil3d_list_surfaces")
            assert refused.isError and "Civil 3D is still running executeCode" in said(refused) and "This call was not sent" in said(refused)
            assert len(window.commands) == 1

            window.reply(window.commands[0], {"result": {"success": True}})  # it ends at last: its answer is thrown away
            window.answer = lambda request: {"result": {"count": 0}}
            for _ in range(50):
                again = await service.call("admin", "civil3d_list_surfaces")
                if not again.isError:
                    break
            assert said(again) == '{\n  "count": 0\n}'
        finally:
            window.close()


async def test_calls_go_one_at_a_time():
    with Service() as service:
        window = Window(service, "admin", answer=lambda request: None)
        try:
            calls = [asyncio.create_task(service.call("admin", "civil3d_list_surfaces")) for _ in range(2)]
            await asyncio.to_thread(wait_until, lambda: len(window.commands) == 1)
            await asyncio.sleep(0.3)
            assert len(window.commands) == 1
            window.reply(window.commands[0], {"result": 1})
            await asyncio.to_thread(wait_until, lambda: len(window.commands) == 2)
            window.reply(window.commands[1], {"result": 2})
            assert sorted([said(answer) for answer in await asyncio.gather(*calls)]) == ["1", "2"]
        finally:
            window.close()
