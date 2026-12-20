using System.Text.RegularExpressions;

namespace Civil3DMcpPlugin;

/// <summary>A name filter with * and ?, as skills/cad/query_entities.skill.md reads it, ignoring case.</summary>
public static class Wildcards
{
  /// <summary>Null for no filter. Without backtracking: many * in a row cannot hold Civil 3D's main thread.</summary>
  public static Regex? Of(string? text) => string.IsNullOrEmpty(text)
    ? null
    : new Regex("^" + Regex.Escape(text).Replace("\\*", ".*").Replace("\\?", ".") + "$", RegexOptions.IgnoreCase | RegexOptions.NonBacktracking);
}
