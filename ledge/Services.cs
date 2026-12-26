using System.Diagnostics;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Windows.Media.Imaging;
using Windows.Media.Control;
using Windows.UI.Notifications;
using Windows.UI.Notifications.Management;
namespace Ledge;

/// <summary>What is playing, from any app that tells Windows.</summary>
class Media
{
    GlobalSystemMediaTransportControlsSessionManager? mgr; string key = ""; bool busy; byte[]? cover; DateTime until, hold; bool want;
    public string Title = "", Artist = ""; public bool Playing, Has; public ImageSource? Art;
    public TimeSpan Pos, Len;
    public async Task Poll()
    {
        if (busy) return; busy = true;
        try
        {
            mgr ??= await GlobalSystemMediaTransportControlsSessionManager.RequestAsync();
            var s = mgr.GetCurrentSession();
            if (s == null) { Has = Playing = false; key = ""; return; }
            bool late = Settle(s.GetPlaybackInfo().PlaybackStatus == GlobalSystemMediaTransportControlsSessionPlaybackStatus.Playing, DateTime.UtcNow);
            var t = s.GetTimelineProperties(); Len = t.EndTime - t.StartTime;
            if (!late) Pos = t.Position + (Playing && t.LastUpdatedTime.Year > 2000 ? DateTimeOffset.Now - t.LastUpdatedTime : TimeSpan.Zero);
            if (Pos > Len) Pos = Len;
            var p = await s.TryGetMediaPropertiesAsync();
            Has = !string.IsNullOrWhiteSpace(p?.Title); if (!Has) return;
            var k = p!.Title + "|" + p.Artist + "|" + (p.Thumbnail != null);
            if (k == key && DateTime.UtcNow > until) return;
            if (k != key) { key = k; hold = default; Title = p.Title; Artist = p.Artist; Art = null; cover = null; until = DateTime.UtcNow.AddSeconds(10); } // browsers send the title first and the cover a moment later
            if (p.Thumbnail != null)
            {
                using var ras = await p.Thumbnail.OpenReadAsync(); using var st = ras.AsStreamForRead(); var ms = new MemoryStream(); await st.CopyToAsync(ms);
                var got = ms.ToArray(); if (cover != null && got.AsSpan().SequenceEqual(cover)) return; cover = got; ms.Position = 0;
                var b = new BitmapImage(); b.BeginInit(); b.CacheOption = BitmapCacheOption.OnLoad; b.DecodePixelWidth = 160; b.StreamSource = ms; b.EndInit(); b.Freeze(); Art = b;
            }
        }
        catch (Exception e) { if (key != "error") Log.Write("Song info: " + e.Message); key = "error"; }
        finally { busy = false; }
    }
    /// <summary>Takes over what the app reports, unless the button was just pressed and the app has not caught up. True while waiting for it.</summary>
    public bool Settle(bool on, DateTime now) { if (now < hold && on != want) return true; hold = default; Playing = on; return false; }
    /// <summary>Shows the new state at once. Browsers report it up to a second later.</summary>
    public void Expect(DateTime now) { want = Playing = !Playing; hold = now.AddSeconds(2); }
    public async void Do(string what)
    {
        try
        {
            var s = mgr?.GetCurrentSession(); if (s == null) return;
            if (what != "play") hold = default; if (what == "next") await s.TrySkipNextAsync(); else if (what == "prev") await s.TrySkipPreviousAsync(); else { Expect(DateTime.UtcNow); if (!await s.TryTogglePlayPauseAsync()) hold = default; }
            await Task.Delay(250); await Poll();
        }
        catch (Exception e) { Log.Write("Song control: " + e.Message); }
    }
}

