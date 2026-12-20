using System.Text.Json.Nodes;

namespace Civil3DMcpPlugin;

/// <summary>Runs a command of either way in, the local socket or the service: each is one method of this switch.</summary>
public static class CommandDispatcher
{
  /// <param name="local">From the local socket, which refuses more (<see cref="ReadOnlyCommands"/>).</param>
  public static Task<object?> DispatchAsync(string method, JsonObject? parameters, bool local)
  {
    if (local) ReadOnlyCommands.Require(method, parameters);
    return method switch
    {
      "executeCode" => ExecuteCodeAsync(parameters),
      "captureView" => ViewCapture.CaptureAsync(
        Params.Text(parameters, "mode") ?? "view",
        Params.Whole(parameters, "width", 1600, 200, 4000),
        Params.Whole(parameters, "height", 1000, 200, 4000),
        Params.Flag(parameters, "zoomExtents"),
        Params.Whole(parameters, "maxSize", 1600, 200, 4000)),
      "saveDrawing" => DrawingFile.SaveAsync(Params.Text(parameters, "path")),
      "getCivil3DHealth" => ReadAsync(DrawingReads.Health),
      "getDrawingInfo" => ReadAsync(DrawingReads.Info),
      "listSurfaces" => ReadAsync(DrawingReads.Surfaces),
      "listAlignments" => ReadAsync(DrawingReads.Alignments),
      "listCorridors" => ReadAsync(DrawingReads.Corridors),
      "listPipeNetworks" => ReadAsync(DrawingReads.PipeNetworks),
      "queryEntities" => ReadAsync(DrawingReads.Entities(parameters)),
      "listStyles" => ReadAsync(DrawingReads.Styles(parameters)),
      _ => throw new JsonRpcDispatchException("CIVIL3D.INVALID_INPUT", $"Unknown method '{method}'."),
    };
  }

  private static Task<object?> ReadAsync(Func<ScriptContext, object> read)
    => CivilExecution.ReadAsync<object?>((doc, civilDoc, db, tr) => read(new ScriptContext(doc, civilDoc, db, tr)));

  /// <summary>Execute C# code via Roslyn in the Civil 3D context.</summary>
  private static Task<object?> ExecuteCodeAsync(JsonObject? parameters)
  {
    var code = Params.RequiredText(parameters, "code");
    return CivilExecution.ExecuteAsync((doc, civilDoc, db, tr) =>
    {
      // Run the Roslyn script synchronously: we are already on the main thread (the MCPEXEC command for a write,
      // the application context for a query). Blocking it is safe only while the script itself never awaits
      // (docs/concepts/known-gaps.md).
      var task = RoslynExecutor.ExecuteAsync(code, new ScriptContext(doc, civilDoc, db, tr));
      task.Wait();

      return task.Result;
    }, write: !Params.Flag(parameters, "readOnly"));
  }
}
