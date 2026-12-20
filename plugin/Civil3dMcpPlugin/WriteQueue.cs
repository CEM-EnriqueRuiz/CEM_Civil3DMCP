namespace Civil3DMcpPlugin;

/// <summary>
/// The writes waiting for the MCPEXEC command (<see cref="CivilExecution"/>). It knows nothing of Civil 3D, so it is
/// tested without it.
/// </summary>
public sealed class WriteQueue
{
  private readonly Queue<PendingWrite> _pending = new();

  public PendingWrite Add(Action work)
  {
    var write = new PendingWrite(work);
    lock (_pending) _pending.Enqueue(write);
    return write;
  }

  /// <summary>
  /// Body of the MCPEXEC command: one write, because one command is one undo step. Every write sends its own command, so
  /// the rest have theirs. A write nobody waits for any more is passed over, and the next one alive runs.
  /// </summary>
  public void RunNext()
  {
    while (true)
    {
      PendingWrite? next;
      lock (_pending) { if (!_pending.TryDequeue(out next)) return; }
      if (next.Run()) return;
    }
  }
}

/// <summary>One write: queued, then run by the command or abandoned by the caller who stopped waiting, never both.</summary>
public sealed class PendingWrite(Action work)
{
  private int _state; // 0 queued, 1 running, 2 abandoned
  public readonly TaskCompletionSource Started = new(TaskCreationOptions.RunContinuationsAsynchronously);
  public readonly TaskCompletionSource Done = new(TaskCreationOptions.RunContinuationsAsynchronously);

  /// <summary>True when the write had not started, and now never will.</summary>
  public bool Abandon() => Interlocked.CompareExchange(ref _state, 2, 0) == 0;

  /// <summary>Runs the write, whose failure goes to <see cref="Done"/>; false when it was abandoned.</summary>
  public bool Run()
  {
    if (Interlocked.CompareExchange(ref _state, 1, 0) != 0) return false;
    Started.TrySetResult();
    try { work(); Done.TrySetResult(); }
    catch (Exception ex) { Done.TrySetException(ex); }
    return true;
  }
}
