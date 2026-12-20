using CEM_CSharpExtended.Connection.Service;

namespace Civil3DMcpPlugin;

/// <summary>
/// Saves the session C3DMCPSIGNIN was given, or says why it could not be saved: an exception would leave the command, and the
/// person would not read what to do.
/// </summary>
public static class SessionSave
{
  /// <summary>Null once <paramref name="save"/> saved it; if not, what to tell the person, and nothing is to be connected.</summary>
  public static string? Failure(Action save)
  {
    try
    {
      save();
      return null;
    }
    catch (CemSavedSessionInUseException ex)
    {
      return $"Not connected: the saved session of another service could not be deleted ({ex.Path}). Close the program that has it open and try again.";
    }
    catch (Exception ex)
    {
      return $"Not connected: the session could not be saved ({ex.Message}).";
    }
  }
}
