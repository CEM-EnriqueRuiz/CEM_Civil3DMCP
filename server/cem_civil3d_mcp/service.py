"""The Civil3DMCP service: one MCP endpoint for everyone, each call to the caller's own Civil 3D.

cem_mcp_service's McpService with Civil 3D's profile and tools (CEMENGAL/CEM_Workspace#68, #70). Everything it does is the
core's (cem_mcp_service/service.py says how): plain HTTP on 127.0.0.1:7447 only, reached through the VPN only,
/civil3d/mcp with the caller's CEM session as a bearer, tools by role, and the WebSocket /civil3d/connect for the plugin,
one session per Civil 3D process.
"""

from cem_mcp_service.service import McpService

from . import __version__
from .profile import CIVIL3D
from .tools import ALL_TOOLS


class Civil3dMcpService(McpService):
    def __init__(self, identity, port: int | None = None, profile=CIVIL3D):
        super().__init__(profile, identity, ALL_TOOLS, __version__, port=port)
