using System.Runtime.CompilerServices;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using Autodesk.AutoCAD.Ribbon;
using Autodesk.Windows;

namespace Civil3DMcpPlugin;

/// <summary>
/// The CEM_Civil3DMCP button in Civil 3D's ribbon, where <see cref="RibbonPlace"/> says. Every call Civil 3D makes into it
/// is guarded: a failure goes to the log and the command line, and the rest of the plugin goes on.
/// </summary>
public sealed class RibbonHost : IRibbonHost
{
  private static readonly RibbonPlace Place = new(new RibbonHost());

  /// <summary>Never inlined: a program without Autodesk's ribbon fails here, inside the caller's guard.</summary>
  [MethodImpl(MethodImplOptions.NoInlining)]
  public static void Start()
  {
    // First, so that a panel that fails now is tried again with the next workspace. The palette that holds the ribbon
    // tells of each load, and may not exist yet.
    if (RibbonServices.RibbonPaletteSet != null) WatchWorkspaces();
    else RibbonServices.RibbonPaletteSetCreated += OnPaletteCreated;
    Place.Start();
  }

  public bool Exists => ComponentManager.Ribbon != null;

  public IReadOnlyList<RibbonTabFound> Tabs() =>
    [.. ComponentManager.Ribbon.Tabs.Select(tab => new RibbonTabFound(tab.Id, tab.Title, [.. tab.Panels.Select(panel => panel.Source?.Id)], tab))];

  public void AddPanel(object? tab)
  {
    // The whole panel first: if it fails, no empty tab is left behind.
    var source = new RibbonPanelSource { Id = RibbonPlace.PanelId, Title = RibbonPlace.PanelTitle };
    source.Items.Add(new RibbonButton
    {
      Id = "ID_" + RibbonPlace.ButtonName,
      Text = RibbonPlace.ButtonName,
      ToolTip = "Abre o cierra la conexión de este Civil 3D con los agentes de IA.",
      ShowText = true,
      ShowImage = true,
      Size = RibbonItemSize.Large,
      Orientation = System.Windows.Controls.Orientation.Vertical,
      Image = Icon(16),
      LargeImage = Icon(32),
      CommandHandler = new PressCommand(),
    });
    var panel = new RibbonPanel { Source = source };
    if (tab is RibbonTab existing)
    {
      existing.Panels.Add(panel);
      return;
    }
    var cemengal = new RibbonTab { Id = RibbonPlace.TabId, Title = RibbonPlace.TabTitle };
    cemengal.Panels.Add(panel);
    ComponentManager.Ribbon.Tabs.Add(cemengal);
  }

  public void Watch() => ComponentManager.ItemInitialized += OnItemInitialized;

  public void Unwatch() => ComponentManager.ItemInitialized -= OnItemInitialized;

  private static void OnItemInitialized(object? sender, RibbonItemEventArgs e) => Guarded(Place.OnItemInitialized);

  private static void OnWorkspaceLoaded(object? sender, EventArgs e) => Guarded(Place.OnWorkspaceLoaded);

  private static void OnPaletteCreated(object? sender, EventArgs e) => Guarded(() =>
  {
    RibbonServices.RibbonPaletteSetCreated -= OnPaletteCreated;
    WatchWorkspaces();
    Place.OnWorkspaceLoaded();
  });

  private static void WatchWorkspaces() => RibbonServices.RibbonPaletteSet.WorkspaceLoaded += OnWorkspaceLoaded;

  /// <summary>Runs <paramref name="action"/>; a failure is logged and said, never thrown into Civil 3D.</summary>
  public static void Guarded(Action action)
  {
    try { action(); }
    catch (Exception ex)
    {
      PluginRuntime.Log($"The ribbon failed: {ex}");
      try { Notices.Say($"Civil3D MCP: no se pudo añadir el botón {RibbonPlace.ButtonName} ({ex.Message}). C3DMCPSIGNIN inicia sesión sin él."); }
      catch (Exception again) { PluginRuntime.Log($"The command line failed: {again}"); }
    }
  }

  private static ImageSource Icon(int size)
  {
    using var png = typeof(RibbonHost).Assembly.GetManifestResourceStream($"{RibbonPlace.ButtonName}{size}.png")
      ?? throw new InvalidOperationException($"the {size} px icon is not in the DLL");
    var image = BitmapFrame.Create(png, BitmapCreateOptions.PreservePixelFormat, BitmapCacheOption.OnLoad);
    image.Freeze();
    return image;
  }

  /// <summary>Runs the press itself, not a command sent to the drawing: with no drawing open there is none to send it to.</summary>
  private sealed class PressCommand : ICommand
  {
    public event EventHandler? CanExecuteChanged { add { } remove { } }

    public bool CanExecute(object? parameter) => true;

    public void Execute(object? parameter) => ButtonHost.Press.Run();
  }
}