/// <summary>Memory and graphics readings straight from Windows, so any maker's card works and no driver library is loaded.</summary>
unsafe class Stats
{
    [StructLayout(LayoutKind.Sequential)] struct Adapter { public uint H, Low; public int High; public uint Sources; public int Precise; }
    [StructLayout(LayoutKind.Sequential)] struct Enum2 { public uint Count; public Adapter* List; }
    [StructLayout(LayoutKind.Sequential)] struct Query { public uint H; public int Type; public void* Data; public uint Size; }
    [StructLayout(LayoutKind.Sequential)] struct Segments { public ulong Video, System, Shared; }
    [StructLayout(LayoutKind.Sequential)] struct Perf { public uint Index; public ulong Freq, MaxFreq, MaxFreqOc, Bandwidth, Pcie; public uint Fan, Power, Temperature; public byte State; }
    [StructLayout(LayoutKind.Sequential)] struct Close { public uint H; }
    [StructLayout(LayoutKind.Explicit, Size = 16)] struct Value { [FieldOffset(0)] public uint Status; [FieldOffset(8)] public long Large; }
    [DllImport("gdi32.dll")] static extern int D3DKMTEnumAdapters2(ref Enum2 e);
    [DllImport("gdi32.dll")] static extern int D3DKMTQueryAdapterInfo(ref Query q);
    [DllImport("gdi32.dll")] static extern int D3DKMTCloseAdapter(ref Close c);
    [DllImport("pdh.dll", CharSet = CharSet.Unicode)] static extern int PdhOpenQueryW(string? s, IntPtr u, out IntPtr q);
    [DllImport("pdh.dll", CharSet = CharSet.Unicode)] static extern int PdhAddEnglishCounterW(IntPtr q, string p, IntPtr u, out IntPtr c);
    [DllImport("pdh.dll")] static extern int PdhCloseQuery(IntPtr q);
    [DllImport("pdh.dll")] static extern int PdhCollectQueryData(IntPtr q);
    [DllImport("pdh.dll")] static extern int PdhGetFormattedCounterValue(IntPtr c, uint f, IntPtr t, out Value v);
    uint card; IntPtr query, counter; bool tried, had; int misses; DateTime again;
    /// <summary>Gpu: there is a card to show. Known: the last reading worked.</summary>
    public bool Gpu, Known; public double VramUsed, VramTotal, RamUsed, RamTotal; public uint RamPct, Temp;

    static bool Ask<T>(uint h, int type, ref T data) where T : unmanaged { fixed (T* p = &data) { var q = new Query { H = h, Type = type, Data = p, Size = (uint)sizeof(T) }; return D3DKMTQueryAdapterInfo(ref q) == 0; } }
    /// <summary>Finds the card with the most memory of its own. Only runs when a graphics reading is shown.</summary>
    public void UseGpu()
    {
        if (tried) return; tried = true;
        try
        {
            var list = stackalloc Adapter[16]; var e = new Enum2 { Count = 16, List = list }; if (D3DKMTEnumAdapters2(ref e) != 0) return;
            ulong most = 0; Adapter best = default;
            for (int i = 0; i < e.Count; i++)
            {
                var s = new Segments(); bool better = Ask(list[i].H, 3, ref s) && s.Video > most; var drop = better ? best.H : list[i].H;
                if (better) { most = s.Video; best = list[i]; } if (drop != 0) { var c = new Close { H = drop }; D3DKMTCloseAdapter(ref c); }
            }
            if (most < 256UL << 20) return; card = best.H; VramTotal = most / G;
            Gpu = PdhOpenQueryW(null, 0, out query) == 0 && PdhAddEnglishCounterW(query, $@"\GPU Adapter Memory(luid_0x{best.High:X8}_0x{best.Low:X8}_phys_0)\Dedicated Usage", 0, out counter) == 0;
            if (Gpu) had = true; else if (!had) Log.Write("Graphics memory reading unavailable.");
        }
        catch (Exception x) { Log.Write("Graphics readings: " + x.Message); }
    }
    const double G = 1024.0 * 1024 * 1024;
    public void Poll()
    {
        var m = new Native.MEMORYSTATUSEX { len = (uint)Marshal.SizeOf<Native.MEMORYSTATUSEX>() };
        if (Native.GlobalMemoryStatusEx(ref m)) { RamPct = m.load; RamTotal = m.total / G; RamUsed = (m.total - m.avail) / G; }
        if (!had) return;
        if (PdhCollectQueryData(query) == 0 && PdhGetFormattedCounterValue(counter, 0x400, 0, out var v) == 0) { VramUsed = v.Large / G; Known = true; misses = 0; }
        else if (++misses >= 5) // a new graphics driver gives the card a new number, so look for it again
        {
            Known = false; if (DateTime.UtcNow < again) return; again = DateTime.UtcNow.AddSeconds(30);
            if (query != 0) PdhCloseQuery(query); query = 0; var c = new Close { H = card }; if (card != 0) D3DKMTCloseAdapter(ref c); card = 0; tried = false; UseGpu(); Gpu = true; return;
        }
        var p = new Perf(); if (Ask(card, 62, ref p)) Temp = (p.Temperature + 5) / 10;
    }
}

