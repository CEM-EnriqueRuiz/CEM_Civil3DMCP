using System.Text.Json.Nodes;

namespace Civil3DMcpPlugin;

/// <summary>
/// What the local socket runs: a lector's tools. Any program of this Windows user can read its token, so the socket itself
/// refuses the rest, whatever the server shows. Scripts, saving and moving the view go through the Civil3DMCP service, by
/// the signed-in person's CEM role. server/tests/guards/test_plugin_pins.py keeps this list equal to the server's.
/// </summary>
public static class ReadOnlyCommands
{
  public static readonly string[] All =
  [
    "captureView",
    "getCivil3DHealth",
    "getDrawingInfo",
    "listAlignments",
    "listCorridors",
    "listPipeNetworks",
    "listStyles",
    "listSurfaces",
    "queryEntities",
  ];

  public const string Refusal =
    $"The local socket is read-only. In Civil 3D, press {RibbonPlace.Where} and sign in, and use the Civil3DMCP service for anything else.";

  /// <summary>The argument the gate cannot see: a screenshot that moves the user's view first.</summary>
  public static void Require(string method, JsonObject? parameters)
  {
    if (method == "captureView" && Params.Flag(parameters, "zoomExtents"))
      throw new JsonRpcDispatchException("CIVIL3D.NOT_ALLOWED", "zoomExtents moves the view. " + Refusal);
  }
}
