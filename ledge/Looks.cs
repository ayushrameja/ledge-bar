using System.Runtime.InteropServices;
using System.Text.Json;
using System.Windows.Media.Imaging;
namespace Ledge;

/// <summary>The wallpapers that come with Ledge, each with a day and a night version.</summary>
static class Wallpapers
{
    [DllImport("user32.dll", CharSet = CharSet.Unicode, EntryPoint = "SystemParametersInfoW")] static extern bool Set(uint a, uint b, string path, uint f);
    public static string Folder = Path.Combine(AppContext.BaseDirectory, "wallpapers");
    public static readonly (string id, string name)[] All = [("ridge", "Ridge walk"), ("cliff", "Sea cliff"), ("lacquer", "Red lacquer"), ("felt", "Felt edge"), ("dune", "Clay dune"), ("paper", "Torn paper")];
    public static string File(string id, bool night) => Path.Combine(Folder, $"{id}-{(night ? "night" : "day")}.jpg");
    public static string Current => Microsoft.Win32.Registry.GetValue(@"HKEY_CURRENT_USER\Control Panel\Desktop", "WallPaper", null) as string ?? "";
    /// <summary>Also true for a picture that was set before Ledge was moved to another folder.</summary>
    public static bool Ours(string path) => path.StartsWith(Folder, StringComparison.OrdinalIgnoreCase) || Path.GetFileName(Path.GetDirectoryName(path)) == "wallpapers" && All.Select(w => w.id).Concat(["stepwell", "saltpans", "jaali", "monsoon", "hills"]).Any(w => Path.GetFileName(path) == w + "-day.jpg" || Path.GetFileName(path) == w + "-night.jpg"); // the five are the pictures of the first version
    public static bool Dark(DateTime t) => t.Hour is < 7 or >= 19;

    public static void Use(Settings s, string id, bool night)
    {
        var f = File(id, night); if (!System.IO.File.Exists(f)) { Log.Write("Wallpaper missing: " + f); return; }
        var now = Current; if (!Ours(now)) Keep(s, now);
        Set(20, 0, f, 3);
    }
    /// <summary>A copy of your own picture. Its file may be long gone, and Windows' own copy is replaced as soon as Ledge sets one.</summary>
    static string Kept => Directory.EnumerateFiles(Files.Folder, "ledge.wallpaper.*").FirstOrDefault() ?? "";
    static void Keep(Settings s, string now)
    {
        try
        {
            var src = System.IO.File.Exists(now) ? now : Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), @"Microsoft\Windows\Themes\TranscodedWallpaper");
            if (now != "" && !now.Equals(Kept, StringComparison.OrdinalIgnoreCase) && System.IO.File.Exists(src))
            {
                string ext; using (var r = System.IO.File.OpenRead(src)) ext = src == now ? Path.GetExtension(now) : r.ReadByte() == 0x89 ? ".png" : ".jpg";
                foreach (var o in Directory.GetFiles(Files.Folder, "ledge.wallpaper.*")) { System.IO.File.SetAttributes(o, FileAttributes.Normal); System.IO.File.Delete(o); }
                System.IO.File.Copy(src, Files.Of("ledge.wallpaper" + ext), true);
            }
        }
        catch (Exception e) { Log.Write("Wallpaper copy: " + e.Message); }
        s.OldWallpaper = now == "" ? "none" : now; s.Save();
    }
    /// <summary>False when there is nothing to put back. "none" means a plain colour was showing.</summary>
    public static bool PutBack(Settings s)
    {
        if (s.OldWallpaper == "none") return Set(20, 0, "", 3);
        foreach (var f in new[] { s.OldWallpaper, Kept }) if (System.IO.File.Exists(f) && Set(20, 0, f, 3)) return true;
        return false;
    }
    /// <summary>Swaps day and night by the clock, and only while one of Ledge's own pictures is showing.</summary>
    public static void Follow(Settings s)
    {
        if (!s.DayNight) return; var now = Current; if (!Ours(now)) return;
        var id = Path.GetFileNameWithoutExtension(now); if (id.LastIndexOf('-') is > 0 and var cut) id = id[..cut]; var want = File(id, Dark(DateTime.Now)); if (!want.Equals(now, StringComparison.OrdinalIgnoreCase) && System.IO.File.Exists(want)) Use(s, id, Dark(DateTime.Now));
    }
}

