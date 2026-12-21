using Civil3DMcpPlugin;
using Xunit;

namespace Civil3dMcpPlugin.Tests;

/// <summary>When and where the CEM_AI panel is added, over a ribbon of its own: one Cemengal tab, whoever made it, and one panel in it.</summary>
public class RibbonPlaceTests
{
  private sealed class FakeTab(string? id, string? title, params string[] panels)
  {
    public readonly string? Id = id;
    public readonly string? Title = title;
    public readonly List<string> Panels = [.. panels];
  }

  private sealed class FakeRibbon : IRibbonHost
  {
    public readonly List<FakeTab> All = [];
    public int Watches, Unwatches;
    public bool Fails;

    public bool Exists { get; set; } = true;

    public IReadOnlyList<RibbonTabFound> Tabs() => [.. All.Select(tab => new RibbonTabFound(tab.Id, tab.Title, tab.Panels, tab))];

    public void AddPanel(object? tab)
    {
      if (Fails) throw new InvalidOperationException("the ribbon broke");
      if (tab == null) All.Add(new FakeTab(RibbonPlace.TabId, RibbonPlace.TabTitle, RibbonPlace.PanelId));
      else ((FakeTab)tab).Panels.Add(RibbonPlace.PanelId);
    }

    public void Watch() => Watches++;

    public void Unwatch() => Unwatches++;
  }

  private static FakeRibbon Started(params FakeTab[] tabs)
  {
    var ribbon = new FakeRibbon();
    ribbon.All.AddRange(tabs);
    new RibbonPlace(ribbon).Start();
    return ribbon;
  }

  [Fact]
  public void Without_a_cemengal_tab_it_makes_one()
  {
    var ribbon = Started(new FakeTab("ACAD.ID_TabHome", "Inicio"));
    Assert.Equal(["Inicio", "Cemengal"], ribbon.All.Select(tab => tab.Title));
    Assert.Equal([RibbonPlace.PanelId], ribbon.All[1].Panels);
    Assert.Empty(ribbon.All[0].Panels);
  }

  [Theory]
  [InlineData("ID_CEM_Tab", "Cemengal")]
  [InlineData("ID_CEM_Tab", "Another title")]
  [InlineData("ANOTHER_ID", "Cemengal")]
  [InlineData(null, " CEMENGAL ")]
  public void A_tab_somebody_made_by_id_or_by_title_gets_the_panel_and_keeps_its_own(string? id, string title)
  {
    var ribbon = Started(new FakeTab(null, null), new FakeTab(id, title, "THEIR_PANEL"));
    Assert.Equal(2, ribbon.All.Count);
    Assert.Equal(["THEIR_PANEL", RibbonPlace.PanelId], ribbon.All[1].Panels);
  }

  [Fact]
  public void The_id_goes_before_the_title()
  {
    var ribbon = Started(new FakeTab("ANOTHER_ID", "Cemengal"), new FakeTab(RibbonPlace.TabId, "Cemengal"));
    Assert.Empty(ribbon.All[0].Panels);
    Assert.Single(ribbon.All[1].Panels);
  }

  [Fact]
  public void A_second_call_adds_nothing_wherever_the_panel_is()
  {
    var ribbon = new FakeRibbon();
    ribbon.All.Add(new FakeTab("ANOTHER_ID", "Cemengal"));
    var place = new RibbonPlace(ribbon);
    place.Start();
    ribbon.All.Add(new FakeTab(RibbonPlace.TabId, RibbonPlace.TabTitle)); // made by somebody later: the panel is already in the other
    place.Start();
    place.OnWorkspaceLoaded();
    Assert.Equal(1, ribbon.All.Sum(tab => tab.Panels.Count));
  }

  [Fact]
  public void Without_a_ribbon_it_waits_once_and_adds_the_panel_when_it_exists()
  {
    var ribbon = new FakeRibbon { Exists = false };
    var place = new RibbonPlace(ribbon);
    place.Start();
    place.Start();
    place.OnItemInitialized();
    place.OnWorkspaceLoaded();
    Assert.Equal((1, 0, 0), (ribbon.Watches, ribbon.Unwatches, ribbon.All.Count));

    ribbon.Exists = true;
    place.OnItemInitialized();
    place.OnItemInitialized();
    Assert.Equal((1, 1, 1), (ribbon.Watches, ribbon.Unwatches, ribbon.All.Count));
  }

  [Fact]
  public void A_workspace_that_removes_the_tab_gets_it_back()
  {
    var ribbon = new FakeRibbon();
    var place = new RibbonPlace(ribbon);
    place.Start();
    ribbon.All.Clear();
    place.OnWorkspaceLoaded();
    Assert.Equal([RibbonPlace.PanelId], Assert.Single(ribbon.All).Panels);
  }

  [Fact]
  public void A_ribbon_that_fails_is_tried_again_with_the_next_workspace()
  {
    var ribbon = new FakeRibbon { Exists = false, Fails = true };
    var place = new RibbonPlace(ribbon);
    place.Start();
    ribbon.Exists = true;
    Assert.Throws<InvalidOperationException>(place.OnItemInitialized); // RibbonHost logs it and says it
    Assert.Equal(1, ribbon.Unwatches); // and it is not said again with every ribbon item
    ribbon.Fails = false;
    place.OnWorkspaceLoaded();
    Assert.Single(ribbon.All);
  }
}
