using CEM_CSharpExtended.Connection.Service;
using Civil3DMcpPlugin;
using Xunit;

namespace Civil3dMcpPlugin.Tests;

/// <summary>
/// C3DMCPSIGNIN's session that cannot be saved: the person reads why on the command line, and no exception leaves the command
/// (an AutoCAD command that throws shows its own box, or nothing). The sign-in window is never opened here.
/// </summary>
public class SessionSaveTests
{
  public static TheoryData<Exception> Failures => new()
  {
    new IOException("Refusing to use a junction or link: X"),
    new UnauthorizedAccessException("X belongs to another account: delete it, then try again"),
    new InvalidOperationException("anything else"),
  };

  [Theory]
  [MemberData(nameof(Failures), DisableDiscoveryEnumeration = true)]
  public void Whatever_fails_is_said_with_its_reason(Exception failure)
    => Assert.Equal($"No conectado: no se pudo guardar la sesión ({failure.Message}).", SessionSave.Failure(() => throw failure));

  [Fact]
  public void A_session_another_program_holds_says_which_file_and_what_to_do()
    => Assert.Equal(@"No conectado: no se pudo borrar la sesión guardada de otro servicio (C:\x\session-token). Cierre el programa que la tiene abierta e inténtelo de nuevo.",
      SessionSave.Failure(() => throw new CemSavedSessionInUseException(@"C:\x\session-token")));

  [Fact]
  public void A_saved_session_has_nothing_to_say()
  {
    var saved = false;
    Assert.Null(SessionSave.Failure(() => saved = true));
    Assert.True(saved);
  }
}
