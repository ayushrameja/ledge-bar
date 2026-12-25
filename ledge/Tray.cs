using System.Runtime.InteropServices;
using System.Windows.Interop;
namespace Ledge;

/// <summary>One icon another app keeps in the notification area.</summary>
class TrayIcon { public IntPtr H; public uint Id, Msg, Version; public Guid G; public string Tip = ""; public ImageSource? Image; public bool Hidden; }

/// <summary>
/// Receives tray icons itself. Apps look for a window called Shell_TrayWnd; Ledge offers one in front of Explorer's,
/// keeps a copy of each icon and passes every message on, so Explorer stays complete for when Ledge closes.
/// Nothing is injected into any process.
/// </summary>
class TrayHost
{
    delegate IntPtr WndProc(IntPtr h, uint m, IntPtr w, IntPtr l);
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)] struct WNDCLASSEX { public int size; public uint style; public WndProc proc; public int a, b; public IntPtr inst, icon, cursor, bg; public string? menu; public string name; public IntPtr sm; }
    [StructLayout(LayoutKind.Sequential)] struct COPYDATA { public IntPtr kind; public int size; public IntPtr data; }
    [DllImport("user32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern ushort RegisterClassEx(ref WNDCLASSEX c);
    [DllImport("user32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern IntPtr CreateWindowEx(uint ex, string c, string t, uint s, int x, int y, int w, int h, IntPtr p, IntPtr m, IntPtr i, IntPtr d);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern IntPtr DefWindowProc(IntPtr h, uint m, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] static extern bool DestroyWindow(IntPtr h);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern bool UnregisterClass(string c, IntPtr i);
    [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int w, int hh, uint f);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern IntPtr SendMessageTimeout(IntPtr h, uint m, IntPtr w, IntPtr l, uint f, uint ms, out IntPtr r);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern bool SendNotifyMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] static extern bool AllowSetForegroundWindow(uint pid);
    [DllImport("user32.dll")] static extern bool ChangeWindowMessageFilterEx(IntPtr h, uint m, uint action, IntPtr s);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern IntPtr GetPropW(IntPtr h, string n);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern bool SetPropW(IntPtr h, string n, IntPtr v);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern IntPtr RemovePropW(IntPtr h, string n);

    readonly List<TrayIcon> icons = new(); WndProc? proc; IntPtr hwnd;
    public event Action? CloseAsked;
    public IEnumerable<TrayIcon> Icons { get { icons.RemoveAll(i => !Native.IsWindow(i.H)); return icons.Where(i => !i.Hidden && i.Image != null); } }
    public bool Running => hwnd != 0;

    public void Start()
    {
        if (hwnd != 0) return; proc = Proc; var inst = Native.GetModuleHandle(null);
        var c = new WNDCLASSEX { size = Marshal.SizeOf<WNDCLASSEX>(), proc = proc, inst = inst, name = "Shell_TrayWnd" }; RegisterClassEx(ref c);
        hwnd = CreateWindowEx(0x88, "Shell_TrayWnd", "", 0x80000000, 0, 0, 0, 0, 0, 0, inst, 0);
        if (hwnd == 0) { Log.Write("Tray icons unavailable, error " + Marshal.GetLastWin32Error()); return; }
        ChangeWindowMessageFilterEx(hwnd, 0x4A, 1, 0); ChangeWindowMessageFilterEx(hwnd, 0x111, 1, 0); // ordinary apps must still get through when Ledge runs as administrator
        StayFirst(); Native.StepAside = back => { if (back) SetWindowPos(hwnd, 1, 0, 0, 0, 0, 0x13); else StayFirst(); };
    }
    /// <summary>Sends the message Explorer sends after a restart: every app adds its tray icon again, and this time Ledge hears it. Call it when nothing will step aside.</summary>
    public void Ask() { if (hwnd != 0) SendNotifyMessage(0xFFFF, Native.RegisterWindowMessage("TaskbarCreated"), 0, 0); }
    public void Stop() { if (hwnd == 0) return; Native.StepAside = null; RemovePropW(hwnd, Band); DestroyWindow(hwnd); UnregisterClass("Shell_TrayWnd", Native.GetModuleHandle(null)); hwnd = 0; icons.Clear(); }
    const string Band = "TaskbandHWND";
    public void StayFirst()
    {
        if (hwnd == 0) return;
        // Apps reach Explorer's list of buttons (badges, progress) through this value on the window they take for the taskbar.
        var band = GetPropW(WindowsTaskbar.Main, Band); if (band != 0 && GetPropW(hwnd, Band) != band) SetPropW(hwnd, Band, band);
        if (Native.FindWindow("Shell_TrayWnd", null) != hwnd) SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x13);
    }

    IntPtr Proc(IntPtr h, uint m, IntPtr w, IntPtr l)
    {
        if (m == 0x4A)
        {
            bool mine = false; try { var d = Marshal.PtrToStructure<COPYDATA>(l); if (d.kind == 1 && d.size >= 960) mine = Read(d.data); } catch (Exception e) { Log.Write("Tray: " + e.Message); }
            var real = WindowsTaskbar.Main; IntPtr r = 0; if (real != 0) SendMessageTimeout(real, m, w, l, 2, 1000, out r);
            return mine ? 1 : r;
        }
        if (m is >= 0x400 and < 0xC000) { var real = WindowsTaskbar.Main; if (real != 0) { SendMessageTimeout(real, m, w, l, 2, 1000, out var r); return r; } }
        if (m == 0x111) { Native.PostMessage(WindowsTaskbar.Main, m, w, l); return 0; } // such as another program's "minimise all windows"
        if (m == 0x10) { CloseAsked?.Invoke(); return 0; } // a polite request to end Ledge, for example from taskkill
        return DefWindowProc(h, m, w, l);
    }
    unsafe bool Read(IntPtr p)
    {
        var b = (byte*)p; uint U(int at) => *(uint*)(b + at); if (U(0) != 0x34753423) return false;
        uint what = U(4), id = U(16), flags = U(20); IntPtr h = (int)U(12);
        // An app may name its icon by a fixed code instead of by window and number, and may then leave those two empty.
        var g = (flags & 0x20) != 0 ? *(Guid*)(b + 944) : default; var i = icons.Find(x => g != default ? x.G == g : x.H == h && x.Id == id) ?? (g != default && h != 0 ? icons.Find(x => x.G == default && x.H == h && x.Id == id) : null);
        if (what == 2) { if (i != null) icons.Remove(i); return false; }
        if (what == 4) { if (i != null) i.Version = U(808); return false; }
        if (what > 1) return false;
        if (i == null) { if (h == 0 || (what == 1 && (flags & 2) == 0)) return false; icons.RemoveAll(x => !Native.IsWindow(x.H)); icons.Add(i = new() { H = h, Id = id }); }
        if (what == 0 && h != 0) { i.H = h; i.Id = id; } if (g != default) i.G = g;
        if ((flags & 1) != 0) i.Msg = U(24);
        if ((flags & 4) != 0) i.Tip = new string((char*)(b + 32), 0, 128).Split('\0')[0];
        if ((flags & 8) != 0 && (U(292) & 1) != 0) i.Hidden = (U(288) & 1) != 0;
        if ((flags & 2) != 0) i.Image = Copy((int)U(28));
        return what == 0;
    }
    static ImageSource? Copy(IntPtr icon)
    { if (icon == 0) return null; try { var s = Imaging.CreateBitmapSourceFromHIcon(icon, Int32Rect.Empty, System.Windows.Media.Imaging.BitmapSizeOptions.FromEmptyOptions()); s.Freeze(); return s; } catch { return null; } }

    /// <summary>Passes a click on, in the form the app asked for.</summary>
    public static void Click(TrayIcon i, bool right, bool twice = false)
    {
        Native.GetWindowThreadProcessId(i.H, out var pid); AllowSetForegroundWindow(pid); Native.GetCursorPos(out var c);
        void Say(int m) { if (i.Version >= 4) Native.PostMessage(i.H, i.Msg, (c.Y << 16) | (c.X & 0xFFFF), (IntPtr)((i.Id << 16) | (uint)m)); else Native.PostMessage(i.H, i.Msg, (IntPtr)i.Id, m); }
        if (right) { Say(0x204); Say(0x205); if (i.Version >= 3) Say(0x7B); }
        else if (twice) { Say(0x203); Say(0x202); }
        else { Say(0x201); Say(0x202); if (i.Version >= 3) Say(0x400); }
    }
}

/// <summary>Ledge's own tray icon, with a plain Windows menu.</summary>
class OwnIcon
{
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)] struct Data { public int size; public IntPtr h; public uint id, flags, msg; public IntPtr icon; [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 128)] public string tip; public uint state, mask; [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 256)] public string info; public uint version; [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 64)] public string title; public uint infoFlags; public Guid guid; public IntPtr balloon; }
    [DllImport("shell32.dll", CharSet = CharSet.Unicode)] static extern bool Shell_NotifyIconW(uint m, ref Data d);
    [DllImport("shell32.dll", CharSet = CharSet.Unicode)] static extern uint ExtractIconExW(string f, int i, out IntPtr big, out IntPtr small, uint n);
    [DllImport("user32.dll")] static extern IntPtr CreatePopupMenu();
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern bool AppendMenuW(IntPtr m, uint f, IntPtr id, string t);
    [DllImport("user32.dll")] static extern int TrackPopupMenu(IntPtr m, uint f, int x, int y, int r, IntPtr h, IntPtr rc);
    [DllImport("user32.dll")] static extern bool DestroyMenu(IntPtr m);
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
    readonly HwndSource win; Data d; readonly uint created = Native.RegisterWindowMessage("TaskbarCreated"); readonly (string name, Action run)[] items;
    public OwnIcon(string name, params (string, Action)[] menu)
    {
        items = menu; win = new HwndSource(new HwndSourceParameters("Ledge icon") { WindowStyle = unchecked((int)0x80000000), ExtendedWindowStyle = 0x88, Width = 0, Height = 0 }); win.AddHook(Hook);
        ExtractIconExW(Environment.ProcessPath!, 0, out _, out var small, 1); d = new() { size = Marshal.SizeOf<Data>(), h = win.Handle, id = 1, flags = 7, msg = 0x8001, icon = small, tip = name, info = "", title = "" }; Shell_NotifyIconW(0, ref d);
    }
    IntPtr Hook(IntPtr h, int m, IntPtr w, IntPtr l, ref bool handled)
    {
        if (m == 0x10) { handled = true; win.Dispatcher.BeginInvoke(items[^1].run); } // asked to close: the last item is Quit
        else if (m == created) Shell_NotifyIconW(0, ref d);
        else if (m == 0x8001 && (int)l == 0x202) items[0].run();
        else if (m == 0x8001 && (int)l == 0x205)
        {
            var menu = CreatePopupMenu(); for (int i = 0; i < items.Length; i++) AppendMenuW(menu, 0, i + 1, items[i].name);
            Native.GetCursorPos(out var p); SetForegroundWindow(h); int pick = TrackPopupMenu(menu, 0x180, p.X, p.Y, 0, h, 0); DestroyMenu(menu); if (pick > 0) items[pick - 1].run();
        }
        return 0;
    }
    public void Remove() { Shell_NotifyIconW(2, ref d); win.Dispose(); }
}
