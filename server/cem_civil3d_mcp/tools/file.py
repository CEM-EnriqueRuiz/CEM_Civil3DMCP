"""civil3d_save: the drawing on disk, in place or where the user asked (SavePath.cs: an absolute .dwg path, its folder
there, and never a Save As under ACC)."""

from .base import Civil3dTool, Schema

SAVE = Civil3dTool(
    name="civil3d_save",
    role="editor",
    description=(
        "Save the active Civil 3D drawing to disk. civil3d_execute changes live only in memory until "
        "saved. Without 'path' it saves in place (fails for a never-saved drawing such as Drawing1.dwg). "
        "With 'path' it does Save As to that .dwg (the drawing then continues under the new name); the "
        "path must be absolute and its folder must exist. Only save when the user asked to, and only "
        "where the user asked, or confirm first — saving overwrites the file."
    ),
    input_schema=Schema.of({
        "path": {"type": "string", "description": (
            "Absolute path ending in .dwg for Save As (e.g. C:\\Projects\\copy.dwg). Omit to save in place."
        )},
    }),
    command="saveDrawing",
    failure="Save failed",
)
