"""CEMENGAL/CEM_Workspace#55: the flow source (flujo.fuente.json) is coherent by CEM_RAG's own checks. CEM_RAG is a sibling
repo, loaded by path; when its builder is missing the test fails, never skips."""

import importlib.util

from ..paths import REPO

FLUJO = REPO.parent / "CEM_RAG" / "src" / "cem_rag" / "flujo.py"


def test_the_flow_source_is_coherent():
    assert FLUJO.is_file(), f"CEM_RAG's flow builder is missing: {FLUJO}"
    spec = importlib.util.spec_from_file_location("cem_rag_flujo", FLUJO)
    flujo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(flujo)
    assert flujo.comprobar_repo(REPO) == []
