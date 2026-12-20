using Civil3DMcpPlugin;
using Xunit;

namespace Civil3dMcpPlugin.Tests;

/// <summary>
/// One MCPEXEC command runs one write, so the user's U reverts one civil3d_execute. The first command used to run every
/// write that was waiting: two calls became one undo step, and the second command an empty one.
/// </summary>
public class WriteQueueTests
{
  private readonly WriteQueue _queue = new();
  private readonly List<string> _ran = [];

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
    Assert.True(late.Abandon());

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
    write = _queue.Add(() => abandoned = write!.Abandon());
    _queue.RunNext();
    Assert.False(abandoned);
  }

  [Fact]
  public void A_command_with_nothing_waiting_does_nothing() => _queue.RunNext();
}
