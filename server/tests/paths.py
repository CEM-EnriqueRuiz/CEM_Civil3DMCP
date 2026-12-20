"""Where the tests find the repo, its sources and the fixtures."""

import json
import re
from pathlib import Path

SERVER = Path(__file__).resolve().parents[1]
REPO = SERVER.parent
PLUGIN = REPO / "plugin" / "Civil3dMcpPlugin"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def fixture(name: str):
    """What the Node server published and answered, captured from its source at e57b3f1 before it was deleted (#70)."""
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def source(path: str) -> str:
    return (REPO / path).read_text(encoding="utf-8-sig").replace("\r\n", "\n")


def csharp(path: str) -> str:
    """C# without its comments: only code counts."""
    text = re.sub(r"/\*[\s\S]*?\*/", "", source(path))
    return re.sub(r"(^|\s)//.*$", r"\1", text, flags=re.M)
