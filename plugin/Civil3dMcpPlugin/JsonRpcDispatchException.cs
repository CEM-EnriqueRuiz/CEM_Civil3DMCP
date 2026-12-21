namespace Civil3DMcpPlugin;

/// <summary>
/// Exception type for JSON-RPC dispatch errors, carrying an error code.
/// </summary>
public sealed class JsonRpcDispatchException : Exception
{
  public JsonRpcDispatchException(string code, string message) : base(message)
  {
    Code = code;
  }

  public string Code { get; }

  /// <summary>For a call that had not started when the link that brought it closed.</summary>
  public static JsonRpcDispatchException LinkClosed() => new("CIVIL3D.CLOSED",
    "The link to the Civil3DMCP service was closed before Civil 3D ran this call: it was not run, and the drawing did not change.");
}
