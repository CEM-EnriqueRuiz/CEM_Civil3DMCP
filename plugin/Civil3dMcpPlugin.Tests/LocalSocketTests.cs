using System.Net;
using System.Net.Sockets;
using System.Text;
using Civil3DMcpPlugin;
using Xunit;

namespace Civil3dMcpPlugin.Tests;

/// <summary>The local socket's reading and answering, on a free port. Who may call and what runs is the gate's (ReadOnlyCommandsTests).</summary>
public sealed class LocalSocketTests : IDisposable
{
  private readonly List<string> _asked = [];
  private readonly LocalSocket _socket;

  public LocalSocketTests()
  {
    _socket = new LocalSocket(0, (request, _) => { _asked.Add(request); return Task.FromResult("{\"result\":\"ñ€\"}"); });
    _socket.Start();
  }

  public void Dispose() => _socket.Stop();

  [Fact]
  public async Task A_request_is_answered_and_the_connection_closed()
  {
    Assert.Equal("{\"result\":\"ñ€\"}", await SendAsync("{\"method\":\"x\"}"u8.ToArray()));
    Assert.Equal(["{\"method\":\"x\"}"], _asked);
  }

  /// <summary>Each 8 KB chunk was decoded alone, so a letter of two bytes on an edge arrived as two question marks.</summary>
  [Fact]
  public async Task A_letter_cut_between_two_chunks_arrives_whole()
  {
    var request = "{\"code\":\"Vía ñ € 😀 }\"}";
    foreach (var cut in Enumerable.Range(1, Encoding.UTF8.GetByteCount(request) - 1))
    {
      _asked.Clear();
      var bytes = Encoding.UTF8.GetBytes(request);
      await SendAsync(bytes[..cut], bytes[cut..]);
      Assert.Equal([request], _asked);
    }
  }

  [Fact]
  public async Task A_request_of_several_megabytes_arrives_whole()
  {
    var request = "{\"code\":\"" + new string('ñ', 2_000_000) + "\"}";
    await SendAsync(Encoding.UTF8.GetBytes(request));
    Assert.Equal([request], _asked);
  }

  [Fact]
  public async Task A_request_over_the_limit_is_dropped_unread()
  {
    Assert.Equal("", await SendAsync(Encoding.UTF8.GetBytes("{\"code\":\"" + new string('x', LocalSocket.MaxRequestBytes) + "\"}")));
    Assert.Empty(_asked);
  }

  [Fact]
  public async Task An_empty_connection_asks_nothing()
  {
    Assert.Equal("", await SendAsync([]));
    Assert.Empty(_asked);
  }

  [Fact]
  public void A_second_listener_on_the_port_fails_to_start()
    => Assert.Throws<SocketException>(new LocalSocket(_socket.Port, (_, _) => Task.FromResult("")).Start);

  [Fact]
  public async Task Once_stopped_the_port_is_free()
  {
    _socket.Stop();
    await Assert.ThrowsAnyAsync<SocketException>(() => SendAsync("{}"u8.ToArray()));
  }

  [Fact]
  public void It_listens_on_this_computer_only()
  {
    foreach (var address in Dns.GetHostAddresses(Dns.GetHostName(), AddressFamily.InterNetwork).Where(a => !IPAddress.IsLoopback(a)))
    {
      using var client = new TcpClient();
      Assert.ThrowsAny<SocketException>(() => client.Connect(address, _socket.Port));
    }
  }

  private async Task<string> SendAsync(params byte[][] parts)
  {
    using var client = new TcpClient { NoDelay = true };
    await client.ConnectAsync(IPAddress.Loopback, _socket.Port);
    var stream = client.GetStream();
    try
    {
      foreach (var part in parts)
      {
        await stream.WriteAsync(part);
        if (parts.Length > 1) await Task.Delay(5); // two reads at the other end
      }
      client.Client.Shutdown(SocketShutdown.Send);
      using var answer = new StreamReader(stream, Encoding.UTF8);
      return await answer.ReadToEndAsync();
    }
    catch (IOException) { return ""; } // dropped
  }
}
