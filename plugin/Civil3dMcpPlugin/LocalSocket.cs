using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Text.Json;

namespace Civil3DMcpPlugin;

/// <summary>
/// The default mode's way in: a TCP listener on 127.0.0.1. One connection is one request: a JSON object, answered with
/// another, and closed. It says nothing about who may call or what may run: CEM_CSharpExtended's CemJsonRpcGate does, in
/// <paramref name="answer"/> (<see cref="PluginRuntime"/>).
/// </summary>
public sealed class LocalSocket(int port, Func<string, CancellationToken, Task<string>> answer)
{
  public const int MaxRequestBytes = 16 * 1024 * 1024;
  private static readonly TimeSpan ReadTimeout = TimeSpan.FromSeconds(30);

  private readonly CancellationTokenSource _stop = new();
  private TcpListener? _listener;

  /// <summary>The port it listens on.</summary>
  public int Port => ((IPEndPoint)_listener!.LocalEndpoint).Port;

  /// <summary>Opens the port; throws a SocketException when another process has it.</summary>
  public void Start()
  {
    // Exclusive: no other socket, this user's included, may share the port while it is ours.
    _listener = new TcpListener(IPAddress.Loopback, port) { ExclusiveAddressUse = true };
    _listener.Start();
    _ = Task.Run(AcceptAsync);
  }

  public void Stop()
  {
    _stop.Cancel();
    _listener?.Stop();
  }

  private async Task AcceptAsync()
  {
    while (!_stop.IsCancellationRequested)
    {
      try
      {
        var client = await _listener!.AcceptTcpClientAsync(_stop.Token);
        _ = Task.Run(() => ServeAsync(client));
      }
      catch (Exception) when (_stop.IsCancellationRequested) { return; }
      catch (SocketException) { } // a client that went before it was accepted
    }
  }

  private async Task ServeAsync(TcpClient client)
  {
    using (client)
    {
      try
      {
        var stream = client.GetStream();
        if (await ReadAsync(stream) is not { } request) return;
        await stream.WriteAsync(Encoding.UTF8.GetBytes(await answer(request, _stop.Token)), _stop.Token);
      }
      catch (Exception ex) when (ex is IOException or OperationCanceledException) { } // the client went, or the socket stopped
    }
  }

  /// <summary>
  /// The request, read until it is one whole JSON value or the client sends no more; null for an empty or an oversized one.
  /// The bytes are decoded together: decoding each chunk alone broke a letter that fell on the edge of two.
  /// </summary>
  private async Task<string?> ReadAsync(NetworkStream stream)
  {
    using var reading = CancellationTokenSource.CreateLinkedTokenSource(_stop.Token);
    reading.CancelAfter(ReadTimeout);
    var buffer = new byte[64 * 1024];
    using var request = new MemoryStream();
    int read;
    while ((read = await stream.ReadAsync(buffer, reading.Token)) > 0)
    {
      request.Write(buffer, 0, read);
      if (request.Length > MaxRequestBytes) return null;
      if (IsWhole(request.GetBuffer().AsSpan(0, (int)request.Length))) break;
    }
    return request.Length == 0 ? null : Encoding.UTF8.GetString(request.GetBuffer(), 0, (int)request.Length);
  }

  private static bool IsWhole(ReadOnlySpan<byte> json)
  {
    var end = json.TrimEnd(" \t\r\n"u8);
    if (end.IsEmpty || end[^1] != '}') return false; // the cheap look, before reading it all again
    try
    {
      var reader = new Utf8JsonReader(end);
      while (reader.Read()) { }
      return true;
    }
    catch (JsonException) { return false; }
  }
}
