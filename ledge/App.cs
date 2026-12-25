using System.Globalization;
using System.IO.Pipes;
using System.Windows.Interop;
namespace Ledge;

static class App
{
    static Settings set = null!; static Bar bar = null!; static SettingsWindow? win; static OwnIcon? tray; static Application app = null!;
    static readonly string Pipe = "Ledge." + Environment.UserName;

    [STAThread]
    static int Main(string[] a)
    {
        if (a is ["--guard", .. var g]) { WindowsTaskbar.Detach(g); return 0; }
        if (a is ["--watch", var p, .. var st]) { WindowsTaskbar.Guard(int.Parse(p), st.Length > 0 ? int.Parse(st[0]) : null); return 0; }
        if (a is ["restore"]) { WindowsTaskbar.Rescue(); return 0; }
        using var one = new Mutex(true, WindowsTaskbar.One, out bool first);
        if (!first) return Send(a.Length > 0 ? string.Join(" ", a) : "settings");
        if (a is ["quit"]) return 0;
        PlainDates();
        // On another thread this can wait on a bar that is stuck, so it gets three seconds; after that the guard does it.
        AppDomain.CurrentDomain.UnhandledException += (_, e) => { Log.Write("Crash: " + e.ExceptionObject); if (app?.Dispatcher.CheckAccess() != false) WindowsTaskbar.Restore(); else Task.Run(WindowsTaskbar.Restore).Wait(3000); };
        // A bar this small draws fine without the graphics card, and skipping its driver saves far more memory than anything else here.
        System.Windows.Media.RenderOptions.ProcessRenderMode = RenderMode.SoftwareOnly;
        app = new Application { ShutdownMode = ShutdownMode.OnExplicitShutdown }; app.DispatcherUnhandledException += (_, e) => { Log.Write("Error: " + e.Exception); e.Handled = CanGoOn(e.Exception); };
        SynchronizationContext.SetSynchronizationContext(new System.Windows.Threading.DispatcherSynchronizationContext(app.Dispatcher)); // so updates started before Run() come back to this thread
        set = Settings.Load(); Theme.Letters(set.Lettering); Theme.Apply(set.Colours, false);
        if (Settings.FirstRun) { set.Top = WindowsTaskbar.Edge() == 1; set.Save(); }
        bar = new Bar(set) { OpenSettings = OpenSettings, Quit = Quit }; Search.OpenSettings += OpenSettings;
        app.SessionEnding += (_, _) => { bar.Stop(); WindowsTaskbar.ComeBack(); };
        MakeTray(); Listen(); bar.Start();
        app.Run(); return 0;
    }
    static int errors; static DateTime since;
    /// <summary>
    /// One odd error should not end the bar. Running out of memory, a dead drawing thread or a stream of errors should:
    /// WPF never draws again after those, and a frozen bar that goes on hiding the taskbar is worse than none.
    /// </summary>
    internal static bool CanGoOn(Exception e)
    {
        if (DateTime.UtcNow - since > TimeSpan.FromMinutes(1)) { since = DateTime.UtcNow; errors = 0; }
        return e is not OutOfMemoryException && e.HResult != unchecked((int)0x88980406) && ++errors < 20;
    }
    /// <summary>The month grid counts days the Western way, so dates are written that way too. Thai years differ but its months and days match.</summary>
    internal static void PlainDates()
    {
        var c = (CultureInfo)CultureInfo.CurrentCulture.Clone(); if (c.Calendar is GregorianCalendar or ThaiBuddhistCalendar) return;
        c.DateTimeFormat.Calendar = new GregorianCalendar(); CultureInfo.CurrentCulture = CultureInfo.DefaultThreadCurrentCulture = c;
    }
    static void OpenSettings() { if (win == null) { win = new SettingsWindow(set, bar, Quit); win.Closed += (_, _) => { win = null; Task.Delay(1000).ContinueWith(_ => Memory.Tidy()); }; win.Show(); } if (win.WindowState == WindowState.Minimized) win.WindowState = WindowState.Normal; Native.Focus(new WindowInteropHelper(win).Handle); }
    static bool quitting;
    static void Quit() { if (quitting) return; quitting = true; tray?.Remove(); try { bar.Stop(); } catch (Exception e) { Log.Write("Quit: " + e); WindowsTaskbar.Restore(); } app.Shutdown(); }

    static void MakeTray() { tray = new OwnIcon("Ledge", ("Settings", OpenSettings), ("Quit Ledge", Quit)); }
    public static ImageSource? IconImage() => Native.Icon(Environment.ProcessPath!, 64);

    // Lets "Ledge.exe search", "settings", "quit" and so on reach the copy that is already running.
    static int Send(string s) { try { using var c = new NamedPipeClientStream(".", Pipe, PipeDirection.Out, PipeOptions.CurrentUserOnly); c.Connect(2000); using var w = new StreamWriter(c); w.WriteLine(s); return 0; } catch { return 1; } }
    static async void Listen()
    {
        while (true) try
        {
            using var s = new NamedPipeServerStream(Pipe, PipeDirection.In, 1, PipeTransmissionMode.Byte, PipeOptions.Asynchronous | PipeOptions.CurrentUserOnly); await s.WaitForConnectionAsync(); using var r = new StreamReader(s); var c = (await r.ReadLineAsync())?.Split(' ') ?? [];
            switch (c) { case ["settings"]: OpenSettings(); break; case ["search"]: bar.OpenSearch(); break; case ["controls"]: bar.OpenSide(); break; case ["open", var p]: bar.Open(p); break; case ["close"]: bar.Close(); break; case ["tray"]: bar.OpenTray(); break; case ["switcher", var k]: bar.Switch(k); break; case ["edge", var e and ("top" or "bottom")]: set.Top = e == "top"; set.Save(); bar.Apply(); break; case ["shape", var n]: if (Enum.TryParse<BarShape>(n, true, out var shape)) { set.Shape = shape; set.Save(); bar.Apply(); } break; case ["quit"]: Quit(); return; }
        }
        catch (Exception e) { Log.Write("Commands: " + e.Message); await Task.Delay(500); }
    }
}