/// <summary>Asks a local ComfyUI server what it is doing. It gives no percentage, so progress is estimated from past renders.</summary>
class Renders(Settings set)
{
    static readonly HttpClient http = new() { Timeout = TimeSpan.FromSeconds(2) };
    string? id; DateTime start; double typical; bool busy, old; DateTime next, heard = DateTime.UtcNow;
    public bool Running; public int Waiting;
    public TimeSpan Elapsed => Running ? DateTime.UtcNow - start : TimeSpan.Zero;
    /// <summary>0 to 97, or -1 when there are no past renders to compare with.</summary>
    public double Percent => typical <= 0 ? -1 : Math.Min(97, Elapsed.TotalSeconds / typical * 100);
    public string Left
    {
        get
        {
            if (typical <= 0) return $"{(int)Elapsed.TotalMinutes} min so far";
            var s = typical - Elapsed.TotalSeconds;
            return s < 0 ? "Longer than usual" : s < 90 ? "About a minute left" : $"About {Math.Round(s / 60)} min left";
        }
    }
    public async Task Poll()
    {
        if (busy || DateTime.UtcNow < next) return; busy = true;
        if (DateTime.UtcNow - next > TimeSpan.FromMinutes(1)) heard = DateTime.UtcNow; // not asked for a while, as during a game, is not the same as no answer
        try
        {
            (var now, Waiting) = await Queue(); heard = DateTime.UtcNow; if (now == null) { Running = false; id = null; next = heard.AddSeconds(3); return; }
            if (now != id) { bool wasIdle = id == null; id = now; start = DateTime.UtcNow; await Begin(now, wasIdle); }
            Running = true; next = DateTime.UtcNow.AddSeconds(3);
        }
        catch { Running = false; id = null; Waiting = 0; next = DateTime.UtcNow.AddSeconds(DateTime.UtcNow - heard < TimeSpan.FromMinutes(5) ? 8 : 60); } // most PCs have no ComfyUI, so ask less often after a while
        finally { busy = false; }
    }
    /// <summary>The running job and how many wait. The short job list is tried first, because /queue sends every waiting job's whole workflow along.</summary>
    async Task<(string? id, int waiting)> Queue()
    {
        if (!old)
        {
            using var r = await http.GetAsync(set.RenderUrl + "/api/jobs?status=in_progress,pending");
            if (r.StatusCode == System.Net.HttpStatusCode.NotFound) old = true; // an older ComfyUI
            else
            {
                r.EnsureSuccessStatusCode(); using var j = JsonDocument.Parse(await r.Content.ReadAsStringAsync()); string? run = null; int wait = 0;
                foreach (var x in j.RootElement.GetProperty("jobs").EnumerateArray()) switch (x.GetProperty("status").GetString()) { case "in_progress": run ??= x.GetProperty("id").GetString(); break; case "pending": wait++; break; }
                return (run, wait);
            }
        }
        using var q = JsonDocument.Parse(await http.GetStringAsync(set.RenderUrl + "/queue")); var now = q.RootElement.GetProperty("queue_running");
        return (now.GetArrayLength() == 0 ? null : now[0][1].GetString(), q.RootElement.GetProperty("queue_pending").GetArrayLength());
    }
    async Task Begin(string? job, bool wasIdle)
    {
        typical = 0; double lastEnd = 0, made = 0; var took = new List<double>();
        try
        {
            string list; try { list = await http.GetStringAsync(set.RenderUrl + "/api/jobs?status=completed,failed,cancelled,in_progress&limit=50"); }
            catch (HttpRequestException) { list = await http.GetStringAsync(set.RenderUrl + "/api/jobs?status=completed,in_progress&limit=20"); } // a ComfyUI that does not know "cancelled"
            using var j = JsonDocument.Parse(list);
            foreach (var x in j.RootElement.GetProperty("jobs").EnumerateArray())
            {
                double? N(string n) => x.TryGetProperty(n, out var v) && v.ValueKind == JsonValueKind.Number ? v.GetDouble() : null;
                if (N("execution_end_time") is { } b) { lastEnd = Math.Max(lastEnd, b); if (x.GetProperty("status").GetString() == "completed" && N("execution_start_time") is { } a && b - a > 30_000) took.Add((b - a) / 1000); }
                if (wasIdle && x.GetProperty("id").GetString() == job && N("create_time") is { } c) made = c;
            }
            // The running job is newer than every finished one, so it comes first in the list. In a batch it really began when the one before it ended.
            if (made > 0) { var t = DateTimeOffset.FromUnixTimeMilliseconds((long)Math.Max(made, lastEnd)).UtcDateTime; if (t < DateTime.UtcNow && DateTime.UtcNow - t < TimeSpan.FromHours(6)) start = t; }
        }
        catch { }
        if (took.Count == 0) try
        {
            var lines = await File.ReadAllLinesAsync(set.RenderLog); int col = Array.IndexOf(lines[0].TrimStart('\uFEFF').Split(','), "total_s");
            // Quoted quality names hold commas, so drop quoted text before splitting.
            took = lines.Skip(1).TakeLast(12).Select(l => Regex.Replace(l, "\"[^\"]*\"", "x").Split(',')).Where(c => c.Length > col && col >= 0).Select(c => double.TryParse(c[col], CultureInfo.InvariantCulture, out var v) ? v : 0).Where(v => v > 30).ToList();
        }
        catch { }
        if (took.Count > 0) { took.Sort(); typical = took[took.Count / 2]; }
    }
}

