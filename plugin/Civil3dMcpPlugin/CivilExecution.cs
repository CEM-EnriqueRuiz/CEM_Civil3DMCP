using Autodesk.AutoCAD.ApplicationServices;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.Civil.ApplicationServices;
using App = Autodesk.AutoCAD.ApplicationServices.Application;

namespace Civil3DMcpPlugin;

/// <summary>
/// Helper for executing Civil 3D API operations safely on the main thread.
/// The Civil 3D API is single-threaded: every operation is posted to the main AutoCAD thread through the
/// SynchronizationContext captured at load; a write runs inside the MCPEXEC command, a query in the application
/// context without a lock (docs/concepts/threading-and-undo.md).
/// </summary>
public static class CivilExecution
{
  private static SynchronizationContext? _mainThread;

  /// <summary>Call on the AutoCAD main thread (plugin Initialize / commands).</summary>
  public static void CaptureMainThread()
  {
    if (_mainThread != null) return;
    _mainThread = SynchronizationContext.Current
      ?? new System.Windows.Forms.WindowsFormsSynchronizationContext();
  }

  /// <summary>
  /// WinForms Post() queues the callback and sends ONE window message to its marshaling
  /// window; that message drains the whole queue. Civil 3D's Event Viewer / Welcome panel
  /// sometimes swallow it, leaving the work queued until the next Post (seen: a query
  /// waited 108-165 s and finished the instant another request arrived). Re-posting a
  /// no-op every 2 s while work is pending sends a fresh message and drains the queue.
  /// </summary>
  private static async Task NudgeWhilePending(Task pending)
  {
    while (!pending.IsCompleted)
    {
      if (await Task.WhenAny(pending, Task.Delay(2000)) == pending) return;
      try { _mainThread?.Post(static _ => { }, null); } catch { }
    }
  }

  /// <summary>Run <paramref name="action"/> on the AutoCAD main thread, with nobody waiting: the plugin's own notices.</summary>
  public static void Post(Action action) => _mainThread?.Post(_ => action(), null);

  /// <summary>Run <paramref name="work"/> on the AutoCAD main thread and await its completion.</summary>
  /// <param name="closed">Cancelled when the link that brought the call closes: work that has not started is not run.</param>
  private static Task RunOnMainThread(Func<Task> work, CancellationToken closed)
  {
    var ctx = _mainThread ?? throw new InvalidOperationException(
      "Civil3D MCP plugin was not initialised on the AutoCAD main thread.");
    var tcs = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
    ctx.Post(async _ =>
    {
      try
      {
        if (closed.IsCancellationRequested) throw JsonRpcDispatchException.LinkClosed();
        await work();
        tcs.SetResult();
      }
      catch (Exception ex) { tcs.SetException(ex); }
    }, null);
    _ = NudgeWhilePending(tcs.Task);
    return tcs.Task;
  }

  /// <summary>
  /// Run work on the AutoCAD main thread in the application context (no command,
  /// no transaction) — for COM calls, saving, window capture.
  /// </summary>
  public static async Task<T> RunOnMainThreadAsync<T>(Func<Task<T>> work, CancellationToken closed)
  {
    T result = default!;
    await RunOnMainThread(async () => { result = await work(); }, closed);
    return result;
  }

  /// <summary>
  /// Execute an operation within a proper document lock and transaction.
  /// If <paramref name="write"/> is true, the transaction is committed.
  /// </summary>
  public static async Task<T> ExecuteAsync<T>(
    Func<Document, CivilDocument, Database, Transaction, T> action,
    bool write,
    CancellationToken closed)
  {
    T? result = default;

    if (!write)
    {
      // Read-only: application context, transaction never committed and NO document
      // lock. Reading needs no lock, and a lock taken in the application context is filed
      // as an (empty) undo step - the user's U would then undo that instead of the last
      // civil3d_execute (verified by hand in Civil 3D 2027).
      await RunOnMainThread(() =>
      {
        var doc = App.DocumentManager.MdiActiveDocument
          ?? throw new JsonRpcDispatchException("CIVIL3D.NO_DRAWING", "No active drawing is open in Civil 3D.");
        var civilDoc = CivilApplication.ActiveDocument
          ?? throw new JsonRpcDispatchException("CIVIL3D.NO_DRAWING", "No active Civil 3D document is available.");
        using var transaction = doc.Database.TransactionManager.StartTransaction();
        result = action(doc, civilDoc, doc.Database, transaction);
        transaction.Abort();
        return Task.CompletedTask;
      }, closed);
      return result!;
    }

    // Write: run inside the registered MCPEXEC command. A real command is what AutoCAD
    // files as one undo step, so the user's U (or "UNDO 1") removes exactly one
    // civil3d_execute. (UNDO _BEGIN/_END inside ExecuteInCommandContextAsync did NOT
    // capture the changes in Civil 3D 2027 - verified by hand.)
    var item = Writes.Add(() =>
    {
      var doc = App.DocumentManager.MdiActiveDocument
        ?? throw new JsonRpcDispatchException("CIVIL3D.NO_DRAWING", "No active drawing is open in Civil 3D.");
      var civilDoc = CivilApplication.ActiveDocument
        ?? throw new JsonRpcDispatchException("CIVIL3D.NO_DRAWING", "No active Civil 3D document is available.");
      using var documentLock = doc.LockDocument();
      using var transaction = doc.Database.TransactionManager.StartTransaction();
      result = action(doc, civilDoc, doc.Database, transaction);
      transaction.Commit();
    });

    var sent = RunOnMainThread(() =>
    {
      var doc = App.DocumentManager.MdiActiveDocument
        ?? throw new JsonRpcDispatchException("CIVIL3D.NO_DRAWING", "No active drawing is open in Civil 3D.");
      doc.SendStringToExecute("_MCPEXEC ", true, false, false);
      return Task.CompletedTask;
    }, closed);

    // The command only starts when Civil 3D is idle (no running command, no modal dialog).
    _ = NudgeWhilePending(Task.WhenAny(item.Started.Task, item.Done.Task));
    await item.WaitAsync(sent, StartTimeout, closed); // rethrows script exceptions
    return result!;
  }

  private static readonly TimeSpan StartTimeout = TimeSpan.FromSeconds(30);
  private static readonly WriteQueue Writes = new();

  /// <summary>Body of the MCPEXEC command.</summary>
  public static void RunNextWrite() => Writes.RunNext();

  /// <summary>Execute a read-only operation (no commit).</summary>
  public static Task<T> ReadAsync<T>(
    Func<Document, CivilDocument, Database, Transaction, T> action, CancellationToken closed)
    => ExecuteAsync(action, false, closed);
}
