"""The code the guards scan: the plugin, the server, its bench and the scripts; never the tests, the templates or what a
build leaves."""

import io
import re
import tokenize
from dataclasses import dataclass
from pathlib import Path

from ..paths import REPO

CODE = (".cs", ".csproj", ".py", ".ps1", ".bat", ".sh")
SKIP = {".git", ".venv", "__pycache__", "node_modules", "build", "dist", "bin", "obj", "C_References", "skills", "tests", ".claude", ".pytest_cache"}


@dataclass(frozen=True)
class Line:
    path: str
    number: int
    code: str  # without its comment

    def __str__(self) -> str:
        return f"{self.path}:{self.number}: {self.code.strip()}"


def code_files(folder: Path = REPO) -> list[Path]:
    found = []
    for path in sorted(folder.iterdir()):
        if path.is_dir():
            if path.name not in SKIP and not path.name.endswith((".Tests", ".egg-info")):
                found += code_files(path)
        elif path.suffix in CODE:
            found.append(path)
    return found


def without_comments(text: str, suffix: str) -> str:
    if suffix == ".py":
        return _python(text)
    if suffix in (".cs", ".csproj"):
        text = re.sub(r"/\*[\s\S]*?\*/|<!--[\s\S]*?-->", lambda m: "\n" * m[0].count("\n"), text)
        return re.sub(r"(^|\s)//.*$", r"\1", text, flags=re.M)
    return re.sub(r"^\s*(#|rem\b|::).*$", "", text, flags=re.M | re.I)


def _python(text: str) -> str:
    """Python without its comments and docstrings, each line in its place."""
    lines = text.splitlines(keepends=True)
    fresh = True  # at the start of a statement, where a lone string is a docstring
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type == tokenize.COMMENT or (token.type == tokenize.STRING and fresh):
            for row in range(token.start[0] - 1, token.end[0]):
                first = token.start[1] if row == token.start[0] - 1 else 0
                last = token.end[1] if row == token.end[0] - 1 else len(lines[row].rstrip("\n"))
                lines[row] = lines[row][:first] + " " * (last - first) + lines[row][last:]
        if token.type not in (tokenize.COMMENT, tokenize.NL):
            fresh = token.type in (tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT)
    return "".join(lines)


def code_lines(*suffixes: str) -> list[Line]:
    lines = []
    for path in code_files():
        if suffixes and path.suffix not in suffixes:
            continue
        text = path.read_text(encoding="utf-8-sig")
        code = without_comments(text, path.suffix)
        lines += [Line(path.relative_to(REPO).as_posix(), n, line) for n, line in enumerate(code.splitlines(), 1)]
    return lines
