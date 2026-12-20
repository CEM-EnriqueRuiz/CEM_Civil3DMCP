using App = Autodesk.AutoCAD.ApplicationServices.Application;

namespace Civil3DMcpPlugin;

/// <summary>What the plugin says on the command line. Civil 3D loads it before any drawing is open, so a notice waits for the first one.</summary>
public static class Notices
{
  private static readonly Queue<string> Waiting = new(); // the main thread's only

  /// <summary>From any thread.</summary>
  public static void Post(string message) => CivilExecution.Post(() => Say(message));

  /// <summary>On the main thread.</summary>
  public static void Say(string message)
  {
    Waiting.Enqueue(message);
    Flush();
  }

  public static void Flush()
  {
    if (App.DocumentManager.MdiActiveDocument?.Editor is not { } editor) return;
    while (Waiting.TryDequeue(out var message)) editor.WriteMessage($"\n{message}\n");
  }
}
