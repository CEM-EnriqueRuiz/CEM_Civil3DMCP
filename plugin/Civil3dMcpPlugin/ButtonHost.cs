using Autodesk.Windows;
using App = Autodesk.AutoCAD.ApplicationServices.Application;
using TaskDialog = Autodesk.Windows.TaskDialog;
using TaskDialogButton = Autodesk.Windows.TaskDialogButton;

namespace Civil3DMcpPlugin;

/// <summary>This Civil 3D as <see cref="ButtonPress"/> sees it: its two ways in, and its dialogs, which are Autodesk's as in Revit.</summary>
public sealed class ButtonHost : IButtonHost
{
  private const int SignInId = 101, CloseId = 102; // clear of the common buttons' ids

  /// <summary>The one the button and C3DMCPSIGNIN share, so that only one of them asks at a time.</summary>
  public static readonly ButtonPress Press = new(new ButtonHost());

  public bool Connected => ServiceLink.IsRunning;

  public bool SocketOpen => PluginRuntime.SocketIsOpen;

  public string OpenSocket() => PluginRuntime.StartSocket();

  public void CloseSocket() => PluginRuntime.StopSocket();

  public void CloseAll() => PluginEntry.StopAll();

  public SignInResult SignIn(bool withSavedSession) => ServiceLink.SignIn(App.MainWindow.Handle, withSavedSession);

  public ButtonChoice Choose()
  {
    var dialog = Dialog($"{RibbonPlace.ButtonName} está abierto en solo lectura",
      $"Este Civil 3D no está conectado con el servicio Civil3DMCP. {ServiceLink.NotConnectedBecause}".TrimEnd());
    dialog.UseCommandLinks = true;
    dialog.Buttons.Add(new TaskDialogButton(SignInId, "Iniciar sesión"));
    dialog.Buttons.Add(new TaskDialogButton(CloseId, "Cerrar la conexión"));
    return dialog.Show(App.MainWindow.Handle) switch
    {
      SignInId => ButtonChoice.SignIn,
      CloseId => ButtonChoice.Close,
      _ => ButtonChoice.Dismissed,
    };
  }

  public void Say(string message) => Dialog("", message).Show(App.MainWindow.Handle);

  public void Notice(string message) => Notices.Say($"Civil3D MCP: {message}");

  public void Log(string line) => PluginRuntime.Log(line);

  private static TaskDialog Dialog(string instruction, string content) => new()
  {
    WindowTitle = RibbonPlace.ButtonName,
    MainInstruction = instruction,
    ContentText = content,
    CommonButtons = TaskDialogCommonButtons.Close,
    AllowDialogCancellation = true,
  };
}
