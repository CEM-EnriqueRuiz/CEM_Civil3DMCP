"""civil3d_skills: the tested C# templates of this repo's skills/ folder. It asks Civil 3D nothing, so it answers with
Civil 3D closed."""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mcp import types

from cem_mcp_service.js_json import JsJson

from .base import Civil3dTool, Schema


@dataclass(frozen=True)
class Skill:
    """One .skill.md file: YAML front matter between --- lines, then the Markdown."""

    name: str
    category: str
    description: str
    requires_write: bool
    verified: str
    parameters: list[dict[str, Any]] = field(default_factory=list)
    content: str = ""

    _FRONT_MATTER = re.compile(r"---\n([\s\S]*?)\n---\n([\s\S]*)\Z")
    _PARAMETERS = re.compile(r"parameters:\n((?:\s+-[\s\S]*?)*)(?:\n\w|\Z)")

    @classmethod
    def read(cls, path: Path) -> "Skill | None":
        """The file's skill, or None when it cannot be read or has no front matter."""
        try:
            found = cls._FRONT_MATTER.match(path.read_bytes().decode("utf-8", errors="replace").removeprefix("\ufeff").replace("\r\n", "\n"))
        except OSError:
            return None
        if found is None:
            return None
        head = found[1]
        return cls(
            name=cls._value(head, "name") or path.name.removesuffix(".skill.md"),
            category=cls._value(head, "category") or "general",
            description=cls._value(head, "description") or "",
            requires_write=cls._value(head, "requires_write") == "true",
            verified=cls._value(head, "verified") or "no",
            parameters=cls._read_parameters(head),
            content=found[2].strip(),
        )

    @staticmethod
    def _value(block: str, key: str) -> str | None:
        found = re.search(rf"^{key}:\s*(.+)$", block, re.M)
        return found[1].strip() if found else None

    @classmethod
    def _read_parameters(cls, head: str) -> list[dict[str, Any]]:
        section = cls._PARAMETERS.search(head)
        parameters = []
        for block in re.split(r"(?:^|\n)\s+-\s+", section[1]) if section else []:
            lines = re.sub(r"^[ \t]+", "", block, flags=re.M)  # the keys under "- name:" are indented
            name, description = cls._value(lines, "name"), cls._value(lines, "description")
            if name:
                parameters.append({
                    "name": name,
                    "type": cls._value(lines, "type") or "string",
                    "required": cls._value(lines, "required") == "true",
                    **({"description": description} if description is not None else {}),
                })
        return parameters


class SkillLibrary:
    """Read again on every call: a template edited in the repo is served as it is now."""

    def __init__(self, folder: Path):
        self.folder = folder

    def all(self) -> list[Skill]:
        return [skill for skill in map(Skill.read, self._files(self.folder)) if skill is not None]

    @classmethod
    def _files(cls, folder: Path) -> list[Path]:
        """Files and folders together, by name: the order the Node server listed them in."""
        found: list[Path] = []
        for entry in sorted(folder.iterdir(), key=lambda p: p.name) if folder.is_dir() else []:
            if entry.is_dir():
                found += cls._files(entry)
            elif entry.name.endswith(".skill.md"):
                found.append(entry)
        return found


class SkillsTool(Civil3dTool):
    needs_application = False  # the service runs it with no Civil 3D attached (the core's roles.py)
    LIBRARY = SkillLibrary(Path(__file__).resolve().parents[3] / "skills")

    async def run(self, connection: Any, arguments: dict | None) -> list[types.ContentBlock] | types.CallToolResult:
        args = self.prepare(arguments)
        return getattr(self, f"_{args['action']}")(args)

    def _list(self, args: dict) -> list[types.ContentBlock]:
        category = (args.get("category") or "").lower()
        skills = [s for s in self.LIBRARY.all() if not category or s.category.lower() == category]
        return self._json(skills=[
            {"name": s.name, "category": s.category, "description": s.description, "requires_write": s.requires_write,
             "verified": s.verified, "parameters": [p["name"] for p in s.parameters]}
            for s in skills
        ])

    def _search(self, args: dict) -> list[types.ContentBlock] | types.CallToolResult:
        query = (args.get("query") or "").lower()
        if not query:
            return self.failed("Parameter 'query' is required for search.")
        return self._json(results=[
            {"name": s.name, "category": s.category, "description": s.description}
            for s in self.LIBRARY.all() if any(query in text.lower() for text in (s.name, s.description, s.category))
        ])

    def _get(self, args: dict) -> list[types.ContentBlock] | types.CallToolResult:
        wanted = args.get("skillName") or ""
        if not wanted:
            return self.failed("Parameter 'skillName' is required for get.")
        skills = self.LIBRARY.all()
        skill = next((s for s in skills if s.name.lower() == wanted.lower()), None)
        if skill is None:
            return self.failed(f"Skill '{wanted}' not found. Available: {', '.join(s.name for s in skills)}")
        fields = ("name", "category", "description", "requires_write", "verified", "parameters", "content")
        return [self.text(JsJson.dumps({name: getattr(skill, name) for name in fields}, indent=2))]

    def _json(self, **items: list[dict]) -> list[types.ContentBlock]:
        return [self.text(JsJson.dumps({"count": sum(map(len, items.values())), **items}, indent=2))]


SKILLS = SkillsTool(
    name="civil3d_skills",
    role="lector",
    description=(
        "Browse and read Civil 3D code skills (documented C# code templates). Use 'list' to see "
        "available skills, 'search' to find by keyword, 'get' to read the full skill with code template. "
        "Skills are pre-built C# patterns you can adapt and execute via civil3d_execute or civil3d_query."
    ),
    input_schema=Schema.of({
        "action": {"type": "string", "enum": ["list", "search", "get"], "description": (
            "list = show all skills, search = find by keyword, get = read full skill"
        )},
        "category": {"type": "string", "description": (
            "Filter by category (surfaces, alignments, points, etc.)"
        )},
        "query": {"type": "string", "description": (
            "Search query for 'search' action"
        )},
        "skillName": {"type": "string", "description": (
            "Skill name for 'get' action"
        )},
    }, required=("action",)),
    command=None,
    failure="Skills error",
)
