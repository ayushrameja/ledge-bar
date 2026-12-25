using System.Diagnostics;
using System.Runtime.InteropServices;
namespace Ledge;

/// <summary>Hides the Windows taskbar and, whatever happens, puts it back.</summary>
static class WindowsTaskbar
{
    /// <summary>These names exist only while a running Ledge, or a guard, holds them. They belong to one signed-in person.</summary>
    public const string One = @"Local\Ledge.One"; const string GuardName = @"Local\Ledge.Guard", BackName = @"Local\Ledge.Back";
    static int original, beats; static bool told; // told: whether the guard knows how the taskbar was set
   
    public static bool Hidden { get; private set; }
    /// <summary>Explorer's own taskbar, never the stand-in Ledge uses to receive tray icons.</summary>
    public static IntPtr Main
    {
        get { IntPtr h = 0; while ((h = Native.FindWindowEx(0, h, "Shell_TrayWnd", null)) != 0) { Native.GetWindowThreadProcessId(h, out var p); if (p != Environment.ProcessId) return h; } return 0; }
    }
    static Native.APPBARDATA Data() => new() { cbSize = Marshal.SizeOf<Native.APPBARDATA>(), hWnd = Main };
    static int State() { var d = Data(); return (int)Native.SHAppBarMessage(4, ref d); }
    static void SetState(int s) { var d = Data(); d.lParam = s; Native.SHAppBarMessage(10, ref d); }

    /// <summary>Which edge the taskbar uses now. 1 is the top, 3 the bottom.</summary>
    public static uint Edge() { var d = Data(); Native.SHAppBarMessage(5, ref d); return d.uEdge; }

    static void Show(bool on) { var h = Main; if (h != 0) Native.ShowWindowAsync(h, on ? 8 : 0); }

