"""Every template of skills/ on a live Civil 3D: builds a small road project in a SCRATCH drawing (it refuses a saved one),
runs each template with test parameters, compares the eight compiled read tools with their templates on what was built,
and writes report.md, with screenshots, to %TEMP%\\Cemengal\\Civil3DMCP\\Bench.

    python -m bench.templates [--mark-verified] [--only name1,name2]

It needs Civil 3D with an empty drawing, and starts the service and the simulated person itself (lab.py): run it, then
load the plugin. --mark-verified writes the Civil 3D build in the `verified:` line of each template that ran.
"""

import argparse
import asyncio
import base64
import json
import re
import struct
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cem_civil3d_mcp.tools.skills import SkillLibrary, SkillsTool

from .lab import FOLDER, Client, Lab, keep, sign_in, sign_out

COUNT = ("var ms=(BlockTableRecord)Transaction.GetObject(SymbolUtilityServices.GetBlockModelSpaceId(Database),OpenMode.ForRead); "
         "return ms.Cast<ObjectId>().Count();")
TWO_LINES = ("var ms=(BlockTableRecord)Transaction.GetObject(SymbolUtilityServices.GetBlockModelSpaceId(Database),OpenMode.ForWrite); "
             "foreach (var x in new[]{0.0, 10.0}) { var l=new Line(new Point3d(x,-700,0),new Point3d(x+5,-700,0)); ms.AppendEntity(l); "
             "Transaction.AddNewlyCreatedDBObject(l,true);} return 2;")


def cs(text: str) -> str:
    """A C# string literal: JSON's escapes are C#'s too."""
    return json.dumps(text)


def points(rows: list[list[float]]) -> str:
    return "new double[][] { " + ", ".join("new[] { " + ", ".join(f"{v:.3f}" for v in row) + " }" for row in rows) + " }"


@dataclass
class Template:
    name: str
    path: Path
    blocks: list[str]

    @staticmethod
    def all(library: SkillLibrary) -> dict[str, "Template"]:
        found = {}
        for path in library._files(library.folder):
            text = path.read_text(encoding="utf-8")
            name = re.search(r"^name:\s*(.+)$", text, re.M)[1].strip()
            found[name] = Template(name, path, re.findall(r"```csharp\n([\s\S]*?)```", text))
        return found

    def code(self, block: int, params: dict[str, str]) -> str:
        """The block with `<declaration> name = <anything>;` replaced inside its parameters section."""
        code = self.blocks[block]
        start, end = code.find("// ---- parameters ----"), code.find("// ---- end parameters ----")
        if not params:
            return code
        assert start >= 0 and end > start, f"{self.name}[{block}] has no parameters section"
        section = code[start:end]
        for name, value in params.items():
            place = re.compile(rf"((?:^|\n)\s*[\w\[\]<>?,.()\s]*?\b{name}\s*=\s*)([\s\S]*?);(?=\s*(?://[^\n]*)?\n)")
            assert place.search(section), f"parameter '{name}' is not in {self.name}[{block}]"
            section = place.sub(lambda m, value=value: f"{m[1]}{value};", section, count=1)
        return code[:start] + section + code[end:]


@dataclass
class Step:
    """One template's block, or a piece of C#, or (in `do`) anything else. `params` may wait for what earlier steps kept."""

    label: str
    template: str | None = None
    block: int = 0
    write: bool = False
    params: dict[str, str] | Callable[[dict], dict[str, str]] = field(default_factory=dict)
    code: str | None = None
    before: str | None = None  # C# run first, as a write; its result is kept as `before`
    keep: str | None = None  # the name under which the result's handle is kept
    do: Callable | None = None


def T(template: str, params=None, *, write: bool = False, block: int = 0, keep: str | None = None, before: str | None = None, label: str | None = None) -> Step:
    return Step(label or template + (f"[{block}]" if block else ""), template, block, write, params or {}, keep=keep, before=before)


async def scratch_only(client: Client, kept: dict) -> Any:
    drawing = await client.get("civil3d_query", code="return new { named = Document.IsNamedDrawing, name = Document.Name };")
    if drawing["named"]:
        raise SystemExit(f"the active drawing, {drawing['name']}, is a saved one: open a new empty drawing")
    return drawing


