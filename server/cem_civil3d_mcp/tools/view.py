"""civil3d_screenshot: what Civil 3D is showing, as an image. zoomExtents moves the user's view first, so a call with it
is an editor's."""

from typing import Any

from mcp import types

from cem_mcp_service.js_json import JsJson
from cem_mcp_service.roles import ArgumentRole

from .base import Civil3dTool, Schema


class ScreenshotTool(Civil3dTool):
    def role_for(self, arguments: dict) -> ArgumentRole:
        """An editor's for any zoomExtents but false. Closed: it runs before the input is checked, and a name the schema
        does not have (zoomextents) is dropped, never sent."""
        if arguments.get("zoomExtents", False) is not False:
            return ArgumentRole("editor", "zoomExtents")
        return ArgumentRole(self.role)

    def params(self, args: dict) -> dict:
        sizes = {key: args[key] for key in ("width", "height", "maxSize") if key in args}
        return {"mode": args.get("mode", "view"), "zoomExtents": args.get("zoomExtents", False), **sizes}

    def content(self, result: Any) -> list[types.ContentBlock]:
        shown = {key: JsJson.string(result[key]) for key in ("drawing", "mode", "width", "height", "savedTo")}
        return [
            types.ImageContent(type="image", data=result["base64"], mimeType=result.get("mimeType") or "image/png"),
            self.text("Captured {drawing} ({mode}, {width}x{height}). Saved to {savedTo}".format(**shown)),
        ]


SCREENSHOT = ScreenshotTool(
    name="civil3d_screenshot",
    role="lector",
    description=(
        "Capture an image of the active Civil 3D drawing to visually check results (geometry, labels, "
        "styles). Use after civil3d_execute to verify, then fix what looks wrong. mode 'view' (default) "
        "renders the current viewport off-screen and works even if Civil 3D is covered by other windows; "
        "'drawing' grabs the drawing window as displayed; 'window' grabs the whole Civil 3D window incl. "
        "ribbon. Set zoomExtents=true to zoom to everything first (this changes the user's view). To "
        "frame a specific area, first set the view via civil3d_execute (e.g. Editor.SetCurrentView)."
    ),
    input_schema=Schema.of({
        "mode": {"type": "string", "enum": ["view", "drawing", "window"], "description": (
            "Capture mode (default 'view')."
        )},
        "zoomExtents": {"type": "boolean", "description": (
            "Zoom extents before capturing (default false)."
        )},
        "width": {"type": "integer", "minimum": 200, "maximum": 4000, "description": (
            "Render width for 'view' mode (default 1600)."
        )},
        "height": {"type": "integer", "minimum": 200, "maximum": 4000, "description": (
            "Render height for 'view' mode (default 1000)."
        )},
        "maxSize": {"type": "integer", "minimum": 200, "maximum": 4000, "description": (
            "Longest side of the returned image in px (default 1600)."
        )},
    }),
    command="captureView",
    failure="Screenshot failed",
)