/// <summary>Uses an optional outside tool that closes background apps. It always lists the apps first; closing needs a click.</summary>
class DeepWork(Settings set)
{
    public bool Available => File.Exists(set.DeepWorkPython) && File.Exists(set.DeepWorkScript);
    public record Plan(string[] Apps, double Gb);
    async Task<JsonElement> Run(params string[] args)
    {
        var i = new ProcessStartInfo(set.DeepWorkPython) { UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, StandardOutputEncoding = System.Text.Encoding.UTF8 };
        i.Environment["PYTHONIOENCODING"] = "utf-8";
        i.ArgumentList.Add(set.DeepWorkScript); foreach (var a in args) i.ArgumentList.Add(a);
        using var p = Process.Start(i)!; var o = await p.StandardOutput.ReadToEndAsync(); await p.WaitForExitAsync();
        return JsonDocument.Parse(o).RootElement.Clone();
    }
    public async Task<bool> Active() => (await Run("status")).GetProperty("deepwork").GetProperty("active").GetBoolean();
    public async Task<Plan> Preview()
    {
        var r = await Run("deepwork", "on", "--dry-run");
        return new(r.GetProperty("apps").EnumerateArray().Select(a => Nice(a.GetProperty("name").GetString()!)).Distinct().ToArray(), r.GetProperty("would_free_gb").GetDouble());
    }
    public Task Close() => Run("deepwork", "on", "--confirmed");
    public Task Reopen() => Run("deepwork", "off");
    static string Nice(string n) { n = n.Replace("python: ", "").Replace(".exe", ""); return n.Length == 0 ? n : char.ToUpper(n[0]) + n[1..]; }
}

