// The MCP entry follows the repo's name (root decision 0050 point 8): `cem-civil3dmcp-local`, because the server
// runs on the user's computer; the plain `cem-civil3dmcp` is the server's own name, the same wherever it runs.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

const repo = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const read = (rel) => readFileSync(path.join(repo, rel), "utf8");

test(".mcp.json declares cem-civil3dmcp-local on build/index.js, and no civil3d entry", () => {
  const servers = JSON.parse(read(".mcp.json")).mcpServers;
  assert.deepEqual(servers["cem-civil3dmcp-local"], { type: "stdio", command: "node", args: ["build/index.js"] });
  assert.equal(servers.civil3d, undefined);
});

test("setup_claude.ps1 registers cem-civil3dmcp-local and removes a stale civil3d entry", () => {
  const setup = read("setup_claude.ps1");
  assert.match(setup, /Add-Member -NotePropertyName "cem-civil3dmcp-local" -NotePropertyValue \$entry -Force/);
  assert.match(setup, /\$json\.mcpServers\.PSObject\.Properties\.Remove\("civil3d"\)/);
  assert.match(setup, /Copy-Item \$cfg "\$cfg\.bak-cem-civil3dmcp-local" -Force/);
  assert.doesNotMatch(setup, /-NotePropertyName "civil3d"/);
});

test("the server declares its own name, cem-civil3dmcp", () => {
  assert.match(read("src/index.ts"), /new McpServer\(\{\s*name: "cem-civil3dmcp",/);
});
