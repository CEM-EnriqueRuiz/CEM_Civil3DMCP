"""What every tool shares: its published contract, the check of its input, the call to Civil 3D and the words of its answer.

A tool is one command of the plugin (CommandDispatcher.cs). Input is treated as the Node server's zod did: a key the
schema does not have is dropped, then the rest is validated, and bad input never reaches Civil 3D. A failure is an error
result with the tool's own prefix.
"""

from typing import Any

from jsonschema import Draft7Validator
from mcp import types

from cem_mcp_service.errors import SoftwareError
from cem_mcp_service.js_json import JsJson
from cem_mcp_service.roles import Connection


class Schema:
    @staticmethod
    def of(properties: dict[str, dict], required: tuple[str, ...] = ()) -> dict:
        """The draft-07 object schema in the form the Node server published: `required` only when something is."""
        return {
            "type": "object",
            "properties": properties,
            **({"required": list(required)} if required else {}),
            "additionalProperties": False,
            "$schema": "http://json-schema.org/draft-07/schema#",
        }


class Civil3dTool:
    """`role` is the lowest CEM role that may see and call the tool. The local socket serves a lector's only, and the
    plugin holds the same list (ReadOnlyCommands.cs; tests/guards/test_plugin_pins.py keeps the two equal)."""

    def __init__(self, name: str, role: str, description: str, input_schema: dict, command: str | None, failure: str):
        self.name = name
        self.role = role
        self.description = description
        self.input_schema = input_schema
        self.command = command  # the plugin's JSON-RPC method; None for a tool that asks Civil 3D nothing
        self.failure = failure  # "<failure>: <reason>"
        self._validator = Draft7Validator(input_schema)

    def definition(self) -> types.Tool:
        return types.Tool(name=self.name, description=self.description, inputSchema=self.input_schema)

    def prepare(self, arguments: dict | None) -> dict:
        """The arguments the tool runs with; ValueError for input the schema refuses."""
        known = self.input_schema["properties"]
        args = {key: value for key, value in (arguments or {}).items() if key in known}
        errors = sorted(self._validator.iter_errors(args), key=lambda e: [str(part) for part in e.absolute_path])
        if errors:
            problems = "; ".join(f"{'.'.join(map(str, e.absolute_path)) or '(root)'}: {e.message}" for e in errors)
            raise ValueError(f"Input validation error: Invalid arguments for tool {self.name}: {problems}")
        return args

    def params(self, args: dict) -> dict:
        """The command's params: the arguments, in the schema's order, the ones left out not sent."""
        return {key: args[key] for key in self.input_schema["properties"] if key in args}

    def content(self, result: Any) -> list[types.ContentBlock]:
        """The result as the Node server returned it: JSON.stringify(result, null, 2)."""
        return [self.text(JsJson.dumps(result, indent=2))]

    async def run(self, connection: Connection, arguments: dict | None) -> list[types.ContentBlock] | types.CallToolResult:
        args = self.prepare(arguments)
        try:
            return self.content(await connection.call(self.command, self.params(args)))
        except SoftwareError as error:
            return self.failed(f"{self.failure}: {error}")

    @classmethod
    def failed(cls, text: str) -> types.CallToolResult:
        """An error result that is the tool's own answer: the call was not refused, so the service logs it as run."""
        return types.CallToolResult(content=[cls.text(text)], isError=True)

    @staticmethod
    def text(text: str) -> types.TextContent:
        return types.TextContent(type="text", text=text)