/// <summary>Finds a sign-in code in new Windows notifications. Off until turned on in Settings; nothing is stored or sent.</summary>
class LoginCodes
{
    readonly HashSet<uint> seen = new(); bool primed, busy, stopped;
    public string? Code; public DateTime At;
    static readonly Regex Word = new(@"\b(code|otp|passcode|verification|verify|one[- ]time|2fa|sign[- ]?in|log[- ]?in)\b", RegexOptions.IgnoreCase);
    static readonly Regex Num = new(@"(?<![\d.,$₹€£#/])(?<!\d-)(\d{3}[ -]\d{3}|\d{4,8})(?![\d.,/-]*\d)");
    public static string? Find(string t) => Word.IsMatch(t) && Num.Match(t) is { Success: true } m ? m.Value : null;
    /// <summary>A text message's first line can be just the sender's number, so a line without letters counts only when it is nothing but a code, and first of all when the line above it speaks of one.</summary>
    internal static string? Pick(List<string> lines) => lines.Where((t, i) => i > 0 && Only(t) && Word.IsMatch(lines[i - 1])).Select(t => Num.Match(t).Value).FirstOrDefault()
        ?? Find(string.Join(" ", lines.Where(t => t.Any(char.IsLetter)))) ?? Find(string.Join(" ", lines.Where(t => t.Any(char.IsLetter) || Only(t))));
    static bool Only(string t) => Num.Match(t) is { Success: true } m && !t.Contains('+') && !t.Remove(m.Index, m.Length).Any(char.IsLetterOrDigit);
    public static async Task<bool> Allow() { try { return await UserNotificationListener.Current.RequestAccessAsync() == UserNotificationListenerAccessStatus.Allowed; } catch (Exception e) { Log.Write("Notification access: " + e.Message); return false; } }
    public void Reset() { primed = stopped = false; Code = null; seen.Clear(); }
    public async Task Poll()
    {
        if (Code != null && DateTime.UtcNow - At > TimeSpan.FromSeconds(60)) Code = null;
        if (busy || stopped) return; busy = true;
        try
        {
            var l = UserNotificationListener.Current;
            if (l.GetAccessStatus() != UserNotificationListenerAccessStatus.Allowed) { stopped = true; Log.Write("Login codes: Windows has not allowed notification access."); return; }
            foreach (var n in await l.GetNotificationsAsync(NotificationKinds.Toast))
            {
                if (!seen.Add(n.Id) || !primed || DateTimeOffset.Now - n.CreationTime > TimeSpan.FromMinutes(2)) continue; // old ones wait in the list after a game
                var b = n.Notification.Visual.GetBinding(KnownNotificationBindings.ToastGeneric); if (b == null) continue;
                if (Pick(b.GetTextElements().Select(t => t.Text).ToList()) is { } c) { Code = c; At = DateTime.UtcNow; }
            }
            primed = true;
        }
        catch (Exception e) { stopped = true; Log.Write("Login codes stopped: " + e.Message); }
        finally { busy = false; }
    }
}

