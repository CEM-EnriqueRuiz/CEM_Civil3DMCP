"""Proof of parity: an admin gets from this server, byte for byte, what the Node server gave (its tools, its requests and
its answers), captured from its source before it was deleted (#70).

Changed on purpose, so not compared: the order of tools/list (the core lists by name) and the words of an input the schema
refuses (test_tools.py). Changed on purpose and compared with its new words: REWORDED.
"""

import json

import pytest

from cem_mcp_service.roles import Role

from cem_civil3d_mcp.tools import ALL_TOOLS

from .parts import FakePlugin
from .paths import fixture

pytestmark = pytest.mark.anyio
TOOLS = {tool.name: tool for tool in ALL_TOOLS}
CALLS = fixture("node-calls.json")
SKILLS = fixture("node-skills.json")
# An error without words says the shared core's, the same by the service and by this computer (the review of 2026-12-20).
REWORDED = {"query empty error": ("Query failed: Unknown error from Civil 3D plugin", "Query failed: Unknown error from Civil 3D")}


def as_sent(result) -> dict:
    """A tool's answer as the client receives it."""
    if isinstance(result, list):
        return {"content": [block.model_dump(mode="json", exclude_none=True) for block in result]}
    return result.model_dump(mode="json", exclude_none=True)


@pytest.mark.parametrize("node", fixture("node-tools-list.json")["tools"], ids=lambda t: t["name"])
async def test_the_five_tools_are_published_as_before(node):
    published = TOOLS[node["name"]].definition().model_dump(mode="json", exclude_none=True, by_alias=True)
    assert json.dumps(published, ensure_ascii=False) == json.dumps(node, ensure_ascii=False)


async def test_nothing_else_was_published_before():
    assert len(fixture("node-tools-list.json")["tools"]) == 5 and len(ALL_TOOLS) == 13
    assert all(Role.reaches("admin", tool.role) for tool in ALL_TOOLS)


@pytest.mark.parametrize("case", CALLS, ids=lambda c: c["label"])
async def test_a_call_sends_and_answers_as_before(case, tmp_path):
    async with FakePlugin(tmp_path, lambda request: case["plugin"]) as plugin:
        answer = as_sent(await TOOLS[case["name"]].run(plugin.connection(), case["args"]))
    expected = case["result"]
    if case["label"] in REWORDED:
        before, now = REWORDED[case["label"]]
        assert expected["content"] == [{"type": "text", "text": before}]
        expected = {**expected, "content": [{"type": "text", "text": now}]}
    assert answer == expected
    sent = plugin.requests[0]
    assert sent["params"].pop("auth")  # new: the local socket's token
    before = json.loads(case["request"])
    assert (sent["method"], json.dumps(sent["params"])) == (before["method"], json.dumps(before["params"]))


@pytest.mark.parametrize("label", SKILLS)
async def test_the_templates_are_served_as_before(label):
    action, _, value = label.partition(":")
    arguments = {
        "list": {"action": "list"}, "listCategory": {"action": "list", "category": "SURFACES"}, "listNone": {"action": "list", "category": "nope"},
        "search": {"action": "search", "query": value}, "searchMissing": {"action": "search"},
        "get": {"action": "get", "skillName": value}, "getMissing": {"action": "get"}, "getUnknown": {"action": "get", "skillName": "nope"},
    }[action]
    assert as_sent(await TOOLS["civil3d_skills"].run(None, arguments)) == SKILLS[label]
