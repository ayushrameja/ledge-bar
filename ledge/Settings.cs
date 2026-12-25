using System.Text.Json;
namespace Ledge;

enum BarShape { Swell, Islands, Flat }

/// <summary>Where Ledge keeps its few small files: beside the app, or in your app data when that folder can't be written to.</summary>
static class Files
{
    public static readonly string Folder = Pick();
    static string Pick()
    {
        var near = AppContext.BaseDirectory;
        try { using var t = File.Create(Path.Combine(near, "ledge.test-" + Environment.ProcessId), 1, FileOptions.DeleteOnClose); return near; } catch { }
        try { var d = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Ledge"); Directory.CreateDirectory(d); return d; } catch { return near; }
    }
    public static string Of(string name) => Path.Combine(Folder, name);
    /// <summary>Writes a whole new file first, so losing power half way never leaves a broken one.</summary>
    public static void Write(string path, string text) { File.WriteAllText(path + ".new", text); File.Move(path + ".new", path, true); }
}

/// <summary>Everything the settings window can change. Kept in ledge.settings.json.</summary>
class Settings
{
    public BarShape Shape { get; set; } = BarShape.Swell;
    public bool Top { get; set; }
    public string Colours { get; set; } = "Wallpaper";
    public string Lettering { get; set; } = "Ledge";
    /// <summary>Swap Ledge's own wallpapers between day and night by the clock.</summary>
    public bool DayNight { get; set; }
    public string OldWallpaper { get; set; } = "";
    public double Height { get; set; } = 48;
    public bool ShowVram { get; set; } = true;
    public bool ShowRam { get; set; } = true;
    public bool ShowTemp { get; set; }
    public bool ShowClock { get; set; } = true;
    public bool Song { get; set; } = true;
    public bool Render { get; set; } = true;
    public bool LoginCodes { get; set; }
    public bool Clock24 { get; set; }
    public bool HideTaskbar { get; set; } = true;
    public bool HideInFullScreen { get; set; } = true;
    public bool WinKey { get; set; } = true;
    public bool AltTab { get; set; } = true;
    public List<string> Pins { get; set; } = new();
    /// <summary>Folders searched by file name when Windows Search is turned off.</summary>
    public List<string> SearchFolders { get; set; } = new[] { Environment.SpecialFolder.DesktopDirectory, Environment.SpecialFolder.MyDocuments, Environment.SpecialFolder.MyPictures, Environment.SpecialFolder.MyVideos, Environment.SpecialFolder.MyMusic }.Select(Environment.GetFolderPath)
        .Append(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), "Downloads")).Where(Directory.Exists).Distinct().ToList();
    public string RenderUrl { get; set; } = "http://127.0.0.1:8188";
    // The next four connect Ledge to a personal render log and memory tool. Empty means the feature stays out of sight.
    public string RenderOpenUrl { get; set; } = "";
    public string RenderLog { get; set; } = "";
    public string DeepWorkPython { get; set; } = "";
    public string DeepWorkScript { get; set; } = "";

    public static readonly string File = Files.Of("ledge.settings.json");
    static readonly JsonSerializerOptions Opt = new() { WriteIndented = true, Converters = { new System.Text.Json.Serialization.JsonStringEnumConverter() } };
    public static bool FirstRun { get; private set; }

    public static Settings Load()
    {
        try { if (System.IO.File.Exists(File)) { var s = JsonSerializer.Deserialize<Settings>(System.IO.File.ReadAllText(File), Opt) ?? new(); s.Height = double.IsFinite(s.Height) ? Math.Clamp(s.Height, 40, 60) : 48; s.Pins ??= new(); s.SearchFolders ??= new(); return s; } }
        catch (Exception e) { Log.Write("Settings were unreadable, using defaults: " + e.Message); try { System.IO.File.Copy(File, File + ".broken", true); } catch { } }
        FirstRun = true;
        return new();
    }

    public void Save()
    {
        try { Files.Write(File, JsonSerializer.Serialize(this, Opt)); }
        catch (Exception e) { Log.Write("Could not save settings: " + e.Message); }
    }
}

static class Log
{
    static readonly string F = Files.Of("ledge.log");
    static readonly Lock Gate = new();
    public static void Write(string s)
    {
        lock (Gate) try { if (File.Exists(F) && new FileInfo(F).Length > 500_000) File.Delete(F); File.AppendAllText(F, $"{DateTime.Now:yyyy-MM-dd HH:mm:ss} {s}\n"); } catch { }
    }
}
