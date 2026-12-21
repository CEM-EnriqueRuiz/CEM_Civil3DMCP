using CEM_CSharpExtended.Connection.Service;

namespace Civil3DMcpPlugin;

/// <summary>
/// Saves the session a sign-in was given, or says why it could not be saved: an exception would leave the C3DMCPSIGNIN
/// command, and the person would not read what to do.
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
      return $"No conectado: no se pudo borrar la sesión guardada de otro servicio ({ex.Path}). Cierre el programa que la tiene abierta e inténtelo de nuevo.";
    }
    catch (Exception ex)
    {
      return $"No conectado: no se pudo guardar la sesión ({ex.Message}).";
    }
  }
}
