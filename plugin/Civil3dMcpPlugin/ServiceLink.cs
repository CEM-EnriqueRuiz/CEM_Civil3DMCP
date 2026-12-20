using CEM_CSharpExtended.Connection.Service;

namespace Civil3DMcpPlugin;

/// <summary>
/// This Civil 3D's link to the Civil3DMCP service: CEM_CSharpExtended's <see cref="CemServiceLink"/> (the outbound
/// WebSocket, its reconnections, the person's session and its files) with what is Civil 3D's own: its names, its dispatch,
/// the active drawing as the session's label, and the words a person reads.
/// </summary>
public static class ServiceLink
{
  /// <summary>The folder, the route and the port are the service profile's (server/cem_civil3d_mcp/profile.py); a test keeps them equal.</summary>
  public static readonly CemServiceApp App = new("Civil3DMCP", "/civil3d", 7447, "Civil3DMCP", "Civil 3D");

  private const string SignInHint = "Run C3DMCPSIGNIN to use this Civil 3D through the Civil3DMCP service.";
  private static readonly CemServiceFiles Files = new(App);

  // One session for the whole process, and one call at a time, since one call is one undo step.
  private static readonly CemServiceLink Link = new(App, new CemServiceSession(), Files,
    new CemServiceLinkOptions((request, _) => PluginRuntime.RunAsync(request, local: false)) { ConcurrentCalls = 1, Log = PluginRuntime.Log });

  static ServiceLink()
  {
    // Raised on a thread of its own: the notice goes to the main one.
    Link.Ended += because =>
    {
      if (because == CemServiceLinkEnd.SessionExpired) Notices.Post($"Civil3D MCP: your CEM session expired. {SignInHint}");
      if (because == CemServiceLinkEnd.Replaced) Notices.Post($"Civil3D MCP: another link took this Civil 3D's session. {SignInHint}");
    };
  }

  public static string State => Link.IsRunning ? $"connected, {Link.Description}" : "not connected";

  /// <summary>On load: joins with the session the person already saved (another Civil 3D is open), or says how to sign in.</summary>
  public static async Task JoinAsync()
  {
    var signIn = Files.ReadSignIn();
    if (signIn == null)
      Notices.Post($"Civil3D MCP: {SignInHint}");
    else if (await Link.StartAsync(signIn) == CemServiceLinkOutcome.Connected)
      Notices.Post($"Civil3D MCP: {CemConnectedAccount.Message(App, signIn.Service.ServiceUrl(App), null, Link.Description)}");
    else
      Notices.Post($"Civil3D MCP: not connected to the Civil3DMCP service ({Link.Detail}). {SignInHint}");
  }

  /// <summary>C3DMCPSIGNIN, on the main thread: joins with the saved session, or asks the person. What to tell them.</summary>
  public static string SignIn(IntPtr window)
  {
    if (Link.IsRunning) return $"Already connected to the Civil3DMCP service: {Link.Description}. C3DMCPSTOP ends it, to sign in with another account.";

    var signIn = Files.ReadSignIn();
    CemConnectedAccount? account = null;
    var connected = signIn != null && Start(signIn) == CemServiceLinkOutcome.Connected;
    while (!connected)
    {
      var login = CemServiceLoginDialog.Ask(window, App, Files.ReadChoice(), Link.Detail);
      if (login.Answer != CemServiceLoginAnswer.SignedIn) return "Not connected to the service: read-only, from this computer.";
      signIn = login.SignIn!;
      account = login.Account;
      if (SessionSave.Failure(() => Files.SaveSignIn(login.SignIn!)) is { } notSaved) return notSaved;
      var outcome = Start(signIn);
      if (outcome == CemServiceLinkOutcome.Unreachable)
        return $"Not connected: the Civil3DMCP service at {signIn.Service.ServiceUrl(App)} does not answer ({Link.Detail}). Try C3DMCPSIGNIN again.";
      connected = outcome == CemServiceLinkOutcome.Connected;
    }
    return CemConnectedAccount.Message(App, signIn!.Service.ServiceUrl(App), account, Link.Description);
  }

  /// <summary>Ends the link and deletes its saved session: the person signs in once per start of Civil 3D.</summary>
  public static void Stop() => Link.Dispose();

  /// <summary>The active drawing is the session's label; its name only, never its folder.</summary>
  public static void Label(string? drawing) => _ = Link.SetDocumentAsync(Path.GetFileName(drawing));

  private static CemServiceLinkOutcome Start(CemServiceSignIn signIn) => Link.StartAsync(signIn).GetAwaiter().GetResult();
}
