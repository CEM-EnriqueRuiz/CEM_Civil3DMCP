using Autodesk.AutoCAD.ApplicationServices;
using App = Autodesk.AutoCAD.ApplicationServices.Application;

namespace Civil3DMcpPlugin;

/// <summary>Saves the active drawing (Save, or Save As when a path is given).</summary>
public static class DrawingFile
{
  public static Task<object?> SaveAsync(string? path, CancellationToken closed)
  {
    return CivilExecution.RunOnMainThreadAsync<object?>(() =>
    {
      var doc = App.DocumentManager.MdiActiveDocument
        ?? throw new JsonRpcDispatchException("CIVIL3D.NO_DRAWING", "No active drawing is open in Civil 3D.");
      dynamic acDoc = doc.GetAcadDocument();   // 2027: extension method (DocumentExtension)
      bool named = ((string)acDoc.FullName).Length > 0;

      if (string.IsNullOrWhiteSpace(path))
      {
        if (!named)
          throw new JsonRpcDispatchException("CIVIL3D.INVALID_INPUT",
            $"'{doc.Name}' has never been saved; pass a full path ending in .dwg.");
        acDoc.Save();
      }
      else
      {
        acDoc.SaveAs(SavePath.Validate(path));
        ServiceLink.Label((string)acDoc.Name);
      }

      return Task.FromResult<object?>(new
      {
        saved = true,
        name = (string)acDoc.Name,
        fullName = (string)acDoc.FullName,
      });
    }, closed);
  }
}
