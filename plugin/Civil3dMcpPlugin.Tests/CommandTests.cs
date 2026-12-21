using System.Diagnostics;
using System.Text.Json.Nodes;
using Civil3DMcpPlugin;
using Xunit;

namespace Civil3dMcpPlugin.Tests;

/// <summary>What a command takes and gives: its answer, its parameters, its name filter, and what the local socket refuses.</summary>
public class CommandTests
{
  private static Task<string> Ask(Func<string, JsonObject?, Task<object?>> run, string request = """{"jsonrpc":"2.0","method":"m","params":{"a":1},"id":"7"}""")
    => JsonRpc.AnswerAsync(request, run);

  [Fact]
  public async Task The_answer_carries_the_id_and_the_result_in_camel_case()
  {
    var answer = await Ask((method, p) => Task.FromResult<object?>(new { Name = method, startStation = p!["a"]!.GetValue<int>() }));
    Assert.Equal("""{"jsonrpc":"2.0","id":"7","result":{"name":"m","startStation":1}}""", answer);
  }

  [Fact]
  public async Task Nothing_is_a_null_result_and_a_collection_name_keeps_its_case()
  {
    Assert.Equal("""{"jsonrpc":"2.0","id":7,"result":null}""", await Ask((_, _) => Task.FromResult<object?>(null), """{"method":"m","id":7}"""));
    var styles = new SortedDictionary<string, object> { ["SurfaceStyles"] = new List<string> { "Standard" } };
    Assert.Contains("\"SurfaceStyles\"", await Ask((_, _) => Task.FromResult<object?>(styles)));
  }

  [Fact]
  public async Task A_failure_is_an_error_with_its_code_or_the_general_one()
  {
    Assert.Equal("""{"jsonrpc":"2.0","id":"7","error":{"code":"CIVIL3D.BUSY","message":"busy"}}""",
      await Ask((_, _) => throw new JsonRpcDispatchException("CIVIL3D.BUSY", "busy")));
    Assert.Contains("\"code\":\"CIVIL3D.TRANSACTION_FAILED\",\"message\":\"boom\"", await Ask((_, _) => Task.FromException<object?>(new Exception("boom"))));
    Assert.Contains("CIVIL3D.TRANSACTION_FAILED", await Ask((_, _) => Task.FromResult<object?>(double.NaN))); // not JSON
  }

  private static JsonObject P(string json) => JsonNode.Parse(json)!.AsObject();

  [Fact]
  public void Parameters_are_read_or_take_their_default()
  {
    var p = P("""{"t":"x","b":true,"n":5,"w":[0,0.5,10,20]}""");
    Assert.Equal("x", Params.Text(p, "t"));
    Assert.Null(Params.Text(p, "missing"));
    Assert.True(Params.Flag(p, "b"));
    Assert.False(Params.Flag(null, "b"));
    Assert.Equal(5, Params.Whole(p, "n", 1, 1, 10));
    Assert.Equal(300, Params.Whole(p, "missing", 300, 1, 1000));
    Assert.Equal([0, 0.5, 10, 20], Params.Numbers(p, "w", 4)!);
    Assert.Null(Params.Numbers(p, "missing", 4));
  }

  [Fact]
  public void What_could_hurt_Civil_3D_is_refused_here_too()
  {
    Refused(() => Params.Whole(P("""{"width":100000}"""), "width", 1600, 200, 4000), "'width' must be from 200 to 4000");
    Refused(() => Params.Whole(P("""{"limit":0}"""), "limit", 300, 1, 1000), "'limit' must be from 1 to 1000");
    Refused(() => Params.Text(P("""{"filter":"abc"}"""), "filter", 2), "longer than 2");
    Refused(() => Params.Numbers(P("""{"window":[1,2]}"""), "window", 4), "must have 4 numbers");
    Refused(() => Params.RequiredText(P("{}"), "code"), "Missing required parameter 'code'.");
    Refused(() => Params.RequiredText(P("""{"code":" "}"""), "code"), "must be a non-empty string");
  }

  [Theory]
  [InlineData("C-ROAD*", "c-road-text", true)]
  [InlineData("C-ROAD*", "X-C-ROAD", false)]
  [InlineData("?", "0", true)]
  [InlineData("?", "00", false)]
  [InlineData("A.B(1)", "a.b(1)", true)]
  [InlineData("A.B", "AxB", false)]
  public void A_name_filter_matches_the_whole_name_with_wildcards(string filter, string name, bool matches)
    => Assert.Equal(matches, Wildcards.Of(filter)!.IsMatch(name));

  [Fact]
  public void A_name_filter_is_optional_and_never_holds_the_main_thread()
  {
    Assert.Null(Wildcards.Of(null));
    Assert.Null(Wildcards.Of(""));
    var watch = Stopwatch.StartNew();
    Assert.DoesNotMatch(Wildcards.Of(string.Concat(Enumerable.Repeat("*a", 100)) + "b")!, new string('a', 255));
    Assert.True(watch.Elapsed < TimeSpan.FromSeconds(5), $"{watch.Elapsed}");
  }

  [Fact]
  public void The_local_socket_has_no_command_that_writes_or_runs_code()
  {
    Assert.Equal(9, ReadOnlyCommands.All.Length);
    Assert.DoesNotContain("executeCode", ReadOnlyCommands.All);
    Assert.DoesNotContain("saveDrawing", ReadOnlyCommands.All);
  }

  [Fact]
  public void The_local_socket_takes_a_screenshot_but_does_not_move_the_view()
  {
    ReadOnlyCommands.Require("captureView", P("""{"mode":"view","zoomExtents":false}"""));
    ReadOnlyCommands.Require("captureView", null);
    var refused = Assert.Throws<JsonRpcDispatchException>(() => ReadOnlyCommands.Require("captureView", P("""{"zoomExtents":true}""")));
    Assert.Contains("press CEM_Civil3DMCP (Cemengal tab, panel CEM_AI)", refused.Message);
    Assert.ThrowsAny<Exception>(() => ReadOnlyCommands.Require("captureView", P("""{"zoomExtents":1}""")));
  }

  private static void Refused(Action read, string because)
  {
    var ex = Assert.Throws<JsonRpcDispatchException>(read);
    Assert.Equal("CIVIL3D.INVALID_INPUT", ex.Code);
    Assert.Contains(because, ex.Message);
  }
}
