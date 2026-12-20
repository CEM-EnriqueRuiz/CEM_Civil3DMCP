"""The read tools: one compiled handler each in the plugin (DrawingReads.cs), with no C# taken from the caller, so a
lector's. Each answers what its template of skills/ answers; like a query, it takes no document lock, leaves no undo
step and creates nothing.
"""

from .base import Civil3dTool, Schema

_NEXT = " For anything else, see civil3d_skills."


def _filter(text: str) -> dict:
    return {"type": "string", "maxLength": 200, "description": text}


HEALTH = Civil3dTool(
    name="civil3d_health",
    role="lector",
    description=(
        "Check that Civil 3D answers: active drawing, plugin version, AutoCAD version and product, whether the Map 3D API is "
        "loaded, and the script time limit. It fails while no drawing is open or a dialog blocks Civil 3D."
    ),
    input_schema=Schema.of({}),
    command="getCivil3DHealth",
    failure="Health check failed",
)
DRAWING_INFO = Civil3dTool(
    name="civil3d_drawing_info",
    role="lector",
    description=(
        "The active drawing at a glance: name, path, coordinate system, units, and how many surfaces, alignments, corridors, "
        "sites, pipe networks and COGO points it has. A good first call." + _NEXT
    ),
    input_schema=Schema.of({}),
    command="getDrawingInfo",
    failure="Drawing info failed",
)
LIST_SURFACES = Civil3dTool(
    name="civil3d_list_surfaces",
    role="lector",
    description=(
        "List the drawing's surfaces: name, handle, layer, style and type (TIN, Grid, Other), with the minimum and maximum "
        "elevation and the number of points of each TIN surface." + _NEXT
    ),
    input_schema=Schema.of({}),
    command="listSurfaces",
    failure="List surfaces failed",
)
LIST_ALIGNMENTS = Civil3dTool(
    name="civil3d_list_alignments",
    role="lector",
    description=(
        "List the drawing's alignments: name, handle, length, start and end station, layer, style and number of entities. "
        "Lengths are in drawing units." + _NEXT
    ),
    input_schema=Schema.of({}),
    command="listAlignments",
    failure="List alignments failed",
)
LIST_CORRIDORS = Civil3dTool(
    name="civil3d_list_corridors",
    role="lector",
    description=(
        "List the drawing's corridors: baselines (alignment, profile), their regions (stations, assembly, frequency), the "
        "corridor surfaces, and whether each corridor is out of date." + _NEXT
    ),
    input_schema=Schema.of({}),
    command="listCorridors",
    failure="List corridors failed",
)
LIST_PIPE_NETWORKS = Civil3dTool(
    name="civil3d_list_pipe_networks",
    role="lector",
    description=(
        "List the drawing's pipe networks: their structures (size, position, rim and sump elevation) and pipes (size, 2D "
        "length, slope, inverts, connected structures). Slope is a ratio: 0.01 is 1 %." + _NEXT
    ),
    input_schema=Schema.of({}),
    command="listPipeNetworks",
    failure="List pipe networks failed",
)
QUERY_ENTITIES = Civil3dTool(
    name="civil3d_query_entities",
    role="lector",
    description=(
        "Find model-space entities by type, layer and window: handle, type, layer, extents, and the length and area of "
        "curves. `total` counts every match, `returned` the ones listed." + _NEXT
    ),
    input_schema=Schema.of({
        "typeFilter": _filter("The .NET class name, whole: Polyline, Line, BlockReference, Alignment, TinSurface... Omit for all."),
        "layerFilter": _filter("Layer name, with * and ? as wildcards (e.g. C-ROAD*). Omit for all."),
        "window": {
            "type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4,
            "description": "[xmin, ymin, xmax, ymax] in drawing units: only entities whose extents touch it.",
        },
        "limit": {"type": "integer", "minimum": 1, "maximum": 1000, "description": "The most entities listed (default 300)."},
    }),
    command="queryEntities",
    failure="Query entities failed",
)
LIST_STYLES = Civil3dTool(
    name="civil3d_list_styles",
    role="lector",
    description=(
        "List the drawing's Civil 3D style names, by collection (SurfaceStyles, AlignmentStyles, "
        "LabelSetStyles.AlignmentLabelSetStyles...)." + _NEXT
    ),
    input_schema=Schema.of({"filter": _filter("Only the collections whose name contains this text (e.g. Surface). Omit for all.")}),
    command="listStyles",
    failure="List styles failed",
)

READ_TOOLS = [HEALTH, DRAWING_INFO, LIST_SURFACES, LIST_ALIGNMENTS, LIST_CORRIDORS, LIST_PIPE_NETWORKS, QUERY_ENTITIES, LIST_STYLES]
