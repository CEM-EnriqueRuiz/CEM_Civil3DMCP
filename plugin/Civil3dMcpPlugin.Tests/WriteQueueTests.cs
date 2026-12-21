using Civil3DMcpPlugin;
using Xunit;

namespace Civil3dMcpPlugin.Tests;

/// <summary>
/// One MCPEXEC command runs one write, so the user's U reverts one civil3d_execute. The first command used to run every
/// write that was waiting: two calls became one undo step, and the second command an empty one.
/// A write still waiting when the link closes never runs (CEMENGAL/CEM_Workspace#76): the person read "Closed", ended the
/// command they had halfway, and the drawing changed.
/// </summary>
public class WriteQueueTests
{
  private readonly WriteQueue _queue = new();
  private readonly List<string> _ran = [];
  private readonly CancellationTokenSource _link = new(); // cancelled when the link closes
  private static readonly TimeSpan Long = TimeSpan.FromSeconds(30);

  /// <summary>What a caller is told; a caller left waiting fails the test instead of stopping it.</summary>
  private static async Task<JsonRpcDispatchException> Told(Task waiting)
    => await Assert.ThrowsAsync<JsonRpcDispatchException>(() => waiting.WaitAsync(TimeSpan.FromSeconds(5)));

  [Fact]
  public void One_command_runs_one_write_in_order()
  {
    var first = _queue.Add(() => _ran.Add("first"));
    var second = _queue.Add(() => _ran.Add("second"));

    _queue.RunNext();
    Assert.Equal(["first"], _ran);
    Assert.True(first.Done.Task.IsCompletedSuccessfully);
    Assert.False(second.Started.Task.IsCompleted);

    _queue.RunNext();
    Assert.Equal(["first", "second"], _ran);
  }

  [Fact]
  public void A_write_nobody_waits_for_is_skipped_and_the_next_one_runs()
  {
    var late = _queue.Add(() => _ran.Add("late"));
    _queue.Add(() => _ran.Add("next"));
    Assert.True(late.Abandon(new TimeoutException()));

    _queue.RunNext();
    Assert.Equal(["next"], _ran);
    Assert.False(late.Started.Task.IsCompleted);
  }

  [Fact]
  public void A_write_that_fails_tells_its_caller_and_leaves_the_next_one_waiting()
  {
    var failing = _queue.Add(() => throw new InvalidOperationException("boom"));
    _queue.Add(() => _ran.Add("next"));

    _queue.RunNext();
    Assert.Equal("boom", failing.Done.Task.Exception!.InnerException!.Message);
    Assert.Empty(_ran);
  }

  [Fact]
  public void A_write_that_started_can_no_longer_be_abandoned()
  {
    PendingWrite? write = null;
    var abandoned = true;
    write = _queue.Add(() => abandoned = write!.Abandon(new TimeoutException()));
    _queue.RunNext();
    Assert.False(abandoned);
  }

  [Fact]
  public void A_command_with_nothing_waiting_does_nothing() => _queue.RunNext();

  [Fact]
  public async Task Closing_the_link_ends_every_write_that_waits_and_none_runs_later()
  {
    var first = _queue.Add(() => _ran.Add("first")).WaitAsync(Task.CompletedTask, Long, _link.Token);
    var second = _queue.Add(() => _ran.Add("second")).WaitAsync(Task.CompletedTask, Long, _link.Token);

    _link.Cancel();
    foreach (var waiting in new[] { first, second })
    {
      var told = await Told(waiting);
      Assert.Equal("CIVIL3D.CLOSED", told.Code);
      Assert.Contains("was closed", told.Message);
    }

    _queue.RunNext(); // the command each one sent, once the person ends theirs
    _queue.RunNext();
    Assert.Empty(_ran);
  }

  [Fact]
  public async Task Closing_the_link_ends_a_write_whose_command_could_not_be_sent_yet()
  {
    var waiting = _queue.Add(() => _ran.Add("late")).WaitAsync(new TaskCompletionSource().Task, Long, _link.Token);
    _link.Cancel();
    Assert.Equal("CIVIL3D.CLOSED", (await Told(waiting)).Code);
  }

  [Fact]
  public async Task A_write_that_comes_as_the_link_closes_never_runs()
  {
    _link.Cancel();
    var waiting = _queue.Add(() => _ran.Add("late")).WaitAsync(Task.CompletedTask, Long, _link.Token);
    _queue.RunNext();
    Assert.Equal("CIVIL3D.CLOSED", (await Told(waiting)).Code);
    Assert.Empty(_ran);
  }

  [Fact]
  public async Task A_write_that_is_running_when_the_link_closes_ends()
  {
    var waiting = _queue.Add(() => { _link.Cancel(); _ran.Add("whole"); }).WaitAsync(Task.CompletedTask, Long, _link.Token);
    _queue.RunNext();
    await waiting.WaitAsync(TimeSpan.FromSeconds(5));
    Assert.Equal(["whole"], _ran);
  }

  [Fact]
  public async Task Once_connected_again_a_write_runs()
  {
    var closed = _queue.Add(() => _ran.Add("closed")).WaitAsync(Task.CompletedTask, Long, _link.Token);
    _link.Cancel();
    await Told(closed);

    using var again = new CancellationTokenSource();
    var waiting = _queue.Add(() => _ran.Add("again")).WaitAsync(Task.CompletedTask, Long, again.Token);
    _queue.RunNext();
    await waiting.WaitAsync(TimeSpan.FromSeconds(5));
    Assert.Equal(["again"], _ran);
  }

  [Fact]
  public async Task A_write_Civil_3D_does_not_start_in_time_is_told_so_and_never_runs()
  {
    var waiting = _queue.Add(() => _ran.Add("late")).WaitAsync(Task.CompletedTask, TimeSpan.FromMilliseconds(50), _link.Token);
    var told = await Told(waiting);
    Assert.Equal("CIVIL3D.BUSY", told.Code);
    Assert.Contains("Press Esc in Civil 3D and retry", told.Message);
    _queue.RunNext();
    Assert.Empty(_ran);
  }

  [Fact]
  public async Task A_write_whose_command_cannot_be_sent_is_told_why_and_never_runs()
  {
    var refused = Task.FromException(new JsonRpcDispatchException("CIVIL3D.NO_DRAWING", "No active drawing is open in Civil 3D."));
    var waiting = _queue.Add(() => _ran.Add("late")).WaitAsync(refused, Long, _link.Token);
    Assert.Equal("CIVIL3D.NO_DRAWING", (await Told(waiting)).Code);
    _queue.RunNext();
    Assert.Empty(_ran);
  }
}