    /// <summary>How the taskbar was set before Ledge hid it. On disk, so a crash or a power cut can't make Ledge's own change look like yours.
    /// In your own folder and not beside the app, because that place can be replaced while Ledge runs, or shared by two people.
    /// Not in AppData, because Windows gives apps from the Store, and what they start, a private copy of that. The folder is there only while Ledge runs.</summary>
    static readonly string Note = Own();
    static string Own() { try { var d = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile, Environment.SpecialFolderOption.DoNotVerify), ".ledge"); if (Path.IsPathRooted(d)) return Path.Combine(d, "ledge.taskbar"); } catch { } return Files.Of("ledge.taskbar"); }
    static int? Saved() { try { return int.TryParse(File.ReadAllText(Note), out var s) ? s : null; } catch { return null; } }
    public static void Hide()
    {
        if (!Hidden)
        {
            original = Saved() ?? State(); try { Directory.CreateDirectory(Path.GetDirectoryName(Note)!); File.WriteAllText(Note, original.ToString()); } catch (Exception e) { Log.Write("Taskbar note: " + e.Message); }
            if (!told || !Exists(GuardName)) StartGuard();
        }
        else if (!Native.IsWindowVisible(Main)) return;
        SetState(1); Show(false); Hidden = true;
    }
    public static void KeepHidden()
    {
        if (!Hidden) return; if (++beats % 60 == 0 && !Exists(GuardName)) StartGuard();
        var h = Main; if (Native.IsWindowVisible(h) && !Native.IsHungAppWindow(h)) { SetState(1); Show(false); }
    }
    public static void Restore() { if (!Hidden) return; Hidden = false; Restore(original); }
    static void Restore(int state) { Show(true); SetState(state); try { File.Delete(Note); if (Path.GetFileName(Path.GetDirectoryName(Note)) == ".ledge") Directory.Delete(Path.GetDirectoryName(Note)!); } catch { } }

    static bool Exists(string name) { if (!Mutex.TryOpenExisting(name, out var m)) return false; m.Dispose(); return true; }
    /// <summary>
    /// A second tiny process that waits for this one to end, so a crash still brings the taskbar back.
    /// It has its own file name, and no living parent, so that ending Ledge in Task Manager does not end it too.
    /// </summary>
    static void StartGuard(bool hiding = true)
    {
        told = hiding;
        var exe = Path.Combine(AppContext.BaseDirectory, "LedgeGuard.exe"); if (!File.Exists(exe)) exe = Environment.ProcessPath!;
        var args = $"--guard {Environment.ProcessId}{(hiding ? " " + original : "")}"; Native.GetWindowThreadProcessId(Main, out var explorer);
        if (!Native.Tied || Environment.IsPrivilegedProcess || !Native.StartUnder(explorer, exe, args)) Spawn(exe, args); // under Explorer an administrator's guard would lose its rights
    }
    /// <summary>When the taskbar is left alone, the guard only waits to bring Ledge back after a cancelled shutdown.</summary>
    public static void StandBy() { if (!Exists(GuardName)) StartGuard(false); }
    static void Spawn(string exe, string args) { try { Process.Start(new ProcessStartInfo(exe, args) { UseShellExecute = false, CreateNoWindow = true })?.Dispose(); } catch (Exception e) { Log.Write("Guard did not start: " + e.Message); } }
    public static void Detach(string[] a) => Spawn(Environment.ProcessPath!, "--watch " + string.Join(' ', a));
    public static void Guard(int pid, int? state)
    {
        using var back = new EventWaitHandle(false, EventResetMode.AutoReset, BackName);
        using (new Mutex(false, GuardName)) try { using var p = Process.GetProcessById(pid); p.WaitForExit(); } catch { }
        if (back.WaitOne(0)) // Windows was shutting down. Still here half a minute later means someone cancelled it.
        { Thread.Sleep(30_000); if (!Exists(One)) Spawn(Path.Combine(AppContext.BaseDirectory, "Ledge.exe"), ""); return; }
        Thread.Sleep(300);
        // A new Ledge may have started. It takes over once it has a guard of its own; until then this one stays.
        while (Exists(One)) { if (Exists(GuardName)) return; Thread.Sleep(1000); }
        // Without the note, what Ledge passed on is used, but only when the taskbar really is hidden.
        if ((Saved() ?? (Native.IsWindowVisible(Main) ? null : state)) is { } s) Restore(s);
    }
    /// <summary>Asks the guard to start Ledge again if the shutdown that is ending it gets cancelled.</summary>
    public static void ComeBack() { try { using var e = EventWaitHandle.OpenExisting(BackName); e.Set(); } catch { } }

    /// <summary>For "Ledge.exe restore". A copy that is stuck would go on hiding the taskbar and answering in its place, so every other copy ends first.</summary>
    public static void Rescue()
    {
        int here = Process.GetCurrentProcess().SessionId;
        foreach (var name in new[] { "LedgeGuard", "Ledge" }) foreach (var p in Process.GetProcessesByName(name)) using (p)
            try { if (p.Id == Environment.ProcessId || p.SessionId != here || Native.ExePath((uint)p.Id) is not { } f || !File.Exists(Path.Combine(Path.GetDirectoryName(f)!, "Ledge.dll"))) continue; p.Kill(); p.WaitForExit(3000); }
            catch (Exception e) { Log.Write("Rescue: " + e.Message); }
        Restore(Saved() ?? 0);
    }
}

record Win(IntPtr H, string Title, string Key, string? Exe);

static class Windows_
{
    static readonly Dictionary<IntPtr, (string key, string? exe)> known = new();
    static readonly Dictionary<string, ImageSource?> icons = new();
    static readonly uint me = (uint)Environment.ProcessId;

