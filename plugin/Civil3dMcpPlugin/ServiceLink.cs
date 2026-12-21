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

  private const string SignInHint = $"Para usar este Civil 3D con el servicio Civil3DMCP, pulse {RibbonPlace.WhereToPress} e inicie sesión, o ejecute C3DMCPSIGNIN.";
  private static readonly CemServiceFiles Files = new(App);

  // One session for the whole process, and one call at a time, since one call is one undo step.
  private static readonly CemServiceLink Link = new(App, new CemServiceSession(), Files,
    new CemServiceLinkOptions((request, closed) => PluginRuntime.RunAsync(request, local: false, closed)) { ConcurrentCalls = 1, Log = PluginRuntime.Log });

  static ServiceLink()
  {
    // Raised on a thread of its own: the notice goes to the main one.
    Link.Ended += because =>
    {
      if (Because(because) is { } why) Notices.Post($"Civil3D MCP: {why} {SignInHint}");
    };
  }

  public static bool IsRunning => Link.IsRunning;

  public static string State => Link.IsRunning ? $"conectado, {Link.Description}" : "no conectado";

  /// <summary>Why its last start did not connect, which is newer, or else why the link ended by itself; null when neither.</summary>
  public static string? NotConnectedBecause => Link.Detail is { } detail ? $"El último intento no conectó ({detail})." : Because(Link.EndedBecause);

  /// <summary>On load: joins with the session the person already saved (another Civil 3D is open), or says how to sign in.</summary>
  public static async Task JoinAsync()
  {
    var signIn = Files.ReadSignIn();
    if (signIn == null)
      Notices.Post($"Civil3D MCP: {SignInHint}");
    else if (await Link.StartAsync(signIn) == CemServiceLinkOutcome.Connected)
      Notices.Post($"Civil3D MCP: {CemConnectedAccount.Message(App, signIn.Service.ServiceUrl(App), null, Link.Description)}");
    else
      Notices.Post($"Civil3D MCP: no conectado con el servicio Civil3DMCP ({Link.Detail}). {SignInHint}");
  }

  /// <summary>The button and C3DMCPSIGNIN, on the main thread: joins with the saved session, or asks the person.</summary>
  /// <param name="window">What the sign-in window opens over.</param>
  /// <param name="withSavedSession">False goes straight to the window, where the service can be changed.</param>
  public static SignInResult SignIn(IntPtr window, bool withSavedSession)
  {
    if (Link.IsRunning)
      return new(SignInEnd.Connected, $"Ya está conectado con el servicio Civil3DMCP: {Link.Description}. Para iniciar sesión con otra cuenta, cierre antes la conexión: pulse {RibbonPlace.WhereToPress} o ejecute C3DMCPSTOP.");

    var signIn = withSavedSession ? Files.ReadSignIn() : null;
    CemConnectedAccount? account = null;
    var connected = signIn != null && Start(signIn) == CemServiceLinkOutcome.Connected;
    while (!connected)
    {
      var login = CemServiceLoginDialog.Ask(window, App, Files.ReadChoice(), NotConnectedBecause);
      if (login.Answer != CemServiceLoginAnswer.SignedIn)
        return new(login.Answer == CemServiceLoginAnswer.Cancel ? SignInEnd.Cancelled : SignInEnd.ReadOnly, SignInResult.WithoutService(PluginRuntime.SocketIsOpen));
      signIn = login.SignIn!;
      account = login.Account;
      if (SessionSave.Failure(() => Files.SaveSignIn(login.SignIn!)) is { } notSaved) return new(SignInEnd.NotSaved, notSaved);
      var outcome = Start(signIn);
      if (outcome == CemServiceLinkOutcome.Unreachable)
        return new(SignInEnd.Unreachable, $"No conectado: el servicio Civil3DMCP de {signIn.Service.ServiceUrl(App)} no responde ({Link.Detail}). Para iniciar sesión de nuevo o elegir otro servicio, pulse {RibbonPlace.WhereToPress}.");
      connected = outcome == CemServiceLinkOutcome.Connected;
    }
    return new(SignInEnd.Connected, CemConnectedAccount.Message(App, signIn!.Service.ServiceUrl(App), account, Link.Description));
  }

  /// <summary>Ends the link and deletes its saved session: the person signs in once per start of Civil 3D.</summary>
  public static void Stop() => Link.Dispose();

  /// <summary>The active drawing is the session's label; its name only, never its folder.</summary>
  public static void Label(string? drawing) => _ = Link.SetDocumentAsync(Path.GetFileName(drawing));

  private static string? Because(CemServiceLinkEnd? end) => end switch
  {
    CemServiceLinkEnd.SessionExpired => "La sesión de CEM ha caducado.",
    CemServiceLinkEnd.Replaced => "Otra conexión más nueva ocupó el lugar de este Civil 3D.",
    _ => null,
  };

  private static CemServiceLinkOutcome Start(CemServiceSignIn signIn) => Link.StartAsync(signIn).GetAwaiter().GetResult();
}
