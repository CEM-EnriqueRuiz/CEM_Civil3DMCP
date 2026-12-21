using Autodesk.AutoCAD.Runtime;
using App = Autodesk.AutoCAD.ApplicationServices.Application;

[assembly: ExtensionApplication(typeof(Civil3DMcpPlugin.PluginEntry))]
[assembly: CommandClass(typeof(Civil3DMcpPlugin.PluginEntry))]
[assembly: System.Runtime.Versioning.SupportedOSPlatform("windows")] // the project writes no assembly info

namespace Civil3DMcpPlugin;

/// <summary>
/// Entry point for the Civil 3D MCP plugin, loaded when Civil 3D starts from the per-user autoload bundle
/// CEM_Civil3DMCP.bundle (docs/decisions/0004). It opens the local socket, and the service link only with a session the
/// person already saved: nothing privileged starts by itself, and only the ribbon's button (<see cref="RibbonHost"/>) and
/// C3DMCPSIGNIN ask anybody to sign in.
/// </summary>
public sealed class PluginEntry : IExtensionApplication
{
  public void Initialize()
  {
    // Initialize runs on the AutoCAD main thread: remember it so requests
    // (which arrive on thread-pool threads) can be marshalled back to it.
    CivilExecution.CaptureMainThread();
    try
    {
      var documents = App.DocumentManager;
      documents.DocumentActivated += (_, e) => { ServiceLink.Label(e.Document?.Name); Notices.Flush(); };
      documents.DocumentDestroyed += (_, _) => ServiceLink.Label(documents.MdiActiveDocument?.Name);
      ServiceLink.Label(documents.MdiActiveDocument?.Name);
      Notices.Say(PluginRuntime.StartSocket());
      _ = Task.Run(async () =>
      {
        try { await ServiceLink.JoinAsync(); }
        catch (System.Exception ex) { Notices.Post($"Civil3D MCP: no se pudo iniciar la conexión con el servicio ({ex.Message})."); }
      });
    }
    catch (System.Exception ex)
    {
      Notices.Say($"Civil3D MCP: no se pudo iniciar el complemento ({ex.Message}).");
    }
    RibbonHost.Guarded(RibbonHost.Start); // on its own: without its button the plugin still works
  }

  public void Terminate() => StopAll();

  /// <summary>Internal: executes one queued civil3d_execute write as one undoable command.</summary>
  [CommandMethod("MCPEXEC", CommandFlags.Modal | CommandFlags.NoHistory | CommandFlags.NoMultiple)]
  public void McpExecCommand() => CivilExecution.RunNextWrite();

  /// <summary>Sign in with a CEM account and join the Civil3DMCP service.</summary>
  [CommandMethod("C3DMCPSIGNIN", CommandFlags.Session)]
  public void SignInCommand() => ButtonHost.Press.SignIn();

  /// <summary>Open the local socket again.</summary>
  [CommandMethod("C3DMCPSTART")]
  public void StartCommand()
  {
    CivilExecution.CaptureMainThread();
    Notices.Say(PluginRuntime.StartSocket());
  }

  /// <summary>Close both ways in, which signs out of the service.</summary>
  [CommandMethod("C3DMCPSTOP")]
  public void StopCommand()
  {
    StopAll();
    Notices.Say($"Civil3D MCP: {ButtonPress.Closed}");
  }

  [CommandMethod("C3DMCPSTATUS")]
  public void StatusCommand() => Notices.Say(PluginRuntime.Status);

  /// <summary>The service link, which signs out, and the local socket.</summary>
  internal static void StopAll()
  {
    ServiceLink.Stop();
    PluginRuntime.StopSocket();
  }
}
