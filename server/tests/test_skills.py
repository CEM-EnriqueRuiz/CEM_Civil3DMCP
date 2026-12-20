"""How a template file is read. The 48 of skills/ are compared whole in test_parity.py."""

from cem_civil3d_mcp.tools.skills import SkillLibrary

FILE = """---
name: one
category: cad
description: First: with a colon
requires_write: true
parameters:
  - name: a
    type: double
    required: true
  - name: b
    description: only this (e.g. "x")
---

## Code
"""


def test_every_field_and_parameter(tmp_path):
    (tmp_path / "cad").mkdir()
    (tmp_path / "cad" / "one.skill.md").write_bytes(FILE.replace("\n", "\r\n").encode())
    (skill,) = SkillLibrary(tmp_path).all()
    assert (skill.name, skill.category, skill.description, skill.requires_write, skill.verified, skill.content) == (
        "one", "cad", "First: with a colon", True, "no", "## Code")
    assert skill.parameters == [{"name": "a", "type": "double", "required": True},
                                {"name": "b", "type": "string", "required": False, "description": 'only this (e.g. "x")'}]


def test_a_file_that_is_not_a_template_is_left_out(tmp_path):
    (tmp_path / "README.md").write_text(FILE)
    (tmp_path / "broken.skill.md").write_text("no front matter")
    (tmp_path / "bare.skill.md").write_text("---\nparameters: []\n---\n")
    assert [(s.name, s.category, s.parameters) for s in SkillLibrary(tmp_path).all()] == [("bare", "general", [])]
    assert SkillLibrary(tmp_path / "missing").all() == []