static class Sound
{
    [ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class Enumerator { }
    [ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IEnum { [PreserveSig] int A(int f, uint s, out IntPtr c); [PreserveSig] int GetDefault(int flow, int role, out IDevice d); }
    [ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IDevice { [PreserveSig] int Activate(ref Guid iid, int ctx, IntPtr p, [MarshalAs(UnmanagedType.IUnknown)] out object o); }
    [ComImport, Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IVol
    {
        [PreserveSig] int R(IntPtr n); [PreserveSig] int U(IntPtr n); [PreserveSig] int Cc(out uint c);
        [PreserveSig] int SetDb(float v, IntPtr g); [PreserveSig] int Set(float v, IntPtr g); [PreserveSig] int GetDb(out float v); [PreserveSig] int Get(out float v);
        [PreserveSig] int ScDb(uint c, float v, IntPtr g); [PreserveSig] int Sc(uint c, float v, IntPtr g); [PreserveSig] int GcDb(uint c, out float v); [PreserveSig] int Gc(uint c, out float v);
        [PreserveSig] int SetMute([MarshalAs(UnmanagedType.Bool)] bool m, IntPtr g); [PreserveSig] int GetMute([MarshalAs(UnmanagedType.Bool)] out bool m);
    }
    /// <summary>False with no speakers or headphones connected.</summary>
    public static bool Any => Use(_ => true, false);
    static T Use<T>(Func<IVol, T> f, T none)
    {
        object? e = null, o = null; IDevice? d = null;
        try
        {
            e = new Enumerator(); if (((IEnum)e).GetDefault(0, 1, out d) != 0) return none;
            var iid = typeof(IVol).GUID; if (d.Activate(ref iid, 23, IntPtr.Zero, out o) != 0) return none;
            return f((IVol)o);
        }
        catch (Exception x) { Log.Write("Volume: " + x.Message); return none; }
        finally { foreach (var c in new[] { o, d, e }) if (c != null) Marshal.ReleaseComObject(c); } // asked every 2 seconds, so not left for the collector
    }
    public static double Level { get => Use(v => { v.Get(out var f); return (double)f * 100; }, 0); set => Use(v => v.Set((float)Math.Clamp(value / 100, 0, 1), IntPtr.Zero), 0); }
    /// <summary>The speaker symbol for how loud it is now, crossed out when nothing would be heard.</summary>
    public static string Sign => Use(v => { v.GetMute(out var m); v.Get(out var f); return Sign_(m, f); }, "\uE74F");
    internal static string Sign_(bool muted, float level) => muted ? "\uE74F" : level < .005f ? "\uE992" : level < .34f ? "\uE993" : level < .67f ? "\uE994" : "\uE995";
    public static bool Muted { get => Use(v => { v.GetMute(out var m); return m; }, false); set => Use(v => v.SetMute(value, IntPtr.Zero), 0); }
}

/// <summary>Whether this PC is on Wi-Fi, on a cable or offline. Windows says when that changes, so nothing is asked in between.</summary>
static class Net
{
    static string? sign; static int turn, seen = -1; // a change that comes while looking is not lost
    static Net() { try { Windows.Networking.Connectivity.NetworkInformation.NetworkStatusChanged += _ => Interlocked.Increment(ref turn); } catch (Exception e) { Log.Write("Network changes: " + e.Message); } }
    public static string Sign { get { int t = Volatile.Read(ref turn); if (sign == null || seen != t) { sign = Look(); seen = t; } return sign; } }
    static string Look()
    {
        try
        {
            var p = Windows.Networking.Connectivity.NetworkInformation.GetInternetConnectionProfile();
            // A VPN is neither Wi-Fi nor cable, so show the real connection under it.
            if (p?.NetworkAdapter?.IanaInterfaceType is not (null or 6 or 71 or 243 or 244)) p = Windows.Networking.Connectivity.NetworkInformation.GetConnectionProfiles().Where(x => x.NetworkAdapter?.IanaInterfaceType is 6 or 71 or 243 or 244 && x.GetNetworkConnectivityLevel() != Windows.Networking.Connectivity.NetworkConnectivityLevel.None).MaxBy(x => x.GetNetworkConnectivityLevel()) ?? p;
            return p == null ? "\uF384" : p.IsWlanConnectionProfile ? "\uE701" : p.IsWwanConnectionProfile ? "\uEC3B" : "\uE839";
        }
        catch (Exception e) { Log.Write("Network: " + e.Message); return "\uE839"; }
    }
    public static string Name(string s) => s switch { "\uF384" => "Offline", "\uE701" => "Wi-Fi", "\uEC3B" => "Mobile network", _ => "Network cable" };
}

/// <summary>Monitor brightness over the display cable. Many monitors support it; some do not.</summary>
static class Brightness
{
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)] struct PM { public IntPtr h; [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 128)] public string d; }
    [DllImport("dxva2.dll")] static extern bool GetNumberOfPhysicalMonitorsFromHMONITOR(IntPtr m, out uint n);
    [DllImport("dxva2.dll")] static extern bool GetPhysicalMonitorsFromHMONITOR(IntPtr m, uint n, [Out] PM[] a);
    [DllImport("dxva2.dll")] static extern bool DestroyPhysicalMonitors(uint n, PM[] a);
    [DllImport("dxva2.dll")] static extern bool GetMonitorBrightness(IntPtr h, out uint lo, out uint now, out uint hi);
    [DllImport("dxva2.dll")] static extern bool SetMonitorBrightness(IntPtr h, uint v);
    static readonly Lock gate = new(); static int wanted = -1;
    static T Use<T>(Func<IntPtr, T> f, T none)
    {
        lock (gate)
        {
            var m = Native.MonitorFromWindow(IntPtr.Zero, 1);
            if (!GetNumberOfPhysicalMonitorsFromHMONITOR(m, out var n) || n == 0) return none;
            var a = new PM[n]; if (!GetPhysicalMonitorsFromHMONITOR(m, n, a)) return none;
            try { return f(a[0].h); } finally { DestroyPhysicalMonitors(n, a); }
        }
    }
    public static Task<int> Get() => Task.Run(() => Use(h => GetMonitorBrightness(h, out _, out var v, out _) ? (int)v : -1, -1));
    public static async void Set(int v) { bool pending = Interlocked.Exchange(ref wanted, v) >= 0; if (pending) return; await Task.Delay(120); var w = Interlocked.Exchange(ref wanted, -1); await Task.Run(() => Use(h => SetMonitorBrightness(h, (uint)w), false)); }
}

static class Radios
{
    public static async Task<Windows.Devices.Radios.Radio?> Get(Windows.Devices.Radios.RadioKind k)
    { try { return (await Windows.Devices.Radios.Radio.GetRadiosAsync()).FirstOrDefault(r => r.Kind == k); } catch { return null; } }
    public static async Task<bool> Set(Windows.Devices.Radios.Radio r, bool on)
    { try { return await r.SetStateAsync(on ? Windows.Devices.Radios.RadioState.On : Windows.Devices.Radios.RadioState.Off) == Windows.Devices.Radios.RadioAccessStatus.Allowed; } catch (Exception e) { Log.Write("Radio: " + e.Message); return false; } }
}
