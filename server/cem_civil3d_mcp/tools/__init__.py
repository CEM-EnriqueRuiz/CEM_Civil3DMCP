"""Every tool this server publishes, each with its role beside its name."""

from .base import Civil3dTool
from .code import EXECUTE, QUERY
from .file import SAVE
from .read import READ_TOOLS
from .skills import SKILLS
from .view import SCREENSHOT

ALL_TOOLS: list[Civil3dTool] = [QUERY, EXECUTE, SKILLS, SCREENSHOT, SAVE, *READ_TOOLS]