def screenshot(name: str, **arguments) -> Callable:
    async def shoot(client: Client, kept: dict) -> Any:
        good, text, blocks = await client.ask("civil3d_screenshot", **arguments)
        assert good, text
        image = base64.b64decode(next(b.data for b in blocks if b.type == "image"))
        keep(f"shot_{name}.png", image)
        assert image.startswith(b"\x89PNG") and len(image) > 2000, "not an image of anything"
        return text
    return shoot


async def one_undo_step(client: Client, kept: dict) -> Any:
    before = await client.get("civil3d_query", code=COUNT)
    await client.get("civil3d_execute", code=TWO_LINES)
    after = await client.get("civil3d_query", code=COUNT)
    await client.send("_.U ")
    undone = await client.until(before, lambda: client.get("civil3d_query", code=COUNT))
    assert (after, undone) == (before + 2, before), f"{before}, {after} after the write, {undone} after one U"
    return {"before": before, "afterExecute": after, "afterU": undone}


def same_as_template(tool: str, template: str, arguments: dict | None = None, params: dict[str, str] | None = None) -> Step:
    """A compiled read tool gives what its template gives, on the same drawing."""
    async def compare(client: Client, kept: dict) -> Any:
        compiled = await client.get(tool, **(arguments or {}))
        script = await client.get("civil3d_query", code=kept["templates"][template].code(0, params or {}))
        assert compiled == script, f"tool: {json.dumps(compiled)[:500]}\ntemplate: {json.dumps(script)[:500]}"
        return compiled
    return Step(f"{tool} = {template}" + (f" {json.dumps(arguments)}" if arguments else ""), do=compare)