    /// <summary>Open windows, most recently used first: the same ones Alt+Tab would list.</summary>
    public static List<Win> List()
    {
        var l = new List<Win>();
        Native.EnumWindows((h, _) =>
        {
            if (!Native.IsWindowVisible(h)) return true;
            long ex = Native.GetWindowLongPtr(h, -20);
            bool app = (ex & 0x40000) != 0;
            if ((ex & 0x80) != 0 || (!app && (Native.GetWindow(h, 4) != IntPtr.Zero || (ex & 0x08000000) != 0))) return true;
            Native.DwmGetWindowAttribute(h, 14, out int cloaked, 4); if (cloaked != 0) return true;
            var t = Native.Title(h); if (t.Length == 0) return true;
            Native.GetWindowThreadProcessId(h, out var pid); if (pid == me) return true;
            if (Native.Class(h) is "Progman" or "WorkerW") return true;
            if (!known.TryGetValue(h, out var k)) { var exe = Native.ExePath(pid); known[h] = k = (Native.AppId(h) ?? Native.ProcessAppId(pid) ?? exe ?? "pid:" + pid, exe); }
            l.Add(new(h, t, k.key, k.exe));
            return true;
        }, IntPtr.Zero);
        if (known.Count > 300) foreach (var h in known.Keys.Where(h => !Native.IsWindow(h)).ToList()) known.Remove(h);
        return l;
    }

    /// <summary>Windows by last use, with the window that owns a dialog counted too.</summary>
    public static readonly List<IntPtr> Used = new();
    public static void Use(IntPtr h) { for (int n = 0; h != 0; h = Native.GetWindow(h, 4)) { Used.Remove(h); Used.Insert(n++, h); } if (Used.Count > 100) Used.RemoveRange(100, Used.Count - 100); }
    /// <summary>The listed window that h belongs to: itself, or the window whose dialog it is.</summary>
    public static IntPtr Listed(List<Win> l, IntPtr h) { while (h != 0 && !l.Any(w => w.H == h)) h = Native.GetWindow(h, 4); return h; }

