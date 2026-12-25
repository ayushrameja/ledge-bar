using System.Runtime.InteropServices;
using System.Text;
namespace Ledge;

/// <summary>Raw Windows calls. Nothing here holds state.</summary>
static class Native
{
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
    [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
    [StructLayout(LayoutKind.Sequential)] public struct SIZE { public int W, H; }
    [StructLayout(LayoutKind.Sequential)] public struct APPBARDATA { public int cbSize; public IntPtr hWnd; public uint uCallbackMessage; public uint uEdge; public RECT rc; public IntPtr lParam; }
    [StructLayout(LayoutKind.Sequential)] public struct KBDLLHOOKSTRUCT { public uint vk, scan, flags, time; public IntPtr extra; }
    [StructLayout(LayoutKind.Sequential)] public struct MSG { public IntPtr h; public uint m; public IntPtr w, l; public uint t; public POINT p; }
    [StructLayout(LayoutKind.Sequential)] public struct MEMORYSTATUSEX { public uint len, load; public ulong total, avail, tp, ap, tv, av, ex; }
    [StructLayout(LayoutKind.Sequential)] public struct THUMBPROPS { public uint flags; public RECT dest, src; public byte opacity; public int visible, clientOnly; }

    public delegate bool EnumProc(IntPtr h, IntPtr l);
    public delegate IntPtr HookProc(int code, IntPtr w, IntPtr l);
    public delegate void WinEventProc(IntPtr hook, uint ev, IntPtr h, int obj, int child, uint thread, uint time);

    [DllImport("shell32.dll", EntryPoint = "SHAppBarMessage")] static extern IntPtr AppBar(uint msg, ref APPBARDATA d);
    /// <summary>Set while Ledge stands in for the tray. These calls must reach Explorer itself, so the stand-in moves behind it for a moment.</summary>
    public static Action<bool>? StepAside;
    public static IntPtr SHAppBarMessage(uint msg, ref APPBARDATA d) { StepAside?.Invoke(true); try { return AppBar(msg, ref d); } finally { StepAside?.Invoke(false); } }
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr FindWindow(string? c, string? t);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr FindWindowEx(IntPtr p, IntPtr after, string? c, string? t);
    [DllImport("user32.dll", EntryPoint = "SystemParametersInfoW")] public static extern bool WorkArea(uint a, uint b, ref RECT r, uint f);
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int w, int hh, uint f);
    [DllImport("user32.dll")] static extern int GetSystemMetrics(int i);
    /// <summary>The main screen in real pixels. It always starts at 0,0.</summary>
    public static RECT Screen => new() { R = GetSystemMetrics(0), B = GetSystemMetrics(1) };
    [DllImport("user32.dll")] public static extern bool RegisterShellHookWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern bool DeregisterShellHookWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern bool ShowWindowAsync(IntPtr h, int cmd);
    [DllImport("user32.dll")] public static extern bool IsHungAppWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern uint GetDoubleClickTime();
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] public static extern bool IsWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
    [DllImport("user32.dll")] public static extern bool IsZoomed(IntPtr h);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc p, IntPtr l);
    [DllImport("user32.dll")] public static extern IntPtr GetWindow(IntPtr h, uint cmd);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern bool AttachThreadInput(uint a, uint b, bool on);
    [DllImport("kernel32.dll")] public static extern uint GetCurrentThreadId();
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll", EntryPoint = "GetWindowLongPtrW")] public static extern IntPtr GetWindowLongPtr(IntPtr h, int i);
    [DllImport("user32.dll", EntryPoint = "SetWindowLongPtrW")] public static extern IntPtr SetWindowLongPtr(IntPtr h, int i, IntPtr v);
    [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern uint RegisterWindowMessage(string s);
    [DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT p);
    [DllImport("user32.dll")] public static extern short GetAsyncKeyState(int vk);
    [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, IntPtr extra);
    [DllImport("user32.dll")] public static extern IntPtr MonitorFromWindow(IntPtr h, uint f);
    [DllImport("user32.dll")] public static extern bool LockWorkStation();
    [DllImport("user32.dll")] public static extern IntPtr SetWindowsHookEx(int id, HookProc p, IntPtr mod, uint thread);
    [DllImport("user32.dll")] public static extern bool UnhookWindowsHookEx(IntPtr h);
    [DllImport("user32.dll")] public static extern IntPtr CallNextHookEx(IntPtr h, int code, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] public static extern int GetMessage(out MSG m, IntPtr h, uint a, uint b);
    [DllImport("user32.dll")] public static extern bool PostThreadMessage(uint t, uint m, IntPtr w, IntPtr l);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr GetModuleHandle(string? n);
    [DllImport("user32.dll")] public static extern IntPtr SetWinEventHook(uint a, uint b, IntPtr mod, WinEventProc p, uint pid, uint tid, uint f);
    [DllImport("dwmapi.dll")] public static extern int DwmGetWindowAttribute(IntPtr h, int a, out int v, int s);
    [DllImport("dwmapi.dll")] public static extern int DwmSetWindowAttribute(IntPtr h, int a, ref int v, int s);
    [DllImport("dwmapi.dll")] public static extern int DwmRegisterThumbnail(IntPtr dest, IntPtr src, out IntPtr id);
    [DllImport("dwmapi.dll")] public static extern int DwmUnregisterThumbnail(IntPtr id);
    [DllImport("dwmapi.dll")] public static extern int DwmUpdateThumbnailProperties(IntPtr id, ref THUMBPROPS p);
    [DllImport("dwmapi.dll")] public static extern int DwmQueryThumbnailSourceSize(IntPtr id, out SIZE s);
    [DllImport("kernel32.dll")] public static extern bool GlobalMemoryStatusEx(ref MEMORYSTATUSEX m);
    [DllImport("gdi32.dll")] public static extern bool DeleteObject(IntPtr o);
    [DllImport("powrprof.dll")] public static extern bool SetSuspendState(bool hibernate, bool force, bool noWake);
    [DllImport("kernel32.dll")] static extern IntPtr OpenProcess(uint a, bool i, uint pid);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern bool QueryFullProcessImageName(IntPtr h, uint f, StringBuilder s, ref int n);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern int GetApplicationUserModelId(IntPtr p, ref int n, StringBuilder s);
    [DllImport("shell32.dll", CharSet = CharSet.Unicode, PreserveSig = false)] static extern void SHCreateItemFromParsingName(string p, IntPtr ctx, ref Guid iid, [MarshalAs(UnmanagedType.Interface)] out object o);
    [DllImport("shell32.dll")] static extern int SHGetPropertyStoreForWindow(IntPtr h, ref Guid iid, [MarshalAs(UnmanagedType.Interface)] out object? o);
    [DllImport("ole32.dll")] static extern int PropVariantClear(ref PROPVARIANT v);

    [StructLayout(LayoutKind.Sequential, Pack = 4)] public struct PROPERTYKEY { public Guid f; public uint id; }
    [StructLayout(LayoutKind.Sequential)] public struct PROPVARIANT { public ushort vt, a, b, c; public IntPtr p, q; }
    [ComImport, Guid("886d8eeb-8cf2-4446-8d02-cdba1dbdcf99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IPropertyStore { [PreserveSig] int GetCount(out uint n); [PreserveSig] int GetAt(uint i, out PROPERTYKEY k); [PreserveSig] int GetValue(ref PROPERTYKEY k, out PROPVARIANT v); }
    [ComImport, Guid("bcc18b79-ba16-442f-80c4-8a59c30c463b"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IShellItemImageFactory { [PreserveSig] int GetImage(SIZE s, int flags, out IntPtr bmp); }

    public static string Title(IntPtr h) { var s = new StringBuilder(512); GetWindowText(h, s, 512); return s.ToString(); }
    public static string Class(IntPtr h) { var s = new StringBuilder(256); GetClassName(h, s, 256); return s.ToString(); }

    public static string? ExePath(uint pid)
    {
        var p = OpenProcess(0x1000, false, pid);
        if (p == IntPtr.Zero) return null;
        try { var s = new StringBuilder(1024); int n = 1024; return QueryFullProcessImageName(p, 0, s, ref n) ? s.ToString() : null; }
        finally { CloseHandle(p); }
    }

    /// <summary>The identity of a packaged (Store) app. Unlike its path, it stays the same when the app updates.</summary>
    public static string? ProcessAppId(uint pid)
    {
        var p = OpenProcess(0x1000, false, pid); if (p == IntPtr.Zero) return null;
        try { int n = 300; var s = new StringBuilder(n); return GetApplicationUserModelId(p, ref n, s) == 0 ? s.ToString() : null; } finally { CloseHandle(p); }
    }

    /// <summary>The app identity Windows itself uses to group a window on the taskbar, if it has one.</summary>
    public static string? AppId(IntPtr h)
    {
        var iid = typeof(IPropertyStore).GUID;
        if (SHGetPropertyStoreForWindow(h, ref iid, out var o) != 0 || o is not IPropertyStore st) return null;
        try
        {
            var k = new PROPERTYKEY { f = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), id = 5 };
            if (st.GetValue(ref k, out var v) != 0) return null;
            var s = v.vt == 31 ? Marshal.PtrToStringUni(v.p) : null;
            PropVariantClear(ref v);
            return string.IsNullOrEmpty(s) ? null : s;
        }
        finally { Marshal.ReleaseComObject(st); }
    }

    public static ImageSource? Icon(string path, int size)
    {
        try
        {
            var iid = typeof(IShellItemImageFactory).GUID;
            SHCreateItemFromParsingName(path, IntPtr.Zero, ref iid, out var o);
            var f = (IShellItemImageFactory)o;
            var hr = f.GetImage(new SIZE { W = size, H = size }, 0x4, out var bmp);
            Marshal.ReleaseComObject(f);
            if (hr != 0) return null;
            try
            {
                var src = System.Windows.Interop.Imaging.CreateBitmapSourceFromHBitmap(bmp, IntPtr.Zero, Int32Rect.Empty, System.Windows.Media.Imaging.BitmapSizeOptions.FromEmptyOptions());
                src.Freeze(); return src;
            }
            finally { DeleteObject(bmp); }
        }
        catch { return null; }
    }

    /// <summary>An unassigned key: tells Windows "a key was pressed" so Win or Alt on its own does nothing, and allows a focus change.</summary>
    public static void Nudge() { keybd_event(0xE8, 0, 0, IntPtr.Zero); keybd_event(0xE8, 0, 2, IntPtr.Zero); }

    // None of these wait for the other app, because one that has stopped answering would take the whole bar down with it.
    // Windows refuses them for an administrator's window, but lets the matching system command through.
    static void Ask(IntPtr h, int show, int command) { if (!ShowWindowAsync(h, show)) PostMessage(h, 0x112, command, 0); }
    public static void Minimise(IntPtr h) => Ask(h, 6, 0xF020);
    public static void CloseWindow(IntPtr h) { if (!PostMessage(h, 0x10, 0, 0)) PostMessage(h, 0x112, 0xF060, 0); }
    static int turn;
    public static void Focus(IntPtr h)
    {
        int mine = Interlocked.Increment(ref turn);
        if (IsIconic(h)) Ask(h, 9, 0xF120);
        Nudge();
        if (SetForegroundWindow(h) && GetForegroundWindow() == h) return;
        // The stronger way shares the front app's input for a moment, which can wait on that app. So it runs beside the bar, not in it.
        Task.Run(() =>
        {
            var front = GetForegroundWindow(); if (mine != turn || front == h || IsHungAppWindow(h) || IsHungAppWindow(front)) return;
            uint me = GetCurrentThreadId(), other = GetWindowThreadProcessId(front, out _);
            AttachThreadInput(me, other, true); SetWindowPos(h, 0, 0, 0, 0, 0, 0x4013); SetForegroundWindow(h); AttachThreadInput(me, other, false);
        });
    }
}
