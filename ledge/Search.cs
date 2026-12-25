using System.Data.OleDb;
using System.Diagnostics;
using System.Globalization;
using System.Reflection;
using System.Text.RegularExpressions;
namespace Ledge;

static class AppIndex
{
    public static List<(string name, string id)> Apps = new(); static DateTime read; static int reading;
    /// <summary>The same list Start shows, desktop and Store apps together. Read again when search opens, so new apps turn up.</summary>
    public static void Fresh()
    {
        if (DateTime.Now - read < TimeSpan.FromMinutes(5) || Interlocked.Exchange(ref reading, 1) == 1) return;
        var t = new Thread(() =>
        {
            try
            {
                object Get(object o, string n, BindingFlags f = BindingFlags.GetProperty, params object[] a) => o.GetType().InvokeMember(n, f, null, o, a)!;
                var shell = Activator.CreateInstance(Type.GetTypeFromProgID("Shell.Application")!)!;
                var l = new List<(string, string)>();
                foreach (var i in (System.Collections.IEnumerable)Get(Get(shell, "NameSpace", BindingFlags.InvokeMethod, "shell:AppsFolder"), "Items", BindingFlags.InvokeMethod)) l.Add(((string)Get(i, "Name"), (string)Get(i, "Path")));
                Apps = l; read = DateTime.Now;
            }
            catch (Exception e) { Log.Write("App list: " + e.Message); } finally { reading = 0; }
        }) { IsBackground = true };
        t.SetApartmentState(ApartmentState.STA); t.Start();
    }
}

/// <summary>One line in search. Back means nothing new opens, so the window you were in gets the keyboard back.</summary>
record Hit(string Title, string Hint, Action Run, string? IconKey = null, string Glyph = "\uE721", bool Big = false, bool Back = false);

static class Search
{
    public static event Action<TimeSpan>? Timer; public static event Action? OpenSettings; public static event Action<string>? Panel;
    static void Open(string s) { try { Process.Start(new ProcessStartInfo(s) { UseShellExecute = true }); } catch (Exception e) { Log.Write($"Could not open {s}: {e.Message}"); } }

    static readonly (string, string, string)[] Panels = [("Quick controls", "controls", "\uE767"), ("Tray icons", "tray", "\uE70D"), ("Calendar", "clock", "\uE787"), ("Memory and graphics", "pc", "\uE950")];
    static readonly (string n, string u)[] Pages =
    {
        ("Display settings", "display"), ("Sound settings", "sound"), ("Bluetooth and devices", "bluetooth"), ("Wi-Fi settings", "network-wifi"), ("Network settings", "network"), ("Windows Update", "windowsupdate"),
        ("Installed apps", "appsfeatures"), ("Startup apps", "startupapps"), ("Default apps", "defaultapps"), ("Background and wallpaper", "personalization-background"), ("Colours and dark mode", "colors"), ("Taskbar settings", "taskbar"),
        ("Notifications", "notifications"), ("Focus", "quiethours"), ("Power and sleep", "powersleep"), ("Storage", "storagesense"), ("Mouse settings", "mousetouchpad"), ("Keyboard settings", "typing"), ("Date and time", "dateandtime"), ("Language", "regionlanguage"),
        ("Game Mode", "gaming-gamemode"), ("Graphics settings", "display-advancedgraphics"), ("Night light", "nightlight"), ("Privacy and security", "privacy"), ("Accounts", "yourinfo"), ("About this PC", "about"), ("Printers", "printers"), ("VPN", "network-vpn")
    };