/// <summary>Gives a folder its own icon through the setting Windows keeps for that (desktop.ini), and can put the old one back.</summary>
static class FolderLook
{
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)] struct Custom { public int size; public uint mask; public IntPtr view, template; public uint c1; public IntPtr version, tip; public uint c2; public IntPtr clsid; public uint flags; public IntPtr icon; public uint iconLen; public int index; public IntPtr logo; public uint c3; }
    [DllImport("shell32.dll", CharSet = CharSet.Unicode)] static extern int SHGetSetFolderCustomSettings(ref Custom c, string path, uint rw);
    [DllImport("shell32.dll", CharSet = CharSet.Unicode)] static extern void SHChangeNotify(int e, uint f, string a, string? b);
    internal static string Store = Files.Of("ledge.folders.json");
    /// <summary>Marks: whether the folder itself was read-only or a system folder. Windows marks every folder that has its own icon.</summary>
    record Old(string? Icon, int Index, FileAttributes? Marks = null, DateTime? Born = null);
    const FileAttributes Two = FileAttributes.ReadOnly | FileAttributes.System;
    static bool Twin(string? icon) => icon != null && Path.GetFileName(Path.GetDirectoryName(icon)) == "icons" && File.Exists(Path.Combine(Icons, Path.GetFileName(icon))); // a look from before Ledge was moved
    /// <summary>What was saved for this folder. The time a folder was made stays with it when it is renamed, and tells it from a new folder with its old name.</summary>
    static Old? Had(Dictionary<string, Old> d, string f)
    {
        var b = Directory.GetCreationTimeUtc(f); if (d.TryGetValue(f, out var o) && (o.Born == null || o.Born == b)) return o;
        if (d.FirstOrDefault(x => x.Value.Born == b && Directory.GetCreationTimeUtc(x.Key) != b).Key is not { } k) return null; o = d[k]; d.Remove(k); return d[f] = o;
    }
    static bool Mine(string? icon) => icon != null && icon.StartsWith(Icons + "\\", StringComparison.OrdinalIgnoreCase);
    /// <summary>The icons folders had before. If this can't be read right now, the error goes up and nothing is changed, so no old icon is ever forgotten.</summary>
    static Dictionary<string, Old> Saved()
    {
        if (!File.Exists(Store)) return new(); var t = File.ReadAllText(Store);
        try { return JsonSerializer.Deserialize<Dictionary<string, Old>>(t) ?? new(); } catch (JsonException e) { Log.Write("Folder list was damaged, a copy is kept: " + e.Message); File.Copy(Store, Store + ".broken", true); return new(); }
    }
    static void Save(Dictionary<string, Old> d) => Files.Write(Store, JsonSerializer.Serialize(d));

    public static string Icons = Path.Combine(AppContext.BaseDirectory, "icons");
    public static string? Problem(string folder)
    {
        var f = Path.GetFullPath(folder).TrimEnd('\\'); var win = Environment.GetFolderPath(Environment.SpecialFolder.Windows);
        if (f.Length <= 2) return "A whole drive can’t have a folder icon.";
        if (f.StartsWith(win, StringComparison.OrdinalIgnoreCase) || f.StartsWith(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), StringComparison.OrdinalIgnoreCase)) return "Folders that belong to Windows or to programs are left alone.";
        return Directory.Exists(f) ? null : "That folder is not there any more.";
    }
    public static (string? icon, int index) Read(string folder)
    {
        var p = Marshal.AllocHGlobal(1040); try { Marshal.WriteInt16(p, 0); var c = new Custom { size = Marshal.SizeOf<Custom>(), mask = 0x10, icon = p, iconLen = 520 }; if (SHGetSetFolderCustomSettings(ref c, folder, 1) < 0) return (null, 0); var s = Marshal.PtrToStringUni(p); return (string.IsNullOrEmpty(s) ? null : s, c.index); } finally { Marshal.FreeHGlobal(p); }
    }
    static void Write(string folder, string? icon, int index)
    {
        // With this mark on desktop.ini, Windows writes nothing and says it did.
        var ini = Path.Combine(folder, "desktop.ini"); if (File.Exists(ini) && File.GetAttributes(ini) is var x && x.HasFlag(FileAttributes.ReadOnly)) File.SetAttributes(ini, x & ~FileAttributes.ReadOnly);
        var p = icon == null ? 0 : Marshal.StringToHGlobalUni(icon);
        try { var c = new Custom { size = Marshal.SizeOf<Custom>(), mask = 0x10, icon = p, iconLen = 0, index = index }; Marshal.ThrowExceptionForHR(SHGetSetFolderCustomSettings(ref c, folder, 2)); } finally { if (p != 0) Marshal.FreeHGlobal(p); }
        SHChangeNotify(0x1000, 5, folder, null); SHChangeNotify(0x2000, 5, folder, null); if (Path.GetDirectoryName(folder) is { } up) SHChangeNotify(0x1000, 5, up, null);
        _ = Task.Delay(600).ContinueWith(_ => SHChangeNotify(0x20000, 5, folder, folder)); // "renamed" to its own name: only this makes an open Explorer window show a folder's first icon without a refresh, and not when it comes at the same moment
    }
    public static void Apply(string folder, string icon)
    {
        folder = Path.GetFullPath(folder); if (Problem(folder) is { } why) throw new InvalidOperationException(why);
        // A folder that was renamed keeps its Ledge icon but not its old name in the list, so Ledge's own icon is never taken for the one before.
        var ini = Path.Combine(folder, "desktop.ini"); if (File.Exists(ini)) using (File.OpenRead(ini)) { } // Windows calls a busy file "no icon", so stop here, before the list changes
        var d = Saved(); var (i, n) = Read(folder); var had = Had(d, folder); if (!Mine(i) && !(had != null && Twin(i))) d[folder] = new(i, n, new DirectoryInfo(folder).Attributes & Two, Directory.GetCreationTimeUtc(folder)); else if (had == null) d[folder] = new(null, 0, null, Directory.GetCreationTimeUtc(folder)); Save(d);
        Write(folder, icon, 0); if (!icon.Equals(Read(folder).icon, StringComparison.OrdinalIgnoreCase)) throw new IOException("Windows did not accept the icon for this folder.");
    }
    public static bool CanUndo(string folder) => Had(Saved(), Path.GetFullPath(folder)) != null || Mine(Read(Path.GetFullPath(folder)).icon);
    /// <summary>False when the icon from before is not known, so there is none now.</summary>
    public static bool Undo(string folder)
    {
        folder = Path.GetFullPath(folder); var d = Saved(); var o = Had(d, folder); bool known = o != null; if (o == null) { if (!Mine(Read(folder).icon)) return false; o = new(null, 0); }
        Write(folder, o.Icon, o.Index); var x = new DirectoryInfo(folder);
        if (o.Marks is { } m) x.Attributes = x.Attributes & ~Two | m; else if (!File.Exists(Path.Combine(folder, "desktop.ini"))) x.Attributes &= ~FileAttributes.ReadOnly;
        if (d.Remove(folder)) Save(d); return known;
    }
}

