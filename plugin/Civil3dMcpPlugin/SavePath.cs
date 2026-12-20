using System.ComponentModel;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;

namespace Civil3DMcpPlugin;

/// <summary>
/// Checks the Save As path civil3d_save was given: the drawing is saved only where the user asked
/// (docs/decisions/0005-save-only-where-the-user-asked.md). A relative or drive-relative path would resolve against
/// acad.exe's working folder, a place nobody chose, so only an absolute .dwg path in an existing folder is accepted. And
/// never under ACC, which Desktop Connector sends to every colleague: the real folder counts, behind a junction, a
/// <c>subst</c> drive or a mapped one, and one that cannot be resolved is refused. Known limit: a network share whose root is a
/// folder inside ACC is not recognised, nor a drive mapped to it, because Windows gives the share's name and not the folder
/// behind it.
/// </summary>
public static class SavePath
{
  /// <summary>The folder Desktop Connector syncs ACC into, wherever it is.</summary>
  private const string AccFolder = "ACCDocs";

  /// <summary>The normalised full path, or a CIVIL3D.INVALID_INPUT error saying why it is refused.</summary>
  public static string Validate(string path)
  {
    path = path?.Trim() ?? "";
    if (!path.EndsWith(".dwg", StringComparison.OrdinalIgnoreCase)) throw Refused("Path must end with .dwg");
    if (!Path.IsPathFullyQualified(path))
      throw Refused($"Path must be absolute (a drive or UNC path, e.g. C:\\Projects\\copy.dwg): {path}");
    var full = Path.GetFullPath(path);
    var dir = Path.GetDirectoryName(full);
    if (string.IsNullOrEmpty(dir) || !Directory.Exists(dir)) throw Refused($"Folder does not exist: {dir}");
    RefuseAcc(dir);
    if (File.Exists(full)) RefuseAcc(full); // a link to a drawing that is there
    return full;
  }

  private static void RefuseAcc(string path)
  {
    string real;
    try { real = RealPath(path); }
    catch (Win32Exception ex) { throw Refused($"The real location of {path} cannot be checked: {ex.Message}"); }
    if (real.Split('\\').Contains(AccFolder, StringComparer.OrdinalIgnoreCase))
      throw Refused($"{path} is in ACC (Autodesk Desktop Connector), which is synced to every colleague: save outside it and publish it yourself.");
  }

  private static JsonRpcDispatchException Refused(string why) => new("CIVIL3D.INVALID_INPUT", why);

  /// <summary>Where Windows really keeps an existing file or folder: links, <c>subst</c> and mapped drives followed.</summary>
  private static string RealPath(string path)
  {
    using var handle = CreateFile(path, 0, ShareAll, 0, OpenExisting, BackupSemantics, 0);
    if (handle.IsInvalid) throw new Win32Exception();
    var name = new char[32768];
    var length = GetFinalPathNameByHandle(handle, name, name.Length, 0);
    if (length == 0 || length >= name.Length) throw new Win32Exception();
    return new string(name, 0, length);
  }

  private const uint ShareAll = 7, OpenExisting = 3, BackupSemantics = 0x02000000; // the last one opens a folder

  [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true, EntryPoint = "CreateFileW")]
  private static extern SafeFileHandle CreateFile(string name, uint access, uint share, nint security, uint disposition, uint flags, nint template);

  [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true, EntryPoint = "GetFinalPathNameByHandleW")]
  private static extern int GetFinalPathNameByHandle(SafeFileHandle file, [Out] char[] name, int size, uint flags);
}