    public static List<Hit> Quick(string q, Settings set)
    {
        q = q.Trim(); var l = new List<Hit>();
        if (q.Length == 0) return AppIndex.Apps.Where(a => set.Pins.Contains(a.id)).Take(5).Select(App).ToList();
        if (Sum(q) is { } n) { var s = n.ToString("#,0.########", CultureInfo.CurrentCulture); l.Add(new(s, "Copy answer", () => { try { Clipboard.SetText(n.ToString(CultureInfo.CurrentCulture)); } catch { } }, Glyph: "\uE8EF", Big: true, Back: true)); }
        if (Regex.Match(q, @"^(timer|focus)\s+(\d{1,3})\s*(s|sec|seconds?|m|min|minutes?|h|hours?)?$", RegexOptions.IgnoreCase) is { Success: true } m && int.Parse(m.Groups[2].Value) is > 0 and var v)
        {
            var u = m.Groups[3].Value.ToLower(); var t = u.StartsWith('s') ? TimeSpan.FromSeconds(v) : u.StartsWith('h') ? TimeSpan.FromHours(v) : TimeSpan.FromMinutes(v);
            var word = u.StartsWith('s') ? "second" : u.StartsWith('h') ? "hour" : "minute"; l.Add(new($"Start a {v} {word} timer", "Enter", () => Timer?.Invoke(t), Glyph: "\uE916", Back: true));
        }
        l.AddRange(AppIndex.Apps.Select(a => (a, s: Score(a.name, q))).Where(x => x.s > 0).OrderByDescending(x => x.s).ThenBy(x => x.a.name.Length).Take(5).Select(x => App(x.a)));
        void Cmd(string name, string hint, Action run, string glyph, bool back = false) { if (q.Length > 1 && Score(name, q) > 0) l.Add(new(name, hint, run, Glyph: glyph, Back: back)); }
        foreach (var (name, id, glyph) in Panels) Cmd(name, "In the bar", () => Panel?.Invoke(id), glyph, true);
        Cmd("Ledge settings", "Open", () => OpenSettings?.Invoke(), "\uE713");
        Cmd("Lock", "This PC", () => Native.LockWorkStation(), "\uE72E", true);
        Cmd("Sleep", "This PC", () => Native.SetSuspendState(false, false, false), "\uE708", true);
        Cmd("Restart", "Closes everything", () => Ask("Restart this PC now? Unsaved work in open apps could be lost.", "/r /t 0"), "\uE777");
        Cmd("Shut down", "Closes everything", () => Ask("Shut down this PC now? Unsaved work in open apps could be lost.", "/s /t 0"), "\uE7E8");
        Cmd("Windows Start menu", "Open", () => { Native.keybd_event(0x5B, 0, 0, 0); Native.keybd_event(0x5B, 0, 2, 0); }, "\uE782");
        l.AddRange(Pages.Where(p => q.Length > 1 && Score(p.n, q) > 0).Take(3).Select(p => new Hit(p.n, "Settings", () => Open("ms-settings:" + p.u), Glyph: "\uE713")));
        return l;
    }
    static void Ask(string text, string args) { if (MessageBox.Show(text, "Ledge", MessageBoxButton.OKCancel, MessageBoxImage.None, MessageBoxResult.Cancel) == MessageBoxResult.OK) Process.Start(new ProcessStartInfo("shutdown", args) { CreateNoWindow = true }); }
    public static Hit Web(string q) => new($"Search the web for “{q}”", "Browser", () => Open("https://www.google.com/search?q=" + Uri.EscapeDataString(q)), Glyph: "\uE774");
    static Hit App((string name, string id) a) => new(a.name, "App", () => Windows_.Launch(a.id), a.id);

    static int Score(string name, string q)
    {
        if (name.StartsWith(q, StringComparison.CurrentCultureIgnoreCase)) return 4;
        if (name.Contains(" " + q, StringComparison.CurrentCultureIgnoreCase)) return 3;
        if (q.Length > 1 && string.Concat(name.Split(' ', StringSplitOptions.RemoveEmptyEntries).Select(w => w[0])).StartsWith(q, StringComparison.CurrentCultureIgnoreCase)) return 2;
        return q.Length > 2 && name.Contains(q, StringComparison.CurrentCultureIgnoreCase) ? 1 : 0;
    }

    static FileList own = new(); static DateTime listed; static int listing; static bool noIndex;
    /// <summary>Lists file names in the chosen folders, in the background and at most every ten minutes.</summary>
    static void ListOwn(Settings set)
    {
        if (DateTime.Now - listed < TimeSpan.FromMinutes(10) || Interlocked.Exchange(ref listing, 1) == 1) return;
        var t = new Thread(() =>
        {
            try { var l = new FileList(); foreach (var f in set.SearchFolders.ToArray()) l.Add(f); l.Done(); own = l; l = null; Memory.Tidy(); }
            catch (Exception e) { Log.Write("File list: " + e.Message); } // an error that leaves a thread like this one would end Ledge
            finally { listed = DateTime.Now; listing = 0; }
        }) { IsBackground = true, Priority = ThreadPriority.Lowest }; t.Start();
    }
    /// <summary>Call when search opens, so the list is ready by the time someone types.</summary>
    public static void Warm(Settings set)
    {
        AppIndex.Fresh();
        if (!noIndex) try { using var k = Microsoft.Win32.Registry.LocalMachine.OpenSubKey(@"SYSTEM\CurrentControlSet\Services\WSearch"); noIndex = k?.GetValue("Start") is 4 or null; } catch { }
        if (noIndex) ListOwn(set);
    }

