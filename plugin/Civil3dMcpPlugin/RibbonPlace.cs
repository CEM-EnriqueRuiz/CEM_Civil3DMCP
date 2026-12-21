namespace Civil3DMcpPlugin;

/// <summary>A tab the ribbon has: its id, its title, the ids of its panels, and the tab itself.</summary>
public sealed record RibbonTabFound(string? Id, string? Title, IReadOnlyCollection<string?> PanelIds, object Tab);

/// <summary>What placing the panel needs of the ribbon: <c>RibbonHost</c>'s in the plugin, a test's own in the tests.</summary>
public interface IRibbonHost
{
  bool Exists { get; }

  IReadOnlyList<RibbonTabFound> Tabs();

  /// <summary>Adds the CEM_AI panel to <paramref name="tab"/>, or to a new Cemengal tab when null.</summary>
  void AddPanel(object? tab);

  /// <summary>Call <see cref="RibbonPlace.OnItemInitialized"/> with every ribbon item, until <see cref="Unwatch"/>.</summary>
  void Watch();

  void Unwatch();
}

/// <summary>
/// When and where the CEM_AI panel goes: in the one Cemengal tab, whoever made it, once. Civil 3D may load the plugin before
/// its ribbon exists, so it waits for the ribbon's own event; and a workspace load removes the tabs made by code, so the
/// panel goes back after it. The same rules as CEM_AutocadAPI's CemRibbonStartup, whose library is bound to AutoCAD 2026.
/// It names no type of Civil 3D, so it is tested without it.
/// </summary>
public sealed class RibbonPlace(IRibbonHost ribbon)
{
  public const string ButtonName = "CEM_Civil3DMCP";
  public const string PanelTitle = "CEM_AI";

  /// <summary>CEM_AutocadAPI's tab has this id too: it is Cemengal's, not one plugin's.</summary>
  public const string TabId = "ID_CEM_Tab";

  public const string TabTitle = "Cemengal";
  public const string PanelId = "ID_CEM_Panel_Civil3DMCP";

  /// <summary>The button and where it is, for the errors an agent reads: the server's words.</summary>
  public const string Where = $"{ButtonName} ({TabTitle} tab, panel {PanelTitle})";

  /// <summary>The same for what the person reads, which is in Spanish (CEMENGAL/CEM_Workspace#76).</summary>
  public const string WhereToPress = $"{ButtonName} (pestaña {TabTitle}, panel {PanelTitle})";

  private bool _waiting;

  public void Start()
  {
    if (ribbon.Exists) Place();
    else if (!_waiting)
    {
      ribbon.Watch();
      _waiting = true;
    }
  }

  public void OnItemInitialized()
  {
    if (!_waiting || !ribbon.Exists) return;
    _waiting = false;
    ribbon.Unwatch();
    Place();
  }

  public void OnWorkspaceLoaded()
  {
    if (ribbon.Exists) Place();
  }

  private void Place()
  {
    var tabs = ribbon.Tabs();
    if (tabs.Any(tab => tab.PanelIds.Contains(PanelId))) return;
    var cemengal = tabs.FirstOrDefault(tab => tab.Id == TabId)
      ?? tabs.FirstOrDefault(tab => string.Equals(tab.Title?.Trim(), TabTitle, StringComparison.OrdinalIgnoreCase));
    ribbon.AddPanel(cemengal?.Tab);
  }
}
