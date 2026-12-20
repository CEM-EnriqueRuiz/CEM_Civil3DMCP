using System.Text.Json.Nodes;

namespace Civil3DMcpPlugin;

/// <summary>
/// A command's parameters. The server checks them against the tool's schema; a program that calls the local socket itself
/// does not, so what could hurt Civil 3D (sizes, limits) is bounded here too.
/// </summary>
public static class Params
{
  public static string? Text(JsonObject? parameters, string name, int maxLength = int.MaxValue)
  {
    var text = parameters?[name]?.GetValue<string>();
    return text == null || text.Length <= maxLength ? text : throw Invalid($"Parameter '{name}' is longer than {maxLength} characters.");
  }

  public static string RequiredText(JsonObject? parameters, string name)
  {
    var text = Text(parameters, name) ?? throw Invalid($"Missing required parameter '{name}'.");
    return string.IsNullOrWhiteSpace(text) ? throw Invalid($"Parameter '{name}' must be a non-empty string.") : text;
  }

  public static bool Flag(JsonObject? parameters, string name) => parameters?[name]?.GetValue<bool>() ?? false;

  public static int Whole(JsonObject? parameters, string name, int otherwise, int from, int to)
  {
    var value = parameters?[name]?.GetValue<int>() ?? otherwise;
    return value >= from && value <= to ? value : throw Invalid($"Parameter '{name}' must be from {from} to {to}.");
  }

  public static double[]? Numbers(JsonObject? parameters, string name, int count)
  {
    var numbers = parameters?[name]?.AsArray().Select(n => n!.GetValue<double>()).ToArray();
    return numbers == null || numbers.Length == count ? numbers : throw Invalid($"Parameter '{name}' must have {count} numbers.");
  }

  private static JsonRpcDispatchException Invalid(string message) => new("CIVIL3D.INVALID_INPUT", message);
}