    /// <summary>File names from Windows' own search index, or from our list when that service is off.</summary>
    public static List<Hit> Files(string q)
    {
        if (noIndex)
        {
            var w = q.Split(' ', StringSplitOptions.RemoveEmptyEntries); if (q.Trim().Length < 3) return new();
            return own.Find(w).Select(p => new Hit(Path.GetFileName(p), Path.GetFileName(Path.GetDirectoryName(p)) ?? "File", () => Open(p), p)).ToList();
        }
        var l = new List<Hit>(); if (q.Trim().Length < 3) return l;
        try
        {
            var s = Regex.Replace(q.Trim(), @"[%_\[\]""']", "");
            if (s.Length < 3) return l;
            using var c = new OleDbConnection("Provider=Search.CollatorDSO;Extended Properties='Application=Windows';"); c.Open();
            using var cmd = new OleDbCommand($"SELECT TOP 4 System.ItemNameDisplay, System.ItemPathDisplay FROM SystemIndex WHERE SCOPE='file:' AND System.FileName LIKE '%{s}%' ORDER BY System.DateModified DESC", c) { CommandTimeout = 3 };
            using var r = cmd.ExecuteReader();
            while (r.Read()) if (r[1] is string p) l.Add(new(r[0] as string ?? Path.GetFileName(p), Path.GetFileName(Path.GetDirectoryName(p)) ?? "File", () => Open(p), p));
        }
        catch (Exception e) { noIndex = true; Log.Write("Windows Search did not answer, using Ledge's own list: " + e.Message); }
        return l;
    }

    /// <summary>Works out sums such as 18% of 240, 12*(3+4) or 2^10. Null when the text is not a sum.</summary>
    public static double? Sum(string t)
    {
        // 1,5 is one and a half in much of the world, and 1.200 is twelve hundred there. Marks that fit neither reading give no answer, never a wrong one.
        var f = CultureInfo.CurrentCulture.NumberFormat;
        if (f.NumberDecimalSeparator == ",") { if (f.NumberGroupSeparator == ".") t = Regex.Replace(t, @"(?<![\d.,])[1-9]\d{0,2}(\.\d{3})+(?![\d.])", m => m.Value.Replace(".", "")); t = t.Replace(',', '.'); }
        else t = Regex.Replace(t, @"(?<=\d),(?=\d{2,3}(\D|$))", "");
        t = t.Replace('×', '*').Replace('÷', '/').Trim().TrimEnd('=').Trim();
        t = Regex.Replace(t, @"(?<=\d)\s*x\s*(?=\d)", "*");
        if (!Regex.IsMatch(t, @"\d") || !Regex.IsMatch(t, @"^[\d\s.+\-*/^()%]+(of[\d\s.+\-*/^()%]+)?$") || !Regex.IsMatch(t.TrimStart('-'), @"[+\-*/^%]")) return null;
        t = Regex.Replace(t.Replace("of", "*"), @"\s", ""); int i = 0;
        double Atom()
        {
            if (i < t.Length && t[i] == '-') { i++; return -Pow(); }
            if (i < t.Length && t[i] == '+') { i++; return Pow(); }
            double v;
            if (i < t.Length && t[i] == '(') { i++; v = Add(); if (i >= t.Length || t[i++] != ')') throw new FormatException(); }
            else { int s = i; while (i < t.Length && (char.IsDigit(t[i]) || t[i] == '.')) i++; v = double.Parse(t[s..i], CultureInfo.InvariantCulture); }
            while (i < t.Length && t[i] == '%') { i++; v /= 100; }
            return v;
        }
        double Pow() { var v = Atom(); if (i < t.Length && t[i] == '^') { i++; return Math.Pow(v, Pow()); } return v; }
        double Mul() { var v = Pow(); while (i < t.Length && t[i] is '*' or '/') { var o = t[i++]; var b = Pow(); v = o == '*' ? v * b : v / b; } return v; }
        double Add() { var v = Mul(); while (i < t.Length && t[i] is '+' or '-') { var o = t[i++]; var b = Mul(); v = o == '+' ? v + b : v - b; } return v; }
        try { var r = Add(); return i == t.Length && double.IsFinite(r) ? Math.Round(r, 10) : null; } catch { return null; }
    }
}
