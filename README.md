# Civil 3D MCP server

An MCP server that lets AI assistants read and change the drawing open in **Autodesk Civil 3D**: ten read-only tools, and C# run inside
Civil 3D (the full AutoCAD, Civil 3D and Map 3D .NET API) for an Admin.

```
MCP client ── stdio ── bridge ── HTTPS, VPN ── Civil3DMCP service ── WebSocket ─┐
                                               NES, 127.0.0.1:7447              ├── Civil3dMcpPlugin.dll, inside Civil 3D
MCP client ── stdio ── cem_civil3d_mcp ──────── 127.0.0.1:8766, read-only ──────┘
```

The server is `server/cem_civil3d_mcp`, in Python, on the core every Cemengal software service shares (`cem-mcp-service`,
`CEM_PythonExtended/software_mcp`, CEMENGAL/CEM_Workspace#68). The plugin is in `plugin/`, in C#, with the link of `CEM_CSharpExtended`.

## The three entries of `.mcp.json`

| Entry | Goes to | Tools |
|---|---|---|
| `cem-civil3dmcp` | the service on NES, through the VPN, with the session you signed in with in Civil 3D | your CEM role's |
| `cem-civil3dmcp-local` | the same service on this computer (`http://localhost:7447/civil3d/mcp`), to test a development | your CEM role's |
| `cem-civil3dmcp-default` | this computer's Civil 3D, without an account | a Lector's, read-only |

Before 2.0.0, `cem-civil3dmcp-local` was the Node server on this computer; that is `cem-civil3dmcp-default` now.

## Tools and roles

| Tool | Role | Purpose |
|------|------|---------|
| `civil3d_health` | Lector | Whether Civil 3D answers, its versions and the active drawing |
| `civil3d_drawing_info` | Lector | Name, path, coordinate system, units and object counts |
| `civil3d_list_surfaces`, `_list_alignments`, `_list_corridors`, `_list_pipe_networks` | Lector | What each kind of object is and where |
| `civil3d_query_entities` | Lector | Model-space entities by type, layer and window |
| `civil3d_list_styles` | Lector | The style names, by collection |
| `civil3d_skills` | Lector | List / search / read the tested C# templates in `skills/`; works with Civil 3D closed |
| `civil3d_screenshot` | Lector; Editor with `zoomExtents` | Image of the drawing (`view` off-screen render, `drawing` window, `window` whole app). A copy goes to `%TEMP%\Cemengal\Civil3DMCP\Screenshots`, pruned |
| `civil3d_save` | Editor | Save, or Save As to a path outside ACC |
| `civil3d_query` | Admin | Run C# **read-only** (transaction never committed) |
| `civil3d_execute` | Admin | Run C# with **write** access (committed; one undo step per call; not saved to disk) |

With several Civil 3D windows of yours, the service's `civil3d_sessions` lists them and the bridge's `civil3d_use_session` chooses one.

Script globals: `Document`, `CivilDoc`, `Database`, `Transaction`, `Editor`.
Auto-imported: `System`, `System.Linq`, `System.Collections.Generic`, `System.Text`, `Autodesk.AutoCAD.{ApplicationServices,DatabaseServices,EditorInput,Geometry,Runtime}`,
`Autodesk.Civil`, `Autodesk.Civil.{ApplicationServices,DatabaseServices,Settings}`.
Anything else (e.g. `Autodesk.Civil.DatabaseServices.Styles`, Map 3D `Autodesk.Gis.Map.*`, `OSGeo.MapGuide`) via `using` lines at the top of the script —
Map 3D assemblies are referenced automatically but not imported, because their type names (`Table`, `Record`…) clash with AutoCAD's.

## Skills (48)

Templates start with a `// ---- parameters ----` block; ✏️ = needs `civil3d_execute`, 👁 = read-only.
`verified:` in each file records the Civil 3D build it last passed `python -m bench.templates` on.

| Area | Skill | | What it does |
|---|---|---|---|
| drawing | `drawing_info` | 👁 | Get comprehensive information about the active Civil 3D drawing |
| surfaces | `create_tin_surface` | ✏️ | Create a new TIN surface and optionally add 3D points to it |
| surfaces | `list_surfaces` | 👁 | List all surfaces in the active Civil 3D drawing with name, type, layer, and basic statistics |
| surfaces | `surface_breaklines_boundary` | ✏️ | Add standard breaklines (3D polylines / feature lines) and an outer boundary (closed polyline) to a TIN surface |
| surfaces | `surface_elevation` | 👁 | Get the elevation of a surface at a specific X,Y coordinate |
| surfaces | `surface_from_points` | ✏️ | Build or update a TIN surface from COGO points (a point group) or from an explicit list of XYZ points |
| surfaces | `surface_sample_along` | 👁 | Sample surface elevations along a polyline/alignment/line (by handle) or on a regular grid of XY points; read-only |
| surfaces | `surface_volume` | ✏️ | Cut/fill volumes between two surfaces via a temporary TIN volume surface (erased again unless keepVolumeSurface) |
| points | `create_cogo_points` | ✏️ | Create COGO points from coordinates with optional descriptions |
| points | `import_export_points` | ✏️ | Import COGO points from a PNEZD text/CSV file, or export points to CSV |
| points | `list_cogo_points` | 👁 | List COGO points in the drawing, optionally filtered by point group |
| points | `point_groups` | ✏️ | List point groups, or create a point group filtered by raw description (wildcards), point numbers or elevation |
| alignments | `alignment_geometry` | 👁 | Report an alignment's geometry - tangents, curves, spirals with stations, lengths, radii; plus points at a station interval |
| alignments | `create_alignment_from_polyline` | ✏️ | Create a centerline alignment from an existing polyline (by handle) or from a list of XY vertices |
| alignments | `create_offset_alignment` | ✏️ | Create an offset alignment (e.g. edge of pavement) at a constant offset from a parent alignment |
| alignments | `list_alignments` | 👁 | List all alignments in the drawing with name, length, start/end stations |
| alignments | `station_offset` | 👁 | Convert between station+offset and X,Y coordinates along an alignment |
| profiles | `create_layout_profile` | ✏️ | Create a design (layout) profile from a list of PVIs (station, elevation), optionally with symmetric vertical curves |
| profiles | `create_profile_view` | ✏️ | Create a profile view (graph) for an alignment at an insertion point; all its profiles are drawn in it |
| profiles | `create_surface_profile` | ✏️ | Create an existing-ground profile by sampling a surface along an alignment |
| profiles | `profile_report` | 👁 | List an alignment's profiles and sample elevations/grades at a station interval (e.g. compare design vs ground) |
| sections | `create_sample_lines` | ✏️ | Create a sample line group along an alignment with sample lines every N units, sampling the chosen surfaces (and corridors) |
| sections | `create_section_views` | ✏️ | Create one section view per sample line of a group, laid out in a grid starting at a base point |
| sections | `section_report` | 👁 | Read cross-section data (offset/elevation points per source) for each sample line of a group; read-only |
| corridors | `corridor_rebuild` | ✏️ | Rebuild one corridor (or all) and report time taken; optionally change the tangent/curve frequency first |
| corridors | `create_simple_corridor` | ✏️ | Build a basic road corridor - assembly with stock lane + shoulder + daylight subassemblies, corridor on alignment/profile, Top corridor surface |
| corridors | `list_corridors` | 👁 | List corridors with baselines, regions (stations, assembly, frequency), corridor surfaces and out-of-date status |
| pipes | `create_pipe_run` | ✏️ | Create a gravity pipe network run - structures at given XY points connected by pipes, using the first parts list (or a named one) |
| pipes | `list_pipe_networks` | 👁 | List pipe networks with pipes (size, length, slope, inverts, connected structures) and structures (rim, sump, size) |
| grading | `feature_line_from_polyline` | ✏️ | Convert a polyline into a siteless feature line and optionally drape it on a surface (elevations from surface) |
| grading | `list_feature_lines` | 👁 | List feature lines (siteless and per site) with length and elevation range |
| parcels | `list_parcels` | 👁 | List sites and their parcels with area and perimeter |
| styles | `labels` | ✏️ | Add labels - spot elevation labels on a surface at XY points, and (re)apply an alignment label set (station ticks, geometry points) |
| styles | `list_styles` | 👁 | List available Civil 3D style names per object type (surface, alignment, profile, profile view, section view, point, label sets, parts lists...) |
| geometry | `create_polyline` | ✏️ | Create a 2D or 3D polyline from a list of vertices |
| cad | `blocks_attributes` | ✏️ | List block definitions and their references with attribute values, or insert a block reference with attribute values |
| cad | `layers` | ✏️ | List layers (with object counts) or create/update a layer - color (ACI or RGB), linetype, lineweight, on/off, frozen, locked, plot |
| cad | `layouts` | ✏️ | List paper-space layouts (with viewports and plot settings) or create a new layout with a viewport showing a model-space window |
| cad | `query_entities` | 👁 | Find model-space entities filtered by type, layer and/or a bounding window; returns handle, type, layer, extents (and length/area when available) |
| cad | `text_and_dimensions` | ✏️ | Create annotation - MText notes and aligned dimensions between point pairs - on a given layer |
| cad | `xrefs` | ✏️ | List external references (DWG xrefs) with path, status and whether overlaid; optionally attach a DWG as overlay |
| view | `zoom_to_area` | 👁 | Set the current view to a window, to an entity by handle, or to all extents - use before civil3d_screenshot to frame what to check |
| map | `import_shp` | ✏️ | Import a Shapefile (or other FDO/GIS format supported by MAPIMPORT) as AutoCAD objects with attributes as object data |
| map | `map_project_info` | 👁 | Map 3D - current coordinate system of the drawing, object data tables (fields, number of attached records) and whether Map 3D API is available |
| map | `object_data` | ✏️ | Map 3D object data - read the OD records of an entity, or create an OD table and attach a record with values to entities |
| map | `transform_coordinates` | 👁 | Transform XY coordinates between coordinate systems (e.g. ETRS89 UTM 30N <-> WGS84 lat/long) with the Map 3D / MapGuide coordinate library |
| workflows | `earthwork_report` | 👁 | Generate a complete earthwork report - iterates alignments, creates profiles from a surface, and computes cut/fill volumes |
| workflows | `road_quick_start` | ✏️ | Recipe for a complete road study - EG surface, alignment, ground profile, profile view, design profile, corridor, volumes, sections - as an ordered list of skills |

## Setup (Windows)

Double-click **`setup_claude.bat`** (re-runnable; another port: `setup_claude.ps1 -Port <port>`). It logs to
`%TEMP%\Cemengal\Civil3DMCP\setup-yyyyMMdd.log` and:
1. creates `server/.venv` (Python 3.12 or later) and installs the server and the shared core in it (`CEM_PythonExtended` must be cloned beside `CEM_IA`),
2. finds Civil 3D (registry / running acad.exe), copies the 7 reference DLLs to `C_References/`,
3. installs the .NET 10 SDK with winget if missing (Civil 3D 2027 runs on .NET 10; 2025/2026 use .NET 8 and cannot load this DLL, so the bundle asks for R26.0 or later; for those, change `TargetFramework` and the bundle's `SeriesMin` together),
4. `dotnet publish` the plugin (with the shared C# libraries; the sibling repo `..\..\CEM_CSharpExtended` must be cloned) and installs it
   as an autoload bundle in `%APPDATA%\Autodesk\ApplicationPlugins\CEM_Civil3DMCP.bundle`,
5. registers `cem-civil3dmcp-default` and `cem-civil3dmcp` in the Claude desktop config (MS Store and classic paths), removing the Node
   server's entry (`civil3d`, or `cem-civil3dmcp-local` run by `node`), with a `.bak-cem-civil3dmcp` backup. A config it
   cannot read is named and left as it is, and its text is never shown or logged: it holds other servers' tokens. `CIVIL3D_PORT` is
   persisted (user environment and the config entry) only for a port other than 8766.

Then restart Civil 3D (choose **"Cargar siempre" / "Always load"** when it asks about the unsigned DLL) and fully quit + reopen Claude.

To use this repo's own `.mcp.json` only, the server's environment is enough:

```powershell
python -m venv server\.venv
server\.venv\Scripts\python.exe -m pip install -e ..\..\CEM_PythonExtended\software_mcp -e "server[dev]"
```

`cem-mcp-service` is not on PyPI, so it is installed from its repo and never named in `dependencies`.

## Sign in

In Civil 3D, press **`CEM_Civil3DMCP`** (Cemengal tab, panel CEM_AI) and sign in with your CEM account, once per start of Civil 3D: the
session is deleted when it closes. Pressed again, it closes the link and the local socket. With the socket open and no service, as Civil 3D
starts, it asks whether to sign in or to close. It needs no drawing open.

From the command line, `C3DMCPSIGNIN` signs in too, `C3DMCPSTOP` closes the local socket and the link, `C3DMCPSTART` opens the socket
again, and `C3DMCPSTATUS` says how both are. Without signing in, Civil 3D is read-only from this computer. A second Civil 3D finds port
8766 taken, which is no error: it joins the service.

## The service

`server/run_service.sh` (Git Bash, on NES, beside CEM_API) starts it in the foreground on `127.0.0.1:7447`, and `--stop` stops it.
CEM_APIProxy forwards `/civil3d/mcp` and `/civil3d/connect` to it, through the VPN only. It asks CEM_API who each caller is, runs one call
at a time in each Civil 3D, and waits 360 s for it.

## Tests

```powershell
server\.venv\Scripts\python.exe -m pytest server
dotnet test plugin\Civil3dMcpPlugin.Tests
```

On a live Civil 3D with a new empty drawing, as a simulated person and never a real account, from `server\`:
`.venv\Scripts\python.exe -m bench.templates` (every template, and the read tools against their templates) and `-m bench.live` (roles, the local
socket, ACC, a write that times out). Their reports go to `%TEMP%\Cemengal\Civil3DMCP\Bench`.

## Configuration

| Variable | Default | Where | Meaning |
|---|---|---|---|
| `CIVIL3D_PORT` | `8766` | plugin + server | TCP port (8080 is the Revit MCP's; `setup_claude.ps1 -Port <port>` persists another one) |
| `CIVIL3D_SCRIPT_TIMEOUT` | `300` | plugin | seconds per script |
| `CIVIL3D_CONNECT_TIMEOUT` | `5000` | default mode | ms to reach the plugin |
| `CIVIL3D_COMMAND_TIMEOUT` | `360000` | default mode | ms to wait for the plugin |
| `CIVIL3D_HOST` | `localhost` | default mode | this computer only (`localhost` or `127.0.0.1`): each request carries the plugin's token |
| `CEM_CIVIL3DMCP_HUB_URL` | the service on NES | bridge | another service's address |
| `CEM_CIVIL3DMCP_SESSION` | | bridge | one of your Civil 3D windows, by its id |
| `CEM_CIVIL3DMCP_PYTHON` | `server\.venv\Scripts\python.exe` | `.mcp.json` | the Python to run |

## Notes on Civil 3D 2027

**Threading and undo** (verified by hand, Civil 3D 2027, plugin 1.1.3)
- Every request is marshalled onto the main thread through the `SynchronizationContext` captured at load. A no-op is re-posted every 2 s
  while work is pending: Civil 3D's Event Viewer / Welcome panel sometimes swallow the WinForms marshaling message, and without the
  re-post a query could wait 100+ s until the next request arrived.
- `civil3d_execute` runs inside the registered **`MCPEXEC`** command (queued with `SendStringToExecute`), so each call is exactly one
  undo step — **U** echoes `MCPEXEC` and reverts it. `UNDO _BEGIN/_END` inside `ExecuteInCommandContextAsync` did *not* capture the
  changes. If Civil 3D is busy (a command or dialog active) the call fails after 30 s with `CIVIL3D.BUSY` instead of hanging.
- When the link to the service closes, a call still waiting ends with `CIVIL3D.CLOSED` and never runs, so nothing changes the drawing
  once the person has closed it. One that is already running ends.
- `civil3d_query` runs **without a document lock** (a lock taken in the application context is filed as an empty undo step, which made U
  undo nothing). So queries must not create anything, not even temporary objects, nor call `Database.UpdateExt`.
- U typed in a Spanish Civil 3D autocompletes to `UNIR`: use `_U`.

**Startup**
- The *Bienvenido / Welcome* panel and the *DWG association* dialog block the main thread right after launch: anything
  needing it waits until you click into Civil 3D once (or close the panel).
- The plugin is unsigned: Civil 3D asks every time unless you choose **"Cargar siempre"** (your trust decision).

**API details learned while testing the skills**
- `DocumentCollection.ExecuteInCommandContextAsync` returns an awaitable `ExecutionResult` (not `Task`).
- Ambiguous names: write `Autodesk.Civil.DatabaseServices.Surface` / `.Section` / `.Subassembly` (AutoCAD / stock subassembly
  assemblies have classes with the same names; `C3DStockSubassemblies` and `Subassembly.*` are excluded from script references).
- Stock subassemblies in 2027: `LaneSuperelevationAOR`, `ShoulderExtendSubbase`, `BasicSideSlopeCutDitch` (there is no `DaylightBasic`).
- Corridor surfaces need an explicit `TinSurface.Rebuild()` after `Corridor.Rebuild()`, otherwise they stay empty (0 points).
- `TinVolumeSurface` net volume = fill − cut (negative = net cut).
- `CogoPointCollection.ImportPoints` is static; point file formats are localized names (e.g. `PNEZD (delimitado por comas)`).
- Map 3D (`Autodesk.Gis.Map.*`) is referenced but not auto-imported (its `Table`/`Record` clash) — add the `using` in the script.

## Files it writes

Nothing under an ACC (Desktop Connector) folder and nothing next to its DLL or scripts. Screenshots, test results and logs go to
`%TEMP%\Cemengal\Civil3DMCP\`, which deletes files older than 7 days, then the oldest above 50 MB, the first time each process
writes there. The drawing is saved only by `civil3d_save`, in place or to the absolute `.dwg` path you give,
which is refused when its real folder is in ACC. Known limit: a network share whose root is a folder inside ACC is not recognised,
because Windows gives the share's name and not the folder behind it.

## Security

The service lets each person reach only their own Civil 3D, with their CEM role's tools. The local socket listens on 127.0.0.1 only, asks for
a token that changes at each start (`%LOCALAPPDATA%\Cemengal\Civil3DMCP\token`, readable by your Windows user only), and runs a Lector's
commands only, whoever calls it.

An Admin's C# runs with that person's own permissions. `ScriptSandbox` rejects obvious dangerous calls (process start, file/directory
delete, network, registry, P/Invoke, dynamic assembly loading), but it is a text-pattern filter, not a real sandbox.

## License

MIT
