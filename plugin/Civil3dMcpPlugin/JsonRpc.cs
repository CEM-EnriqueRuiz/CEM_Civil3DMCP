using System.Text.Json;
using System.Text.Json.Nodes;

namespace Civil3DMcpPlugin;

/// <summary>
/// The JSON-RPC answer to one request: the command's result, or its error with one of this plugin's codes. The request has
/// already passed CEM_CSharpExtended's CemJsonRpcGate, which checked its envelope and wrote it again.
/// </summary>
public static class JsonRpc
{
  private static readonly JsonSerializerOptions Options = new() { PropertyNamingPolicy = JsonNamingPolicy.CamelCase };

  public static async Task<string> AnswerAsync(string request, Func<string, JsonObject?, Task<object?>> run)
  {
    var envelope = JsonNode.Parse(request)!.AsObject();
    var answer = new JsonObject { ["jsonrpc"] = "2.0", ["id"] = envelope["id"]?.DeepClone() };
    try
    {
      var result = await run(envelope["method"]!.GetValue<string>(), envelope["params"] as JsonObject);
      answer["result"] = result == null ? null : JsonSerializer.SerializeToNode(result, Options);
    }
    catch (Exception ex)
    {
      var code = (ex as JsonRpcDispatchException)?.Code ?? "CIVIL3D.TRANSACTION_FAILED";
      answer["error"] = new JsonObject { ["code"] = code, ["message"] = ex.Message };
    }
    return answer.ToJsonString(Options);
  }
}
