// CEMENGAL/CEM_Workspace#55 (Contract v1 §5): flujo.fuente.json is coherent by CEM_RAG's own checks.
// CEM_RAG is a sibling repo; its builder is loaded by path with python -I. Without it the test fails, never skips.
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const REPO = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");
const FLUJO = resolve(REPO, "..", "CEM_RAG", "src", "cem_rag", "flujo.py");

const CHECK = [
  "import importlib.util, json, sys",
  "spec = importlib.util.spec_from_file_location('cem_rag_flujo', sys.argv[1])",
  "module = importlib.util.module_from_spec(spec)",
  "spec.loader.exec_module(module)",
  "print(json.dumps(module.comprobar_repo(sys.argv[2])))",
].join("\n");

test("the flow source is coherent (comprobar_repo gives no problem)", () => {
  assert.ok(existsSync(FLUJO), `CEM_RAG's flow builder is missing: ${FLUJO}`);
  const run = spawnSync(process.env.PYTHON ?? "python", ["-I", "-c", CHECK, FLUJO, REPO], { encoding: "utf-8" });
  assert.equal(run.error, undefined, `python could not start: ${run.error}`);
  assert.equal(run.status, 0, run.stderr);
  assert.deepEqual(JSON.parse(run.stdout), []);
});