    static bool IsPath(string k) => k.Length > 2 && k[1] == ':';
    public static ImageSource? Icon(string key, string? exe, int size = 48)
    {
        var id = key + "|" + size;
        lock (icons) if (icons.TryGetValue(id, out var hit)) return hit;
        var i = (IsPath(key) ? null : Native.Icon(@"shell:AppsFolder\" + key, size)) ?? (IsPath(key) ? Native.Icon(key, size) : null) ?? (exe != null ? Native.Icon(exe, size) : null);
        lock (icons) { if (icons.Count > 300) icons.Clear(); return icons[id] = i; } // search adds one for every file it shows; pictures on screen keep their own copy
    }
    static readonly Lazy<System.Windows.Threading.Dispatcher> reader = new(() =>
    {
        System.Windows.Threading.Dispatcher d = null!; using var up = new ManualResetEventSlim();
        var t = new Thread(() => { d = System.Windows.Threading.Dispatcher.CurrentDispatcher; up.Set(); System.Windows.Threading.Dispatcher.Run(); }) { IsBackground = true, Name = "Pictures" };
        t.SetApartmentState(ApartmentState.STA); t.Start(); up.Wait(); return d;
    });
    /// <summary>
    /// Gets the pictures for files beside the bar's own thread: a program Windows has not scanned yet can take seconds to open.
    /// One lasting thread, because some pictures need this kind and each new one would leave a little behind.
    /// </summary>
    public static Task Fetch(List<Hit> l, Func<bool> wanted) => reader.Value.InvokeAsync(() => { foreach (var h in l) if (h.IconKey != null && wanted()) Icon(h.IconKey, null, 32); }).Task;
    public static void Launch(string key, string? exe = null)
    {
        try
        {
            if (IsPath(key)) Process.Start(new ProcessStartInfo(key) { UseShellExecute = true, WorkingDirectory = Path.GetDirectoryName(key) });
            else Process.Start("explorer.exe", @"shell:AppsFolder\" + key);
        }
        catch (Exception e) { Log.Write($"Could not open {key}: {e.Message}"); }
    }
    /// <summary>The title is for windows whose program can't be read, such as a protected one.</summary>
    public static string Name(string key, string? exe, string? title = null)
    {
        var a = AppIndex.Apps.FirstOrDefault(x => x.id.Equals(key, StringComparison.OrdinalIgnoreCase)).name;
        if (a != null) return a;
        var f = IsPath(key) ? key : exe;
        try { if (f != null && FileVersionInfo.GetVersionInfo(f).FileDescription is { Length: > 0 } d) return d; } catch { }
        return f == null && key.StartsWith("pid:") && title is { Length: > 0 } ? title : Path.GetFileNameWithoutExtension(f ?? key);
    }

    /// <summary>True when a game, video or presentation covers the whole main screen.</summary>
    public static bool FullScreen()
    {
        var h = Native.GetForegroundWindow(); if (Covers(h)) return true;
        if (h == 0 || Native.MonitorFromWindow(h, 2) == Native.MonitorFromWindow(0, 1)) return false;
        // You are working on another screen. What counts then is the window lying over the middle of the main one.
        var s = Native.Screen; int x = s.R / 2, y = s.B / 2;
        return Covers(List().Select(w => w.H).FirstOrDefault(w => !Native.IsIconic(w) && Native.GetWindowRect(w, out var r) && r.L <= x && x < r.R && r.T <= y && y < r.B));
    }
    public static bool Covers(IntPtr h)
    {
        if (h == IntPtr.Zero) return false;
        Native.GetWindowThreadProcessId(h, out var pid); if (pid == me) return false;
        if (Native.Class(h) is "Progman" or "WorkerW" or "Shell_TrayWnd" or "XamlExplorerHostIslandWindow" or "Windows.UI.Core.CoreWindow") return false;
        Native.DwmGetWindowAttribute(h, 14, out int cloaked, 4); if (cloaked != 0) return false;
        Native.GetWindowRect(h, out var r);
        var s = Native.Screen;
        return r.L <= s.L && r.T <= s.T && r.R >= s.R && r.B >= s.B && (Native.GetWindowLongPtr(h, -16) & 0x00C00000) != 0x00C00000;
    }
}

/// <summary>Watches for a tap of the Windows key and for Alt+Tab, on its own thread so typing is never held up.</summary>
class Keys
{
    public volatile bool Win = true, AltTab = true, SwitcherOpen;
    public event Action? WinTapped;
    public event Action<string>? Switcher; // open, last, next, prev, commit, cancel, back, or + and what was typed, then the letter on that key
    /// <summary>Simulated keys are ignored, except while testing with LEDGE_TEST_KEYS=1.</summary>
    static readonly bool testKeys = Environment.GetEnvironmentVariable("LEDGE_TEST_KEYS") == "1";
    IntPtr hook; uint tid; Native.HookProc? proc; bool alone; Thread? thread;
    // Inside the hook, Windows still reports how a key was before this press or release. Replaced only by the tests.
    internal Func<int, bool> Held = k => Native.GetAsyncKeyState(k) < 0; internal Action Nudge = Native.Nudge; internal Func<string> FrontClass = () => Native.Class(Native.GetForegroundWindow());
    /// <summary>What a key types in the app you came from, so names in any alphabet can be typed.</summary>
    uint scan; internal Func<uint, uint, string> Typed = (vk, sc) =>
    {
        var st = new byte[256]; if (Native.GetAsyncKeyState(0x10) < 0) st[0x10] = 0x80; var b = new char[8];
        int n = Native.ToUnicodeEx(vk, sc, st, b, 8, 4, Native.GetKeyboardLayout(Native.GetWindowThreadProcessId(Native.GetForegroundWindow(), out _)));
        return n > 0 && !char.IsControl(b[0]) ? new string(b, 0, n).ToLower() : "";
    };

    public bool Running => thread != null;
    public void Start()
    {
        if (thread != null) return; alone = false;
        thread = new Thread(() =>
        {
            tid = Native.GetCurrentThreadId(); proc = Hook;
            hook = Native.SetWindowsHookEx(13, proc, Native.GetModuleHandle(null), 0);
            if (hook == IntPtr.Zero) Log.Write("Keyboard shortcuts unavailable, error " + Marshal.GetLastWin32Error());
            while (Native.GetMessage(out _, IntPtr.Zero, 0, 0) > 0) { }
            Native.UnhookWindowsHookEx(hook);
        }) { IsBackground = true, Priority = ThreadPriority.AboveNormal, Name = "Keys" };
        thread.Start();
    }
    public void Stop() { if (thread == null) return; if (tid != 0) Native.PostThreadMessage(tid, 0x12, 0, 0); thread = null; tid = 0; SwitcherOpen = false; }

    IntPtr Hook(int code, IntPtr w, IntPtr l)
    {
        if (code >= 0)
        {
            var k = Marshal.PtrToStructure<Native.KBDLLHOOKSTRUCT>(l);
            bool down = w is 0x100 or 0x104; scan = k.scan;
            if ((k.flags & 0x10) != 0 && !testKeys) alone = false; // a tool that took a Win shortcut for itself sends a key to say so
            if (((k.flags & 0x10) == 0 || (testKeys && k.vk != 0xE8)) && Handle(k.vk, down, (k.flags & 0x20) != 0)) return 1;
        }
        return Native.CallNextHookEx(hook, code, w, l);
    }
    internal bool Handle(uint vk, bool down, bool alt)
    {
        if (vk is 0x5B or 0x5C)
        {
            if (down) { if (!Held((int)vk)) alone = !Held(0x10) && !Held(0x11) && !Held(0x12); return false; } // a held key repeats; only its first press counts
            // Keys sent from here reach Windows before this release does, so Win still counts as held: that stops its own Start opening.
            if (alone && Win) { alone = false; Nudge(); WinTapped?.Invoke(); }
            return false;
        }
        if (down) alone = false;
        if (SwitcherOpen)
        {
            if (vk is 0x12 or 0xA4 or 0xA5) { if (!down) { SwitcherOpen = false; Switcher?.Invoke("commit"); } return false; }
            if (vk is 0x10 or 0xA0 or 0xA1) return false;
            if (!down) return !Held((int)vk); // a key pressed before the switcher opened must be let go, or Windows thinks it is still held
            if (vk == 9) { bool back = Held(0x10); if (back) Nudge(); Switcher?.Invoke(back ? "prev" : "next"); } // nudge: Alt and Shift with nothing between them would change the typing language
            else if (vk is 0x27 or 0x28) Switcher?.Invoke("next");
            else if (vk is 0x25 or 0x26) Switcher?.Invoke("prev");
            else if (vk == 0x1B) { SwitcherOpen = false; Switcher?.Invoke("cancel"); }
            else if (vk == 8) Switcher?.Invoke("back");
            else
            {
                var key = vk is >= 0x30 and <= 0x5A or 0x20 ? ((char)vk).ToString().ToLowerInvariant() : ""; var t = Typed(vk, scan); if (t == "") t = key; if (t != "") Switcher?.Invoke("+" + t + "\0" + key);
            }
            if (vk != 9 && Held(0x10)) Nudge(); // the same for capitals and arrows; after Typed, because the nudge comes through here too and changes scan
            return true;
        }
        // Ctrl+Alt+Tab keeps Windows' own list, which stays open without holding keys. So does a Windows list already showing, as over an administrator's window.
        if (vk == 9 && down && alt && AltTab && !Held(0x11) && FrontClass() != "XamlExplorerHostIslandWindow") { SwitcherOpen = true; Nudge(); Switcher?.Invoke(Held(0x10) ? "last" : "open"); return true; } // nudge: so letting go of Alt does not open a menu
        return false;
    }
}