def shapefile(stem: str) -> Path:
    """A point shapefile of two points, for import_shp."""
    shape = [(100.0, 50.0), (200.0, 80.0)]

    def header(length: int) -> bytes:
        return struct.pack(">i20xi", 9994, length // 2) + struct.pack("<2i4d32x", 1000, 1, 100, 50, 200, 80)
    records = b"".join(struct.pack(">2i", n, 10) + struct.pack("<i2d", 1, *p) for n, p in enumerate(shape, 1))
    index = b"".join(struct.pack(">2i", (100 + n * 28) // 2, 10) for n in range(len(shape)))
    fields = struct.pack("<4BIHH20x", 3, 126, 1, 1, len(shape), 65, 11) + b"NAME".ljust(11, b"\0") + b"C" + bytes(4) + bytes([10]) + bytes(15) + b"\r"
    keep(f"{stem}.shx", header(100 + len(index)) + index)
    keep(f"{stem}.dbf", fields + b"".join(b" " + f"PT{n}".ljust(10).encode() for n in range(1, len(shape) + 1)) + b"\x1a")
    return keep(f"{stem}.shp", header(100 + len(records)) + records)


GROUND = """
var n = 0;
for (double x = 0; x <= 400; x += 20) for (double y = -100; y <= 200; y += 20)
{
    double z = 100 + 0.02 * x + 3 * Math.Sin(y / 40.0) + 2 * Math.Cos(x / 70.0);
    var id = CivilDoc.CogoPoints.Add(new Point3d(x, y, z), true);
    ((CogoPoint)Transaction.GetObject(id, OpenMode.ForWrite)).RawDescription = "TN"; n++;
}
return new { n };"""
POLYLINE = """
var pl = new Polyline(); pl.AddVertexAt(0, new Point2d(60, 120), 0, 0, 0); pl.AddVertexAt(1, new Point2d(340, 140), 0, 0, 0);
var ms = (BlockTableRecord)Transaction.GetObject(SymbolUtilityServices.GetBlockModelSpaceId(Database), OpenMode.ForWrite);
ms.AppendEntity(pl); Transaction.AddNewlyCreatedDBObject(pl, true); return new { handle = pl.Handle.ToString() };"""
TAG_BLOCK = """
var bt = (BlockTable)Transaction.GetObject(Database.BlockTableId, OpenMode.ForWrite);
if (!bt.Has("MCP_TAG")) {
  var btr = new BlockTableRecord { Name = "MCP_TAG" }; bt.Add(btr); Transaction.AddNewlyCreatedDBObject(btr, true);
  var c = new Circle(Point3d.Origin, Vector3d.ZAxis, 2); btr.AppendEntity(c); Transaction.AddNewlyCreatedDBObject(c, true);
  var ad = new AttributeDefinition(new Point3d(3, 0, 0), "", "REF", "Ref?", Database.Textstyle) { Height = 1.5 };
  btr.AppendEntity(ad); Transaction.AddNewlyCreatedDBObject(ad, true);
} return new { ok = true };"""
EG, FG, AXIS = cs("EG"), cs("FG"), cs("Eje 1")

PLAN = [
    Step("a scratch drawing", do=scratch_only),
    T("drawing_info"),
    Step("336 ground points (TN)", code=GROUND, write=True),
    T("create_cogo_points", {"points": 'new[] { (e: 395.0, n: 195.0, z: 108.0, d: "TOPO") }'}, write=True),
    T("list_cogo_points"),
    T("point_groups", {"groupName": cs("TN"), "rawDescriptions": cs("TN*")}, write=True),
    T("surface_from_points", {"surfaceName": EG, "pointGroupName": cs("TN")}, write=True),
    T("create_tin_surface", {"surfaceName": FG, "xyz": points([[0, -100, 101], [400, -100, 109], [400, 200, 109], [0, 200, 101], [200, 50, 104]])}, write=True),
    T("list_surfaces"),
    T("surface_elevation", {"surfaceName": EG, "x": "100.0", "y": "50.0"}),
    T("surface_sample_along", {"surfaceName": EG, "gridStep": "100.0", "gridMax": "new double[] { 400, 200 }"}),
    T("surface_volume", {"baseSurface": EG, "comparisonSurface": FG}, write=True),
    T("create_polyline", {"vertices": points([[20, -80], [380, -80], [380, 180], [20, 180]]), "closed": "true"}, write=True, keep="boundary"),
    T("create_polyline", {"vertices": points([[50, 0, 103], [350, 0, 108]])}, write=True, block=1, keep="breakline"),
    T("surface_breaklines_boundary", lambda k: {"surfaceName": FG, "breaklineHandles": f"new[] {{ {cs(k['breakline'])} }}", "boundaryHandle": cs(k["boundary"])}, write=True),
    T("create_alignment_from_polyline", {"alignmentName": AXIS, "vertices": points([[10, 10], [150, 60], [300, 30], [390, 90]])}, write=True),
    T("list_alignments"),
    T("alignment_geometry", {"alignmentName": AXIS, "stationInterval": "50.0"}),
    T("station_offset", {"alignmentName": AXIS, "station": "100.0", "offset": "-5.0"}),
    T("station_offset", {"alignmentName": AXIS, "x": "150.0", "y": "60.0"}, block=1),
    T("create_offset_alignment", {"parentAlignment": AXIS, "offset": "-3.5"}, write=True),
    T("create_surface_profile", {"alignmentName": AXIS, "surfaceName": EG}, write=True),
    T("create_layout_profile", {"alignmentName": AXIS, "pvis": points([[0, 101], [150, 104.5], [300, 104], [403.5, 108]]), "curveLength": "60.0"}, write=True),
    T("profile_report", {"alignmentName": AXIS, "stationInterval": "50.0"}),
    T("create_profile_view", {"alignmentName": AXIS, "insertPoint": "new Point3d(0, -300, 0)"}, write=True, keep="profile_view"),
    T("zoom_to_area", lambda k: {"handle": cs(k["profile_view"])}),
    Step("screenshot of the profile view", do=screenshot("profile_view", mode="view", width=1400, height=900)),
    T("feature_line_from_polyline", lambda k: {"polylineHandle": cs(k["before"]["handle"]), "featureLineName": cs("FL Test"), "surfaceName": EG}, write=True, before=POLYLINE),
    T("list_feature_lines"),
    T("labels", {"surfaceName": EG, "alignmentName": AXIS, "spotPoints": points([[100, 100], [250, 0]])}, write=True),
    T("list_styles"),
    T("create_pipe_run", {"networkName": cs("Saneamiento Test"), "surfaceName": EG, "points": points([[40, -60, 99], [120, -60, 98.5], [200, -50, 98]])}, write=True),
    T("list_pipe_networks"),
    T("create_simple_corridor", {"alignmentName": AXIS, "profileName": cs("Eje 1 - Rasante"), "targetSurface": EG}, write=True),
    T("list_corridors"),
    T("corridor_rebuild", {"frequency": "20.0"}, write=True),
    T("surface_volume", {"baseSurface": EG, "comparisonSurface": cs("Corredor Eje 1 Top")}, write=True, label="surface_volume of the corridor"),
    T("create_sample_lines", {"alignmentName": AXIS, "interval": "50.0"}, write=True),
    T("section_report", {"alignmentName": AXIS, "maxSampleLines": "3"}),
    T("create_section_views", {"alignmentName": AXIS, "basePoint": "new Point3d(0, -500, 0)"}, write=True),
    T("earthwork_report", {"surfaceName": EG}),
    T("road_quick_start"),
    T("list_parcels"),
    T("layers", {"layerName": cs("MCP-TEST"), "aci": "1"}, write=True),
    T("blocks_attributes", {"insertBlock": cs("MCP_TAG"), "insertPoint": "new Point3d(150, 60, 0)",
                            "attributeValues": 'new Dictionary<string, string> { ["REF"] = "PK 0+150" }'}, write=True, before=TAG_BLOCK),
    T("text_and_dimensions", write=True),
    T("query_entities", {"typeFilter": cs("Polyline")}),
    T("layouts", {"newLayout": cs("MCP Test")}, write=True),
    T("xrefs"),
    T("import_export_points", lambda k: {"filePath": cs(str(FOLDER / "export.csv"))}, block=1),
    T("import_export_points", lambda k: {"filePath": cs(str(keep("import.csv", "9001,50,50,105,IMP\n9002,60,60,105.5,IMP\n")))}, write=True),
    T("map_project_info"),
    T("transform_coordinates", {"fromCode": cs("ETRS89.UTM-30N"), "toCode": cs("LL84")}),
    T("object_data", lambda k: {"tableName": cs("MCP_TEST"), "entityHandles": f"new[] {{ {cs(k['boundary'])} }}"}, write=True, block=1),
    T("object_data", lambda k: {"entityHandles": f"new[] {{ {cs(k['boundary'])} }}"}),
    T("import_shp", lambda k: {"filePath": cs(str(shapefile("points")))}, write=True),
    T("zoom_to_area", label="zoom_to_area, all"),
    Step("screenshot of everything", do=screenshot("all", mode="view", zoomExtents=True)),
    Step("screenshot of the drawing window", do=screenshot("drawing", mode="drawing")),
    Step("screenshot of Civil 3D's window", do=screenshot("window", mode="window", maxSize=1400)),
    same_as_template("civil3d_drawing_info", "drawing_info"),
    same_as_template("civil3d_list_surfaces", "list_surfaces"),
    same_as_template("civil3d_list_alignments", "list_alignments"),
    same_as_template("civil3d_list_corridors", "list_corridors"),
    same_as_template("civil3d_list_pipe_networks", "list_pipe_networks"),
    same_as_template("civil3d_query_entities", "query_entities"),
    same_as_template("civil3d_query_entities", "query_entities", {"typeFilter": "polyline", "layerFilter": "?", "limit": 2},
                     {"typeFilter": cs("polyline"), "layerFilter": cs("?"), "limit": "2"}),
    same_as_template("civil3d_query_entities", "query_entities", {"layerFilter": "*", "window": [0, 0, 100, 100.5]},
                     {"layerFilter": cs("*"), "window": "new double[] { 0, 0, 100, 100.5 }"}),
    same_as_template("civil3d_list_styles", "list_styles"),
    same_as_template("civil3d_list_styles", "list_styles", {"filter": "surface"}, {"filter": cs("surface")}),
    Step("one civil3d_execute is one undo step", do=one_undo_step),
]


class TemplateRun:
    def __init__(self, client: Client, only: set[str] | None = None):
        self.client = client
        self.only = only
        self.kept: dict[str, Any] = {"templates": Template.all(SkillsTool.LIBRARY)}
        self.rows: list[tuple[bool, str, int, str, Any]] = []
        self.good: dict[str, bool] = {}

    async def all(self) -> bool:
        for step in PLAN:
            if self.only and step.template and step.template not in self.only:
                continue
            began = time.monotonic()
            try:
                result, why = await self._one(step), ""
            except Exception as error:  # a step that fails is a row of the report, and the next one runs
                result, why = None, str(error) or repr(error)
            ok = not why
            if step.template:
                self.good[step.template] = ok and self.good.get(step.template, True)
            ms = int((time.monotonic() - began) * 1000)
            print(f"{'PASS' if ok else 'FAIL'}  {step.label}  ({ms} ms) {why.splitlines()[0] if why else ''}", flush=True)
            self.rows.append((ok, step.label, ms, why, result))
        return all(row[0] for row in self.rows)

    async def _one(self, step: Step) -> Any:
        if step.do:
            return await step.do(self.client, self.kept)
        if step.before:
            self.kept["before"] = await self.client.get("civil3d_execute", code=step.before)
        code = step.code
        if step.template:
            code = self.kept["templates"][step.template].code(step.block, step.params(self.kept) if callable(step.params) else step.params)
        result = await self.client.get("civil3d_execute" if step.write else "civil3d_query", code=code)
        if isinstance(result, dict) and result.get("error"):
            raise RuntimeError(f"the template returned an error: {json.dumps(result)}")
        if step.keep:
            self.kept[step.keep] = result["handle"]
        return result

    def mark_verified(self, build: str) -> None:
        for name, ok in self.good.items():
            skill = self.kept["templates"][name]
            text = skill.path.read_text(encoding="utf-8")
            marked = re.sub(r"^verified:.*$", f"verified: {build if ok else 'no'}", text, count=1, flags=re.M)
            if marked != text:
                skill.path.write_text(marked, encoding="utf-8", newline="\n")

    def report(self, health: dict) -> Path:
        good = sum(row[0] for row in self.rows)
        table = "".join(f"| {'✅' if ok else '❌'} | {label} | {ms} | {why[:600].replace('|', chr(92) + '|').replace(chr(10), '<br>')} |\n" for ok, label, ms, why, _ in self.rows)
        results = "".join(f"### {label}\n\n```json\n{json.dumps(result, indent=1, ensure_ascii=False)[:1500]}\n```\n\n" for _, label, _, _, result in self.rows)
        return keep("report.md", f"# The templates on a live Civil 3D\n\n{json.dumps(health)}\n\n**{good}/{len(self.rows)} passed**\n\n"
                                 f"| | step | ms | why |\n|---|---|---|---|\n{table}\n## Results\n\n{results}")


async def run(lab: Lab, only: set[str] | None, mark: bool) -> bool:
    async with lab.client("admin") as client:
        await client.windows()
        health = await client.get("civil3d_health")
        templates = TemplateRun(client, only)
        passed = await templates.all()
        if mark:
            templates.mark_verified(f"Civil 3D 2027 ({health['acadVersion']})")
        missing = sorted(set(templates.kept["templates"]) - set(templates.good))
        print(f"report: {templates.report(health)}" + (f"; templates without a step: {missing}" if missing and not only else ""))
        return passed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mark-verified", action="store_true")
    parser.add_argument("--only", type=lambda text: set(text.split(",")))
    options = parser.parse_args()
    sys.stdout.reconfigure(errors="replace")
    sign_in()
    try:
        with Lab() as lab:
            print("Load the plugin in Civil 3D now, with a new empty drawing.", flush=True)
            passed = asyncio.run(run(lab, options.only, options.mark_verified))
    finally:
        sign_out()
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
