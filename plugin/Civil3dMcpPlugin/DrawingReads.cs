using System.Collections;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.Civil.DatabaseServices;
using Microsoft.Win32;
using App = Autodesk.AutoCAD.ApplicationServices.Application;

namespace Civil3DMcpPlugin;

/// <summary>
/// The lector's read commands, compiled: no C# comes from the caller. Each gives what its template of skills/ gives (the
/// live bench compares them), and runs as a query does: no document lock, a transaction that is aborted, nothing created.
/// </summary>
public static class DrawingReads
{
  private const int MaxFilter = 200;

  public static object Health(ScriptContext c) => new
  {
    connected = true,
    drawingName = c.Document.Name,
    mode = "code_execution",
    roslyn = true,
    pluginVersion = PluginRuntime.Version,
    acadVersion = App.Version.ToString(),
    product = Product(),
    mapApiLoaded = RoslynExecutor.MapApiLoaded,
    scriptTimeoutSeconds = RoslynExecutor.Timeout.TotalSeconds,
  };

  /// <summary>The name it was installed with, "Autodesk Civil 3D 2027": AutoCAD's PRODUCT variable says "AutoCAD" here too.</summary>
  private static string Product()
    => Registry.GetValue($@"HKEY_LOCAL_MACHINE\{HostApplicationServices.Current.MachineRegistryProductRootKey}", "ProductNameGlob", null) as string
      ?? "Civil 3D"; // a read has a Civil 3D document, so it is one

  public static object Info(ScriptContext c)
  {
    var zone = c.CivilDoc.Settings.DrawingSettings.UnitZoneSettings;
    return new
    {
      drawing = new
      {
        name = c.Document.Name,
        path = c.Database.Filename,
        coordinateSystem = zone.CoordinateSystemCode,
        units = zone.DrawingUnits.ToString(),
        angularUnits = zone.AngularUnits.ToString(),
      },
      objectCounts = new
      {
        surfaces = c.CivilDoc.GetSurfaceIds().Count,
        alignments = c.CivilDoc.GetAlignmentIds().Count,
        corridors = c.CivilDoc.CorridorCollection.Count,
        sites = c.CivilDoc.GetSiteIds().Count,
        pipeNetworks = c.CivilDoc.GetPipeNetworkIds().Count,
        cogoPoints = c.CivilDoc.CogoPoints.Count,
      },
    };
  }

  public static object Surfaces(ScriptContext c)
  {
    var surfaces = new List<object>();
    foreach (ObjectId id in c.CivilDoc.GetSurfaceIds())
    {
      if (Open(c, id) is not Autodesk.Civil.DatabaseServices.Surface surface) continue;
      var info = new Dictionary<string, object>
      {
        ["name"] = surface.Name,
        ["handle"] = surface.Handle.ToString(),
        ["layer"] = surface.Layer,
        ["style"] = surface.StyleName,
        ["type"] = surface is TinSurface ? "TIN" : surface is GridSurface ? "Grid" : "Other",
      };
      if (surface is TinSurface tin)
      {
        try
        {
          var properties = tin.GetGeneralProperties();
          info["minElevation"] = properties.MinimumElevation;
          info["maxElevation"] = properties.MaximumElevation;
          info["numberOfPoints"] = properties.NumberOfPoints;
        }
        catch
        {
          info["numberOfPoints"] = 0;
          info["note"] = "empty (no points/triangles) - rebuild it";
        }
      }
      surfaces.Add(info);
    }
    return new { count = surfaces.Count, surfaces };
  }

  public static object Alignments(ScriptContext c)
  {
    var alignments = new List<object>();
    foreach (ObjectId id in c.CivilDoc.GetAlignmentIds())
    {
      if (Open(c, id) is not Alignment a) continue;
      alignments.Add(new
      {
        name = a.Name,
        handle = a.Handle.ToString(),
        length = a.Length,
        startStation = a.StartingStation,
        endStation = a.EndingStation,
        layer = a.Layer,
        style = a.StyleName,
        entityCount = a.Entities.Count,
      });
    }
    return new { count = alignments.Count, alignments };
  }

  public static object Corridors(ScriptContext c)
  {
    var corridors = new List<object>();
    foreach (ObjectId id in c.CivilDoc.CorridorCollection)
    {
      var corridor = (Corridor)Open(c, id);
      var baselines = new List<object>();
      foreach (Baseline b in corridor.Baselines)
      {
        var regions = new List<object>();
        foreach (BaselineRegion r in b.BaselineRegions)
        {
          var frequency = r.AppliedAssemblySetting;
          regions.Add(new
          {
            r.Name,
            r.StartStation,
            r.EndStation,
            assembly = NameOr(() => ((Autodesk.Civil.DatabaseServices.Assembly)Open(c, r.AssemblyId)).Name),
            frequencyTangents = frequency.FrequencyAlongTangents,
            frequencyCurves = frequency.FrequencyAlongCurves,
          });
        }
        baselines.Add(new
        {
          b.Name,
          alignment = NameOr(() => ((Alignment)Open(c, b.AlignmentId)).Name),
          profile = NameOr(() => ((Profile)Open(c, b.ProfileId)).Name),
          regions,
        });
      }
      var corridorSurfaces = new List<string>();
      foreach (CorridorSurface surface in corridor.CorridorSurfaces) corridorSurfaces.Add(surface.Name);
      corridors.Add(new { corridor.Name, handle = corridor.Handle.ToString(), outOfDate = corridor.IsOutOfDate, baselines, corridorSurfaces });
    }
    return new { count = corridors.Count, corridors };
  }

