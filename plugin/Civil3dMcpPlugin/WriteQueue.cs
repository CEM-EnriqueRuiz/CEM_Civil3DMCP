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

/// <summary>One write: queued, then run by the command or abandoned, never both.</summary>
public sealed class PendingWrite(Action work)
{
  private int _state; // 0 queued, 1 running, 2 abandoned
  public readonly TaskCompletionSource Started = new(TaskCreationOptions.RunContinuationsAsynchronously);
  public readonly TaskCompletionSource Done = new(TaskCreationOptions.RunContinuationsAsynchronously);

  /// <summary>When the write has not started, it never will, and whoever waits for it is told why.</summary>
  public bool Abandon(Exception because)
  {
    if (Interlocked.CompareExchange(ref _state, 2, 0) != 0) return false;
    Done.TrySetException(because);
    return true;
  }

  /// <summary>Runs the write, whose failure goes to <see cref="Done"/>; false when it was abandoned.</summary>
  public bool Run()
  {
    if (Interlocked.CompareExchange(ref _state, 1, 0) != 0) return false;
    Started.TrySetResult();
    try { work(); Done.TrySetResult(); }
    catch (Exception ex) { Done.TrySetException(ex); }
    return true;
  }

  /// <summary>
  /// Waits for the write, and throws its failure. It is abandoned when its command cannot be sent, when Civil 3D does not
  /// start it in time, or when the link closes first. Once started, it is waited for to its end.
  /// </summary>
  /// <param name="sent">The sending of its MCPEXEC, which waits for the main thread.</param>
  /// <param name="closed">Cancelled when the link that brought the write closes.</param>
  public async Task WaitAsync(Task sent, TimeSpan startTimeout, CancellationToken closed)
  {
    var timeout = Task.Delay(startTimeout);
    using var closing = closed.Register(() => Abandon(JsonRpcDispatchException.LinkClosed())); // at once when it is closed already
    if (await Task.WhenAny(sent, Done.Task, timeout) == sent && sent.IsFaulted) Abandon(sent.Exception!.InnerException!);
    if (await Task.WhenAny(Started.Task, Done.Task, timeout) == timeout)
      Abandon(new JsonRpcDispatchException("CIVIL3D.BUSY",
        $"Civil 3D did not start the MCP command within {startTimeout.TotalSeconds:0}s - a command or dialog is probably active (or the Welcome panel has focus). Press Esc in Civil 3D and retry."));
    await Done.Task;
  }
}
