"""The default mode's MCP server (stdio): this computer's Civil 3D without a CEM sign-in, a lector's tools only.

Listing and calling are the shared core's (ToolServer). The plugin's local socket refuses everything else too
(ReadOnlyCommands.cs), whoever calls it.
"""

from typing import Any

from cem_mcp_service.roles import Connection, Role
from cem_mcp_service.tool_server import ToolServer

from . import __version__
from .connection import LocalConnection
from .profile import CIVIL3D
from .tools import ALL_TOOLS
from .tools.base import Civil3dTool


class ReadOnlyMcpServer(ToolServer):
    ROLE = "lector"
    REFUSAL = (
        "{call} is not read-only, and this computer's Civil 3D MCP is read-only (the default mode). In Civil 3D, press "
        "CEM_Civil3DMCP (Cemengal tab, panel CEM_AI) and sign in with your CEM account, then use cem-civil3dmcp: your role's tools are there."
    )

    def __init__(self, connection: Connection | None = None, **settings: Any):
        super().__init__(CIVIL3D.server_name, __version__, ALL_TOOLS, **settings)
        self.connection = connection or LocalConnection()

    def shows(self, tool: Civil3dTool) -> bool:
        return Role.reaches(self.ROLE, Role.of(tool))

    def refusal(self, tool: Civil3dTool) -> str | None:
        return None if self.shows(tool) else self.REFUSAL.format(call=tool.name)

    def refusal_for(self, tool: Civil3dTool, arguments: dict[str, Any]) -> str | None:
        needed = Role.for_call(tool, arguments)
        return None if Role.reaches(self.ROLE, needed.role) else self.REFUSAL.format(call=f"{tool.name} with {needed.argument or 'these arguments'}")

    async def connection_for_call(self, tool: Civil3dTool) -> Connection:
        return self.connection
