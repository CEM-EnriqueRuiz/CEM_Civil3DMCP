using System.Net.Sockets;
using CEM_CSharpExtended.Connection.Service;
using CEM_CSharpExtended.IO;

namespace Civil3DMcpPlugin;

/// <summary>
/// The two ways into this Civil 3D, and the one dispatch both run through:
/// - the local socket (<see cref="LocalSocket"/>): this Windows user's programs, with the token it issued, a lector's
///   commands only;
/// - the Civil3DMCP service (<see cref="ServiceLink"/>): the person who signed in, by their CEM role, which the service checks.
/// </summary>
public static class PluginRuntime
{
  public const string Version = "2.0.0";

  /// <summary>TCP port: <see cref="PortSetting.Default"/>, or the CIVIL3D_PORT environment variable.</summary>
  public static readonly int Port = PortSetting.Resolve(Environment.GetEnvironmentVariable("CIVIL3D_PORT"));

  /// <summary>The app name of this plugin's folder under %TEMP%\Cemengal (root decision 0031).</summary>
  public const string TempApp = "Civil3DMCP";

  private static readonly CemLocalToken Token = new(new CemProtectedFolder(ServiceLink.App.Folder));
  private static LocalSocket? _socket; // the main thread's only
  private static int _running;

  public static bool SocketIsOpen => _socket != null;

  public static string Status =>
    $"Civil3D MCP {Version}. Puerto local: {(_socket == null ? "cerrado" : $"{Port}, solo lectura")}. Servicio: {ServiceLink.State}. Peticiones en curso: {_running}.";

  /// <summary>Opens the local socket and says how it went: a second Civil 3D finds the port taken, which is no error.</summary>
  public static string StartSocket()
  {
    if (_socket != null) return $"Civil3D MCP: el puerto local {Port} ya está abierto (solo lectura, desde este equipo).";
    var gate = new CemJsonRpcGate((request, _) => RunAsync(request, local: true), Token, ReadOnlyCommands.All, ReadOnlyCommands.Refusal, Log);
    var socket = new LocalSocket(Port, gate.ProcessAsync);
    try { socket.Start(); }
    catch (SocketException)
    {
      return $"Civil3D MCP: el puerto local {Port} lo tiene otro Civil 3D u otro programa; a este Civil 3D solo se llega por el servicio.";
    }
    // Once the port is ours: a Civil 3D that cannot open it must not replace the first one's token. Until then every
    // request is refused.
    try { Token.Issue(); }
    catch (Exception ex)
    {
      socket.Stop();
      return $"Civil3D MCP: el puerto local está cerrado, porque no se pudo escribir su clave en {Token.FilePath} ({ex.Message}).";
    }
    _socket = socket;
    return $"Civil3D MCP: puerto local {Port} abierto (solo lectura, desde este equipo).";
  }

  public static void StopSocket()
  {
    _socket?.Stop();
    _socket = null;
    Token.Revoke();
  }

  /// <summary>One request, already admitted by its way in, and its whole answer.</summary>
  /// <param name="closed">Cancelled when the service's link closes; the local socket, which only reads, has none.</param>
  public static async Task<string> RunAsync(string request, bool local, CancellationToken closed = default)
  {
    Interlocked.Increment(ref _running);
    try { return await JsonRpc.AnswerAsync(request, (method, parameters) => CommandDispatcher.DispatchAsync(method, parameters, local, closed)); }
    finally { Interlocked.Decrement(ref _running); }
  }

  /// <summary>%TEMP%\Cemengal\Civil3DMCP\plugin-yyyyMMdd.log: the link's and the gate's lines, which never hold a token.</summary>
  public static void Log(string line) => CemTempFolder.AppendLog(TempApp, "plugin", $"{DateTime.Now:HH:mm:ss} {line}");
}
