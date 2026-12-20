using Civil3DMcpPlugin;
using Xunit;

namespace Civil3dMcpPlugin.Tests;

/// <summary>
/// civil3d_save's Save As path: the drawing is saved only where the user asked (docs/decisions/0005). A relative path
/// would resolve against acad.exe's working folder, a place nobody chose, so only an absolute .dwg path in an existing
/// folder is accepted. And never under ACC (ACCDocs), which every colleague receives: the folder's real place counts.
/// The junction, the subst drive and the folders are made here, in the test's own temporary folder.
/// </summary>
public sealed class SavePathTests : IDisposable
{
  private readonly string _folder = Directory.CreateTempSubdirectory("c3d-savepath-").FullName;

  public void Dispose()
  {
    var link = Path.Combine(_folder, "link");
    if (Directory.Exists(link)) Directory.Delete(link); // the junction, not what it points to
    Directory.Delete(_folder, recursive: true);
  }

  [Fact]
  public void An_absolute_dwg_path_in_an_existing_folder_is_accepted()
  {
    var path = Path.Combine(_folder, "copy.dwg");
    Assert.Equal(path, SavePath.Validate(path));
  }

  [Fact]
  public void The_accepted_path_is_normalised()
  {
    var path = Path.Combine(_folder, "sub", "..", "copy.DWG");
    Assert.Equal(Path.Combine(_folder, "copy.DWG"), SavePath.Validate(path));
  }

  [Fact]
  public void A_relative_path_is_refused_even_when_its_folder_exists_under_the_working_folder()
  {
    var previous = Environment.CurrentDirectory;
    Directory.CreateDirectory(Path.Combine(_folder, "sub"));
    Environment.CurrentDirectory = _folder;
    try
    {
      Refused(Path.Combine("sub", "copy.dwg"), "absolute");
      Refused("copy.dwg", "absolute");
    }
    finally
    {
      Environment.CurrentDirectory = previous;
    }
  }

  [Fact]
  public void A_drive_relative_path_is_refused()
    => Refused(Path.GetPathRoot(_folder)!.TrimEnd('\\', '/') + "copy.dwg", "absolute");

  [Fact]
  public void A_path_that_is_not_a_dwg_is_refused()
    => Refused(Path.Combine(_folder, "copy.dxf"), ".dwg");

  [Fact]
  public void A_missing_folder_is_refused()
    => Refused(Path.Combine(_folder, "missing", "copy.dwg"), "does not exist");

  [Fact]
  public void An_empty_path_is_refused()
    => Refused("  ", ".dwg");

  [Theory]
  [InlineData("ACCDocs")]
  [InlineData("accdocs")]
  public void A_folder_under_ACC_is_refused_in_any_case(string acc)
  {
    var folder = Directory.CreateDirectory(Path.Combine(_folder, acc, "Cemengal", "Project Files")).FullName;
    Refused(Path.Combine(folder, "copy.dwg"), "ACC");
    Refused(Path.Combine(_folder, acc, "copy.dwg"), "ACC");
  }

  [Fact]
  public void A_folder_whose_name_only_contains_it_is_accepted()
  {
    var path = Path.Combine(Directory.CreateDirectory(Path.Combine(_folder, "ACCDocs-notes")).FullName, "copy.dwg");
    Assert.Equal(path, SavePath.Validate(path));
  }

  [Fact]
  public void A_junction_into_ACC_is_refused_and_one_elsewhere_accepted()
  {
    var acc = Directory.CreateDirectory(Path.Combine(_folder, "ACCDocs", "Project")).FullName;
    var link = Path.Combine(_folder, "link");
    Cmd($"mklink /J \"{link}\" \"{acc}\"");
    Refused(Path.Combine(link, "copy.dwg"), "ACC");

    Directory.Delete(link);
    Cmd($"mklink /J \"{link}\" \"{Directory.CreateDirectory(Path.Combine(_folder, "plain")).FullName}\"");
    Assert.Equal(Path.Combine(link, "copy.dwg"), SavePath.Validate(Path.Combine(link, "copy.dwg")));
  }

  [Fact]
  public void A_junction_to_a_folder_that_is_gone_is_refused()
  {
    var gone = Directory.CreateDirectory(Path.Combine(_folder, "gone")).FullName;
    Cmd($"mklink /J \"{Path.Combine(_folder, "link")}\" \"{gone}\"");
    Directory.Delete(gone);
    Assert.Throws<JsonRpcDispatchException>(() => SavePath.Validate(Path.Combine(_folder, "link", "copy.dwg")));
  }

  [Fact]
  public void A_subst_drive_into_ACC_is_refused()
  {
    var acc = Directory.CreateDirectory(Path.Combine(_folder, "ACCDocs")).FullName;
    var used = DriveInfo.GetDrives().Select(d => d.Name[0]).ToHashSet();
    var drive = "QRTUWXY".First(letter => !used.Contains(letter)) + ":";
    Cmd($"subst {drive} \"{acc}\"");
    try { Refused(drive + "\\copy.dwg", "ACC"); }
    finally { Cmd($"subst {drive} /d"); }
  }

  private static void Cmd(string command)
  {
    using var process = System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo("cmd.exe", $"/d /s /c \"{command}\"")
    {
      RedirectStandardOutput = true, RedirectStandardError = true, CreateNoWindow = true,
    })!;
    var said = process.StandardOutput.ReadToEnd() + process.StandardError.ReadToEnd();
    process.WaitForExit();
    Assert.True(process.ExitCode == 0, $"{command}: {said}");
  }

  private static void Refused(string path, string because)
  {
    var ex = Assert.Throws<JsonRpcDispatchException>(() => SavePath.Validate(path));
    Assert.Equal("CIVIL3D.INVALID_INPUT", ex.Code);
    Assert.Contains(because, ex.Message);
  }
}
