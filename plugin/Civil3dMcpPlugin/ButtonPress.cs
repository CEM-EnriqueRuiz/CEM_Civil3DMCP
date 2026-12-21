namespace Civil3DMcpPlugin;

/// <summary>What the person chose with the local port open and no service.</summary>
public enum ButtonChoice { Dismissed, SignIn, Close }

/// <summary>How a sign-in ended.</summary>
public enum SignInEnd { Cancelled, ReadOnly, NotSaved, Unreachable, Connected }

/// <summary>How a sign-in ended, and what to tell the person.</summary>
public sealed record SignInResult(SignInEnd End, string Message)
{
  /// <summary>Without the service, only the local port is left: a second Civil 3D, whose port is the first one's, has neither.</summary>
  public static string WithoutService(bool socketOpen) => socketOpen
    ? "Sin conexión con el servicio Civil3DMCP: solo lectura, desde este equipo."
    : "Este Civil 3D no está conectado, ni con el servicio Civil3DMCP ni por el puerto local.";
}

/// <summary>What the button needs of Civil 3D: <c>ButtonHost</c>'s in the plugin, a test's own in the tests.</summary>
public interface IButtonHost
{
  /// <summary>Attached to the service, whoever has the local port.</summary>
  bool Connected { get; }

  /// <summary>The local port is this Civil 3D's.</summary>
  bool SocketOpen { get; }

  /// <summary>Opens the local port and says how it went: another Civil 3D may have it, which is no error.</summary>
  string OpenSocket();

  void CloseSocket();

  /// <summary>The link, which signs out, and the local port.</summary>
  void CloseAll();

  /// <param name="withSavedSession">Try the saved session first; false opens the window at once.</param>
  SignInResult SignIn(bool withSavedSession);

  ButtonChoice Choose();

  /// <summary>In a dialog.</summary>
  void Say(string message);

  /// <summary>On the command line, when a dialog cannot be shown.</summary>
  void Notice(string message);

  void Log(string line);
}

/// <summary>
/// What pressing CEM_Civil3DMCP does, as CEM_RevitMCP does in Revit (MCPServiceConnection): connected, it closes everything;
/// with the local port open and no service, usual here since Civil 3D opens it on load, it asks; with nothing open, it opens
/// the port and signs in. C3DMCPSIGNIN goes through here too, so that only one of them asks at a time. It names neither
/// Civil 3D nor a window, so it is tested without them, and it never throws.
/// </summary>
public sealed class ButtonPress(IButtonHost civil3D)
{
  public const string Closed = "Conexión cerrada: la del servicio Civil3DMCP y el puerto local.";

  private bool _running; // the main thread's only

  /// <summary>The button, which answers in a dialog.</summary>
  public void Run() => OneAtATime(Press, Tell);

  /// <summary>C3DMCPSIGNIN, which answers on the command line and leaves the local port as it is.</summary>
  public void SignIn() => OneAtATime(() => civil3D.SignIn(withSavedSession: true).Message, Notice);

  private void OneAtATime(Func<string?> act, Action<string> tell)
  {
    if (_running) return; // a floating ribbon stays enabled under the dialogs
    _running = true;
    try
    {
      string? said;
      try { said = act(); }
      catch (Exception ex)
      {
        civil3D.Log($"The button or C3DMCPSIGNIN failed: {ex}");
        said = $"{RibbonPlace.ButtonName} ha fallado: {ex.Message}";
      }
      if (said != null) tell(said);
    }
    finally { _running = false; }
  }

  /// <summary>What to tell the person; null when they changed nothing.</summary>
  private string? Press()
  {
    if (civil3D.Connected) return Close();
    if (civil3D.SocketOpen)
      return civil3D.Choose() switch
      {
        // The window at once: a saved session whose service does not answer would hide the choice of service.
        ButtonChoice.SignIn => Words(civil3D.SignIn(withSavedSession: false)),
        ButtonChoice.Close => Close(),
        _ => null,
      };

    var opening = civil3D.OpenSocket();
    var opened = civil3D.SocketOpen;
    var result = civil3D.SignIn(withSavedSession: true);
    // As it was before the press. A port another Civil 3D has is not this one's to close.
    if (opened && result.End is SignInEnd.Cancelled or SignInEnd.NotSaved) civil3D.CloseSocket();
    var words = Words(result);
    return words == null || opened ? words : $"{words}\n\n{opening}";
  }

  private static string? Words(SignInResult result) => result.End == SignInEnd.Cancelled ? null : result.Message;

  private string Close()
  {
    civil3D.CloseAll();
    return Closed;
  }

  private void Tell(string message)
  {
    try { civil3D.Say(message); }
    catch (Exception ex)
    {
      civil3D.Log($"The dialog failed: {ex}");
      Notice(message);
    }
  }

  private void Notice(string message)
  {
    try { civil3D.Notice(message); }
    catch (Exception ex) { civil3D.Log($"The command line failed: {ex}"); }
  }
}
