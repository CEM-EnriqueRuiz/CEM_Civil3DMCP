"""civil3d_query and civil3d_execute: any C# in Civil 3D, compiled there (RoslynExecutor.cs). An admin's, both of them:
a query's transaction is aborted, but its script can still do whatever a program of this user can.

A query runs without a document lock and leaves no undo step; an execute runs inside the MCPEXEC command, one undo step.
"""

from .base import Civil3dTool, Schema

SCRIPT_HELP = (
    "Available globals: Document, CivilDoc, Database, Transaction, Editor. Auto-imported: System, "
    "System.Linq, System.Collections.Generic, System.Text, "
    "Autodesk.AutoCAD.{ApplicationServices,DatabaseServices,EditorInput,Geometry,Runtime}, Autodesk.Civil, "
    "Autodesk.Civil.{ApplicationServices,DatabaseServices,Settings}. Add other namespaces with using "
    "directives at the top (e.g. using Autodesk.Civil.DatabaseServices.Styles; or Map 3D: using "
    "Autodesk.Gis.Map; using Autodesk.Gis.Map.ObjectData;). The full AutoCAD .NET API is available too "
    "(blocks, layers, layouts, dimensions...). Return a value to get results back as JSON. Name clashes: "
    "write Autodesk.AutoCAD.DatabaseServices.Entity / DBObject and Autodesk.Civil.DatabaseServices.Surface / "
    "Section / Point explicitly. Check civil3d_skills first for tested templates. "
)


class ScriptTool(Civil3dTool):
    def __init__(self, read_only: bool, **contract):
        super().__init__(command="executeCode", role="admin", **contract)
        self.read_only = read_only

    def params(self, args: dict) -> dict:
        return {"code": args["code"], "readOnly": self.read_only, **{k: args[k] for k in ("description",) if k in args}}


QUERY = ScriptTool(
    name="civil3d_query",
    read_only=True,
    description=(
        "Execute C# code in Civil 3D in READ-ONLY mode (the transaction is never committed; no undo step). "
        "Runs without a document lock: never create or import objects here, not even temporary ones (e.g. a "
        "volume surface, subassemblies) - use civil3d_execute. "
        + SCRIPT_HELP
        + "Use this for querying data: listing objects, getting properties, analyzing surfaces, etc."
    ),
    input_schema=Schema.of({
        "code": {"type": "string", "description": (
            "C# code to query data. Has access to Document, CivilDoc, Database, Transaction, Editor. "
            "Example: var surfaces = new List<object>(); foreach (ObjectId id in "
            "CivilDoc.GetSurfaceIds()) { var s = Transaction.GetObject(id, OpenMode.ForRead) as "
            "TinSurface; surfaces.Add(new { s.Name, s.Layer }); } return surfaces;"
        )},
    }, required=("code",)),
    failure="Query failed",
)

EXECUTE = ScriptTool(
    name="civil3d_execute",
    read_only=False,
    description=(
        "Execute C# code in Civil 3D with write access. The code runs inside a transaction that is committed "
        "on success (an exception rolls everything back). Each call runs as the MCPEXEC command = one undo "
        "step (the user can type U to revert it; Civil 3D must be idle, Esc any active command). Changes are "
        "NOT saved to disk — use civil3d_save. Write files from a script only to a path the user named; "
        "never into an ACC folder (Autodesk Desktop Connector, synced to every colleague) nor next to the "
        "plugin; scratch files go to System.IO.Path.GetTempPath() + \"Cemengal\\\\Civil3DMCP\". "
        + SCRIPT_HELP
        + "Use this for operations that MODIFY the drawing (create, edit, delete objects); verify visually "
        "with civil3d_screenshot."
    ),
    input_schema=Schema.of({
        "code": {"type": "string", "description": (
            "C# code to execute. Has access to Document, CivilDoc, Database, Transaction, Editor. "
            "Example: var id = TinSurface.Create(Database, \"MySurface\"); return new { success = true };"
        )},
        "description": {"type": "string", "description": (
            "Brief description of what this code does (for logging/audit trail)."
        )},
    }, required=("code",)),
    failure="Execution failed",
)