  public static object PipeNetworks(ScriptContext c)
  {
    var networks = new List<object>();
    foreach (ObjectId id in c.CivilDoc.GetPipeNetworkIds())
    {
      var network = (Network)Open(c, id);
      var names = new Dictionary<ObjectId, string>();
      var structures = new List<object>();
      foreach (ObjectId structureId in network.GetStructureIds())
      {
        var s = (Structure)Open(c, structureId);
        names[structureId] = s.Name;
        structures.Add(new { s.Name, size = s.PartSizeName, x = s.Location.X, y = s.Location.Y, rim = s.RimElevation, sump = s.SumpElevation });
      }
      var pipes = new List<object>();
      foreach (ObjectId pipeId in network.GetPipeIds())
      {
        var p = (Pipe)Open(c, pipeId);
        pipes.Add(new
        {
          p.Name,
          size = p.PartSizeName,
          length2d = p.Length2D,
          slope = p.Slope,
          startInvert = p.StartPoint.Z - p.InnerDiameterOrWidth / 2,
          endInvert = p.EndPoint.Z - p.InnerDiameterOrWidth / 2,
          from = names.GetValueOrDefault(p.StartStructureId),
          to = names.GetValueOrDefault(p.EndStructureId),
        });
      }
      networks.Add(new { network = network.Name, structures, pipes });
    }
    return new { count = networks.Count, networks };
  }

  /// <summary>The query its parameters ask for, checked before it waits for the main thread.</summary>
  public static Func<ScriptContext, object> Entities(JsonObject? parameters)
  {
    var type = Params.Text(parameters, "typeFilter", MaxFilter);
    var layer = Wildcards.Of(Params.Text(parameters, "layerFilter", MaxFilter));
    var window = Params.Numbers(parameters, "window", 4); // xmin, ymin, xmax, ymax
    var limit = Params.Whole(parameters, "limit", 300, 1, 1000);
    return c =>
    {
      var entities = new List<object>();
      var total = 0;
      foreach (ObjectId id in (BlockTableRecord)Open(c, SymbolUtilityServices.GetBlockModelSpaceId(c.Database)))
      {
        var e = (Autodesk.AutoCAD.DatabaseServices.Entity)Open(c, id);
        var name = e.GetType().Name;
        if (!string.IsNullOrEmpty(type) && !name.Equals(type, StringComparison.OrdinalIgnoreCase)) continue;
        if (layer != null && !layer.IsMatch(e.Layer)) continue;
        Extents3d? extents = null;
        try { extents = e.GeometricExtents; } catch { } // an entity without geometry has none
        var min = extents?.MinPoint;
        var max = extents?.MaxPoint;
        if (window != null && (min == null || max!.Value.X < window[0] || min.Value.X > window[2] || max.Value.Y < window[1] || min.Value.Y > window[3])) continue;
        total++;
        if (entities.Count >= limit) continue;
        double? length = null, area = null;
        if (e is Curve curve)
        {
          try { length = curve.GetDistanceAtParameter(curve.EndParam); } catch { }
          try { if (curve.Closed) area = curve.Area; } catch { }
        }
        entities.Add(new
        {
          handle = e.Handle.ToString(),
          type = name,
          e.Layer,
          min = min == null ? null : new[] { min.Value.X, min.Value.Y },
          max = max == null ? null : new[] { max.Value.X, max.Value.Y },
          length,
          area,
        });
      }
      return new { total, returned = entities.Count, entities };
    };
  }

  /// <summary>
  /// The style names by collection. By reflection, as its template: every property of CivilDoc.Styles that gives ObjectIds
  /// is a style collection, whatever the version of Civil 3D.
  /// </summary>
  public static Func<ScriptContext, object> Styles(JsonObject? parameters)
  {
    var filter = Params.Text(parameters, "filter", MaxFilter) ?? "";
    return c =>
    {
      var styles = new SortedDictionary<string, object>();
      Collect(c.CivilDoc.Styles, "");
      return styles;

      void Collect(object root, string prefix)
      {
        foreach (var property in root.GetType().GetProperties())
        {
          if (property.GetIndexParameters().Length > 0) continue;
          object? value;
          try { value = property.GetValue(root); } catch { continue; }
          if (value is IEnumerable items and not string)
          {
            var key = prefix + property.Name;
            if (filter != "" && !key.Contains(filter, StringComparison.OrdinalIgnoreCase)) continue;
            var names = new List<string>();
            try
            {
              foreach (var item in items)
                if (item is ObjectId id && Open(c, id) is { } style)
                  names.Add(style.GetType().GetProperty("Name")?.GetValue(style)?.ToString() ?? id.ToString());
            }
            catch { continue; }
            if (names.Count > 0) styles[key] = names;
          }
          else if (value != null && prefix == "" && property.Name.EndsWith("Styles")
                   && property.PropertyType.Namespace?.StartsWith("Autodesk.Civil") == true)
            Collect(value, property.Name + "."); // LabelSetStyles.AlignmentLabelSetStyles, LabelStyles...
        }
      }
    };
  }

  private static Autodesk.AutoCAD.DatabaseServices.DBObject Open(ScriptContext c, ObjectId id) => c.Transaction.GetObject(id, OpenMode.ForRead);

  /// <summary>The name, or "" when the object it names is gone.</summary>
  private static string NameOr(Func<string> name)
  {
    try { return name(); } catch { return ""; }
  }
}