/// <summary>Two small pickers that live in the settings window.</summary>
static class Pickers
{
    static async void Fill(Image im, string file, int width)
    { try { im.Source = await Task.Run(() => { var b = new BitmapImage(); b.BeginInit(); b.CacheOption = BitmapCacheOption.OnLoad; b.DecodePixelWidth = width; b.UriSource = new Uri(file); b.EndInit(); b.Freeze(); return b; }); } catch (Exception e) { Log.Write("Preview: " + e.Message); } }

    /// <summary>changed runs after a click, because picking the other time of day turns the clock swap off.</summary>
    public static FrameworkElement Wallpaper(Settings s, Action changed)
    {
        var g = new System.Windows.Controls.Primitives.UniformGrid { Columns = 4, Margin = new(-4) };
        foreach (var (id, name) in Wallpapers.All) foreach (var night in new[] { false, true })
        {
            if (!File.Exists(Wallpapers.File(id, night))) continue; var im = new Image { Stretch = Stretch.UniformToFill, Height = 70 }; Fill(im, Wallpapers.File(id, night), 180);
            var b = Ui.Btn(new Border { Child = im, ClipToBounds = true }, () => { s.DayNight &= Wallpapers.Dark(DateTime.Now) == night; s.Save(); Wallpapers.Use(s, id, night); changed(); }, pad: new(3), name: $"{name}, {(night ? "night" : "day")}"); b.Margin = new(4); g.Children.Add(b);
        }
        return g;
    }
    /// <summary>One size out of an icon file. Read straight from the file, because Windows goes on showing the picture it saved of an older one.</summary>
    public static ImageSource? Ico(string file, double size)
    {
        try { using var s = File.OpenRead(file); var f = BitmapDecoder.Create(s, BitmapCreateOptions.None, BitmapCacheOption.OnLoad).Frames.OrderBy(x => x.PixelWidth).ToList(); return f.FirstOrDefault(x => x.PixelWidth >= size) ?? f[^1]; }
        catch (Exception e) { Log.Write("Icon: " + e.Message); return null; }
    }
    static readonly string[] Plain = ["rose", "coral", "saffron", "leaf", "teal", "indigo", "plum", "stone"];
    public static FrameworkElement Folders(Window owner)
    {
        string? folder = null; var name = Ui.Text("No folder chosen", 14, Theme.Dim); var note = Ui.Text("", 13, Theme.Dim); note.TextWrapping = TextWrapping.Wrap; var g = new StackPanel { Margin = new(-2), IsEnabled = false, Opacity = .45 }; WrapPanel marked = new(), plain = new(); g.Children.Add(marked); g.Children.Add(plain); var scale = VisualTreeHelper.GetDpi(owner).DpiScaleX;
        void Do(Action a, string done) { try { a(); note.Text = done; } catch (Exception e) { note.Text = e.Message; Log.Write("Folder look: " + e.Message); } }
        foreach (var f in Directory.Exists(FolderLook.Icons) ? Directory.GetFiles(FolderLook.Icons, "*.ico").OrderBy(f => Array.IndexOf(Plain, Path.GetFileNameWithoutExtension(f))).ThenBy(f => f).ToArray() : [])
        {
            var im = new Image { Width = 48, Height = 48, Source = Ico(f, 48 * scale) }; var n = Path.GetFileNameWithoutExtension(f); var b = Ui.Btn(im, () => { if (folder != null) Do(() => FolderLook.Apply(folder, f), "Done. Explorer can take a moment to show it."); }, pad: new(6), name: char.ToUpper(n[0]) + n[1..]); b.Margin = new(2); (Plain.Contains(n) ? plain : marked).Children.Add(b);
        }
        var pick = Ui.Btn("Choose a folder", () =>
        {
            var d = new Microsoft.Win32.OpenFolderDialog { Title = "Choose a folder to change" }; if (d.ShowDialog(owner) != true) return; var why = FolderLook.Problem(d.FolderName);
            note.Text = why ?? "Now pick a look."; folder = why == null ? d.FolderName : null; name.Text = why == null ? d.FolderName : "No folder chosen"; g.IsEnabled = why == null; g.Opacity = why == null ? 1 : .45;
        }, Theme.Soft);
        var back = Ui.Btn("Put the old icon back", () => { if (folder == null) note.Text = "Choose the folder first."; else { bool known = true; Do(() => { if (!FolderLook.CanUndo(folder)) throw new InvalidOperationException("Ledge has not changed this folder."); known = FolderLook.Undo(folder); }, "The old icon is back."); if (!known) note.Text = "Ledge’s icon is off. An icon this folder had before is not known."; } }, Theme.Soft);
        return Ui.Col(12, Ui.Row(8, pick, back), name, g, note);
    }
}
