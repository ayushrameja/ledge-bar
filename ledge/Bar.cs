using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Windows.Input;
using System.Windows.Interop;
using System.Windows.Shapes;
using System.Windows.Threading;
namespace Ledge;

/// <summary>The bar, its centre and its panels. Owns the once-a-second update.</summary>
class Bar
{
    readonly Settings set; public Action OpenSettings = () => { }; public Action Quit = () => { };
    readonly Window strip; readonly SwellWindow swell = new() { Width = 640, Height = 520 }, side = new() { Width = 380, Height = 400 };
    readonly Grid root = new(); readonly StackPanel apps = new() { Orientation = Orientation.Horizontal }, right = new() { Orientation = Orientation.Horizontal };
    readonly Border left = new(), rightBox = new(), edge = new() { Height = 3, HorizontalAlignment = HorizontalAlignment.Left, Width = 0 };
    readonly DispatcherTimer tick = new() { Interval = TimeSpan.FromSeconds(1) }, watch = new() { Interval = TimeSpan.FromMilliseconds(60) }, afterSearch = new() { Interval = TimeSpan.FromSeconds(10) };
    readonly List<Action> live = new();
    readonly Media media = new(); readonly Stats stats = new(); readonly Renders video; readonly DeepWork deep; readonly LoginCodes codes = new(); readonly Keys keys = new(); readonly Switcher switcher = new(); readonly TrayHost tray = new(); string sideKind = "";
    string state = "clock", panel = "", appsKey = "", restKey = ""; string? chosen; bool hidden, sideOpen, wasDown; uint barMsg, tbCreated; IntPtr hwnd; DateTime? timerEnd; bool timerRang; DateTime opened, rangAt, shutAt; string shut = ""; bool stopping; SwellWindow? keyed;
    Native.WinEventProc? fgProc; IntPtr lastFg; List<Win> wins = new(); DateTime copiedAt;

    public Bar(Settings s)
    {
        set = s; video = new(s); deep = new(s);
        strip = new Window { WindowStyle = WindowStyle.None, AllowsTransparency = true, Background = Brushes.Transparent, ShowInTaskbar = false, Topmost = true, ResizeMode = ResizeMode.NoResize, ShowActivated = false, Title = "Ledge", Left = 0, UseLayoutRounding = true };
        left.Child = apps; rightBox.Child = right; left.HorizontalAlignment = HorizontalAlignment.Left; rightBox.HorizontalAlignment = HorizontalAlignment.Right; edge.Background = Theme.Accent;
        root.Children.Add(left); root.Children.Add(rightBox); root.Children.Add(edge); strip.Content = root;
        strip.MouseRightButtonUp += (_, e) => { if (!e.Handled) Menu(); }; swell.MouseRightButtonUp += (_, _) => { if (box?.IsMouseOver != true) Menu(); };
        swell.MouseWheel += (_, e) => { if (panel == "") Cycle(e.Delta < 0 ? 1 : -1); };
        side.Shape.KeepBarFree = true; swell.Title = side.Title = "Ledge"; swell.PreviewKeyDown += SwellKey; side.PreviewKeyDown += (_, e) => { if (e.Key == Key.Escape) { CloseSide(); e.Handled = true; } };
        tick.Tick += (_, _) => Tick(); watch.Tick += (_, _) => Watch();
        Search.Timer += t => { timerEnd = DateTime.UtcNow + t; timerRang = false; chosen = null; if (panel != "") Close(); else { CloseSide(); Refresh(); } }; // search has closed by now, so show the timer at once and not at the next tick
        Search.Panel += p => { if (p == "controls") OpenSide(); else if (p == "tray") OpenTray(); else Open(p); Enter(p is "controls" or "tray" ? side : swell); };
        keys.WinTapped += () => strip.Dispatcher.BeginInvoke(() => { if (panel == "search") Close(); else OpenSearch(); });
        keys.Switcher += c => strip.Dispatcher.BeginInvoke(() => switcher.Do(c));
        switcher.Closed += () => keys.SwitcherOpen = false;
        // Closing one of these for real would leave Ledge half alive: no bar, and the Windows taskbar still hidden. Alt+F4 shuts the panel; a request to the bar itself quits.
        foreach (var w in new Window[] { strip, swell, side })
        {
            w.Closing += (_, e) => { if (stopping) return; e.Cancel = true; if (w == strip) strip.Dispatcher.BeginInvoke(() => Quit()); else if (w == swell) Close(); else CloseSide(); };
            w.DpiChanged += (_, e) => { if (e.OriginalSource == w) strip.Dispatcher.BeginInvoke(DispatcherPriority.Background, () => { if (!stopping) Apply(); }); }; // every picture added to a panel sends this event too
        }
        strip.Closed += (_, _) => { if (!stopping) Quit(); }; // its hidden owner window was closed instead
        tray.CloseAsked += () => strip.Dispatcher.BeginInvoke(() => Quit());
        Search.Cancelled += () => { var h = lastFg != 0 ? lastFg : asked; if (h != 0 && Native.IsWindow(h)) Native.Focus(h); };
        Search.Offer = p => p switch { "music" => set.Song && media.Has, "timer" => timerEnd != null, _ => true };
        // Searching leaves about 30 MB of used-up memory behind. One tidy gives back only part of it.
        afterSearch.Tick += (_, _) => { if (panel != "") return; afterSearch.Stop(); Task.Run(async () => { Memory.Tidy(); await Task.Delay(5000); Memory.Tidy(); }); };
    }

    public void Start()
    {
        Ui.Style(strip); hwnd = new WindowInteropHelper(strip).Handle; HwndSource.FromHwnd(hwnd)!.AddHook(Wnd);
        barMsg = Native.RegisterWindowMessage("LedgeBar"); tbCreated = Native.RegisterWindowMessage("TaskbarCreated");
        Register(); shellMsg = Native.RegisterWindowMessage("SHELLHOOK"); Native.RegisterShellHookWindow(hwnd);
        strip.Show(); swell.Owner = strip; side.Owner = strip; Ui.Style(swell); Ui.Style(side); swell.Show(); side.Show();
        Search.Warm(set); Apply(); tick.Start();
        fgProc = (_, _, _, _, _, _, _) => strip.Dispatcher.BeginInvoke(Foreground); Native.SetWinEventHook(3, 3, 0, fgProc, 0, 0, 0);
        Microsoft.Win32.SystemEvents.UserPreferenceChanged += (_, e) => { if (e.Category == Microsoft.Win32.UserPreferenceCategory.Desktop) strip.Dispatcher.BeginInvoke(() => { if (!Theme.Presets.ContainsKey(set.Colours)) Theme.Apply(set.Colours); }); };
        Microsoft.Win32.SystemEvents.DisplaySettingsChanged += (_, _) => strip.Dispatcher.BeginInvoke(Apply);
        Tick(); var settle = new DispatcherTimer { Interval = TimeSpan.FromSeconds(6) }; settle.Tick += (_, _) => { settle.Stop(); Task.Run(Memory.Tidy); }; settle.Start();
    }
    public void Stop() { if (stopping) return; stopping = true; Native.DeregisterShellHookWindow(hwnd); tick.Stop(); watch.Stop(); afterSearch.Stop(); keys.Stop(); var d = Abd(); Native.SHAppBarMessage(1, ref d); tray.Stop(); WindowsTaskbar.Restore(); }

    // ---------- place on screen ----------
    Native.APPBARDATA Abd() => new() { cbSize = Marshal.SizeOf<Native.APPBARDATA>(), hWnd = hwnd, uCallbackMessage = barMsg, uEdge = set.Top ? 1u : 3u };
    void Register() { var d = Abd(); Native.SHAppBarMessage(0, ref d); }
    double Total => set.Height + (set.Shape == BarShape.Islands ? 8 : 0);
    void Reserve()
    {
        var b = Native.Screen; int px = (int)Math.Round(Total * VisualTreeHelper.GetDpi(strip).DpiScaleY);
        var d = Abd(); d.rc = new() { L = b.L, R = b.R, T = set.Top ? b.T : b.B - px, B = set.Top ? b.T + px : b.B };
        // Windows may still be counting its own hidden taskbar, so insist on the true screen edge.
        if (!set.HideTaskbar) { Native.SHAppBarMessage(2, ref d); if (set.Top) d.rc.B = d.rc.T + px; else d.rc.T = d.rc.B - px; }
        Native.SHAppBarMessage(3, ref d);
        // With the Windows taskbar showing on the same edge, Windows gives the bar a place beside it. Draw the bar there.
        off = set.HideTaskbar ? 0 : (set.Top ? d.rc.T - b.T : b.B - d.rc.B) / VisualTreeHelper.GetDpi(strip).DpiScaleY;
        strip.Top = set.Top ? off : Ui.Screen(strip).Height - Total - off; swell.Off = side.Off = off; swell.Place(set); side.Place(set); if (sideOpen) SideTop();
    }
    double off;
    void SideTop() { if (set.Shape == BarShape.Islands) { side.Shape.Gap = Total + 8; side.Place(set); side.Top = set.Top ? Total + off : Ui.Screen(side).Height - side.Height - Total - off; } }
    /// <summary>
    /// Makes the free area exactly the screen minus this bar. Windows can go on counting its own hidden taskbar,
    /// on either edge, which leaves a gap beside maximised windows. Docks on the other edges keep their space.
    /// </summary>
    void CheckSpace()
    {
        if (!set.HideTaskbar) return; var s = Native.Screen; int px = (int)Math.Round(Total * VisualTreeHelper.GetDpi(strip).DpiScaleY);
        var now = new Native.RECT(); Native.WorkArea(0x30, 0, ref now, 0); int top = now.T - s.T, bottom = s.B - now.B;
        if (top == (set.Top ? px : 0) && bottom == (set.Top ? 0 : px)) return;
        // Where the hidden taskbar is comes from its window. Asking Explorer would hang the bar whenever Explorer hangs.
        Native.GetWindowRect(WindowsTaskbar.Main, out var tb); int own = tb.B - tb.T; bool atTop = tb.T + tb.B < s.B;
        int wantTop = set.Top ? px : atTop && top == own ? 0 : top, wantBottom = !set.Top ? px : !atTop && bottom == own ? 0 : bottom;
        if (top == wantTop && bottom == wantBottom) return;
        var r = now; r.T = s.T + wantTop; r.B = s.B - wantBottom; Native.WorkArea(0x2F, 0, ref r, 0); Refit(now, r); // told quietly: when Explorer hears of it, it puts its own idea back
    }
    /// <summary>Stretches windows that were maximised to the old free area so they fill the new one.</summary>
    static void Refit(Native.RECT was, Native.RECT now)
    {
        var main = Native.MonitorFromWindow(0, 1);
        foreach (var w in Windows_.List())
        {
            if (!Native.IsZoomed(w.H) || Native.MonitorFromWindow(w.H, 2) != main || Windows_.Covers(w.H)) continue; Native.GetWindowRect(w.H, out var r); int edge = Math.Max(0, was.L - r.L);
            if (Math.Abs(r.L + edge - was.L) > 2) continue;
            Native.SetWindowPos(w.H, 0, now.L - edge, now.T - edge, now.R - now.L + 2 * edge, now.B - now.T + 2 * edge, 0x4014);
        }
    }
    bool startingTray;
    IntPtr Wnd(IntPtr h, int m, IntPtr w, IntPtr l, ref bool handled)
    {
        if (m == tbCreated && tbCreated != 0 && !startingTray) { Register(); if (set.HideTaskbar) WindowsTaskbar.Hide(); Reserve(); }
        else if (m == shellMsg && shellMsg != 0) { if ((int)w is 1 or 2 or 6) windowsChanged = true; }
        else if (m == barMsg && w == 1) Reserve();
        else if (m == 0x1A && w == 0x2F && !stopping) strip.Dispatcher.BeginInvoke(CheckSpace); // the free area changed: Explorer puts its own idea back a moment after any move
        return 0;
    }

    /// <summary>Re-reads every setting. Safe to call after any change.</summary>
    public void Apply()
    {
        bool isl = set.Shape == BarShape.Islands; var scr = Ui.Screen(strip); double sw = scr.Width;
        if (set.HideTaskbar) { WindowsTaskbar.Hide(); if (!tray.Running) { startingTray = true; tray.Start(); strip.Dispatcher.BeginInvoke(DispatcherPriority.ApplicationIdle, () => { tray.Ask(); startingTray = false; }); } // asked for last: while Ledge talks to Explorer its own tray window stands aside and would miss icons
             } else { tray.Stop(); WindowsTaskbar.Restore(); WindowsTaskbar.StandBy(); }
        strip.Left = 0; strip.Width = sw; strip.Height = Total; root.Background = isl ? null : Theme.Bar;
        var m = isl ? new Thickness(10, set.Top ? 8 : 0, 10, set.Top ? 0 : 8) : new Thickness(0);
        foreach (var b in new[] { left, rightBox }) { b.Margin = m; b.Background = isl ? Theme.Bar : null; b.CornerRadius = new(isl ? 16 : 0); b.Padding = new(isl ? 6 : 10, 0, isl ? 6 : 10, 0); }
        edge.VerticalAlignment = set.Top ? VerticalAlignment.Bottom : VerticalAlignment.Top; edge.Visibility = isl ? Visibility.Collapsed : Visibility.Visible;
        swell.Left = (sw - swell.Width) / 2; side.Left = sw - side.Width + (isl ? 20 : 6);
        keys.Win = set.WinKey; keys.AltTab = set.AltTab; if (!hidden && (set.WinKey || set.AltTab)) keys.Start(); else keys.Stop();
        Theme.Letters(set.Lettering); Theme.Apply(set.Colours); Reserve(); CheckSpace(); appsKey = ""; restKey = ""; BuildRight(); Close(); Tick();
    }
    public async Task<bool> UseCodes(bool on) { if (on && !await LoginCodes.Allow()) return false; codes.Reset(); return true; }

    void SetHidden(bool h)
    {
        if (h == hidden) return; hidden = h; if (h) { Close(); keys.Stop(); }
        foreach (var w in new Window[] { strip, swell, side }) w.Visibility = h ? Visibility.Hidden : Visibility.Visible;
        if (!h && (set.WinKey || set.AltTab)) keys.Start();
    }

    // ---------- every second ----------
    async void Tick()
    {
        try
        {
            // While Alt is held, Windows' own switcher may be showing over a game. That is not the game ending.
            if (Native.GetAsyncKeyState(0x12) >= 0) SetHidden(set.HideInFullScreen && Windows_.FullScreen()); if (set.HideTaskbar) { WindowsTaskbar.KeepHidden(); tray.StayFirst(); }
            if (timerEnd is { } e && DateTime.UtcNow >= e) // before the line below, so a timer also rings during a game, and its note waits until the bar is back
            {
                if (!timerRang) { timerRang = true; rangAt = DateTime.UtcNow; chosen = null; System.Media.SystemSounds.Exclamation.Play(); }
                if (hidden) rangAt = DateTime.UtcNow; else if (DateTime.UtcNow - rangAt > TimeSpan.FromMinutes(2)) timerEnd = null;
            }
            if (hidden) return;
            beat++; Remember(Native.GetForegroundWindow());
            // Windows says when an app opens or closes, so the full list is only a slow safety check here.
            if (beat % 3 == 1 || windowsChanged) CheckSpace(); if (beat % 10 == 1 || windowsChanged) { windowsChanged = false; BuildApps(); }
            if (beat % 60 == 5) { TimeZoneInfo.ClearCachedData(); Wallpapers.Follow(set); } // .NET would keep the time zone it started with
            if (beat % 2 == 1 || panel is "pc" or "render") stats.Poll();
            Refresh();
            var jobs = new List<Task>(); if (set.Song && (beat % 2 == 1 || panel == "music")) jobs.Add(media.Poll()); if (set.Render) jobs.Add(video.Poll()); if (set.LoginCodes) jobs.Add(codes.Poll());
            if (beat % 2 == 1) jobs.Add(Task.Run(() => { net = Net.Sign; sound = Sound.Sign; })); // not on this thread: a sound driver that just crashed can answer late
            await Task.WhenAll(jobs);
            Refresh();
        }
        catch (Exception x) { Log.Write("Update: " + x); }
    }
    volatile string net = "\uE839", sound = "\uE995"; int beat; bool windowsChanged = true; uint shellMsg;
    uint Remember(IntPtr h) { Native.GetWindowThreadProcessId(h, out var p); if (p != Environment.ProcessId) { lastFg = h; Windows_.Use(h); } else if (HwndSource.FromHwnd(h)?.RootVisual is SettingsWindow) lastFg = h; return p; }
    void Foreground() { var p = Remember(Native.GetForegroundWindow()); if (keyed != null && p != Environment.ProcessId && (DateTime.UtcNow - opened).TotalMilliseconds > 400) { if (keyed == side) CloseSide(); else Close(); } if (!hidden) { BuildApps(); Refresh(); } }

    List<string> Available()
    {
        var l = new List<string>();
        if (set.LoginCodes && codes.Code != null) l.Add("code");
        if (timerEnd != null && timerRang) l.Add("timer");
        if (set.Render && video.Running) l.Add("render");
        if (timerEnd != null && !timerRang) l.Add("timer");
        if (set.Song && media.Has && (media.Playing || chosen == "music")) l.Add("music");
        l.Add("clock"); return l;
    }
    void Cycle(int by) { var l = Available(); if (set.Song && media.Has && !l.Contains("music")) l.Insert(l.Count - 1, "music"); int i = l.IndexOf(state); chosen = l[(i + by + l.Count) % l.Count]; Refresh(); }

    void Refresh()
    {
        var a = Available(); var want = chosen != null && a.Contains(chosen) && a[0] != "code" ? chosen : a[0];
        if (panel == "") { state = want; Rest(); } else foreach (var f in live) f();
        edge.Width = set.Render && video.Running && video.Percent > 0 ? Ui.Screen(strip).Width * video.Percent / 100 : 0;
        foreach (var f in rightLive) f();
        if (panel != "" && panel != "search") Fit();
    }

    // ---------- centre ----------
    string Clock() => DateTime.Now.ToString(set.Clock24 ? "HH:mm" : "h:mm");
    string Left_() { var t = timerEnd is { } e && e > DateTime.UtcNow ? e - DateTime.UtcNow : TimeSpan.Zero; return M(TimeSpan.FromSeconds(Math.Ceiling(t.TotalSeconds))); }
    string Pct() => video.Percent < 0 ? "…" : $"{video.Percent:0}%";
    TextBlock Live(Func<string> f, double size, bool num = true, Brush? b = null) { var t = Ui.Text(f(), size, b, num, num); live.Add(() => { var s = f(); if (t.Text != s) t.Text = s; }); return t; }
    Border Art(double s) => new() { Width = s, Height = s, CornerRadius = new(s / 5), Background = media.Art != null ? new ImageBrush(media.Art) { Stretch = Stretch.UniformToFill } : Theme.Soft, Child = media.Art == null ? Ui.Glyph("\uE8D6", s * .45) : null };

    void Rest()
    {
        var key = state + (state == "music" ? media.Title + media.Artist + media.Art?.GetHashCode() : state == "code" ? codes.Code + (DateTime.UtcNow - copiedAt < TimeSpan.FromSeconds(1.5)) : state == "timer" ? timerRang.ToString() : "");
        if (key != restKey)
        {
            bool first = restKey == ""; restKey = key; live.Clear(); double big = Math.Min(27, set.Height * .54);
            TextBlock Cap(string s, double max = 220) { var t = Ui.Text(s, 13, Theme.Dim); t.MaxWidth = max; return t; }
            FrameworkElement Two(string a, Func<string> b) { var t = Ui.Text(a, 15, null, true, true); t.MaxWidth = 220; t.HorizontalAlignment = HorizontalAlignment.Left; return Ui.Col(0, t, Live(b, 12, false, Theme.Dim)); }
            FrameworkElement c = state switch
            {
                "music" => Ui.Row(12, Art(Math.Min(38, set.Height - 12)), Two(media.Title, () => media.Artist)),
                "render" => Ui.Row(14, Live(Pct, big), Two("Rendering", () => video.Left)),
                "timer" => Ui.Row(12, Live(Left_, big), Cap(timerRang ? "Time’s up" : "Timer")),
                "code" => Ui.Row(14, Ui.Text(DateTime.UtcNow - copiedAt < TimeSpan.FromSeconds(1.5) ? "Copied" : codes.Code!, big, null, true, true), Cap("Login code, click to copy")),
                _ when set.ShowClock => Ui.Row(0, Live(() => DateTime.Now.ToString("dddd d MMMM"), 15)),
                _ => Ui.Row(13, Live(Clock, big), Live(() => DateTime.Now.ToString("ddd d MMM"), 13, false, Theme.Dim))
            };
            if (c is StackPanel sp) foreach (FrameworkElement k in sp.Children) k.VerticalAlignment = VerticalAlignment.Center;
            var b = Ui.Btn(c, () => { if (state == "code") CopyCode(); else if (state == "timer" && timerRang) { timerEnd = null; Refresh(); } else Open(state); }, null, null, 0, new(22, 0, 22, 0), hover: Brushes.Transparent);
            System.Windows.Automation.AutomationProperties.SetName(b, state switch { "music" => "Now playing", "render" => "Render progress", "timer" => "Timer", "code" => "Copy login code", _ => "Clock and calendar" });
            b.Height = set.Height; swell.Put(b, !first);
        }
        else foreach (var f in live) f();
        // Rise above the bar, except over a maximised window, where it would cover tabs or buttons.
        bool rise = set.Shape != BarShape.Flat && !(lastFg != 0 && Native.IsWindow(lastFg) && Native.IsZoomed(lastFg));
        swell.Grow(swell.Want().Width, set.Height + (rise ? (set.Shape == BarShape.Islands ? 10 : 20) : 0));
    }
    void CopyCode()
    {
        var c = codes.Code; try { var d = new DataObject(); d.SetText(c!.Replace(" ", "").Replace("-", "")); d.SetData("ExcludeClipboardContentFromMonitorProcessing", new MemoryStream(new byte[4])); d.SetData("CanIncludeInClipboardHistory", new MemoryStream(new byte[4])); Clipboard.SetDataObject(d, true); }
        catch (Exception e) { Log.Write("Copy: " + e.Message); return; }
        copiedAt = DateTime.UtcNow; Refresh(); var t = new DispatcherTimer { Interval = TimeSpan.FromSeconds(1.6) }; t.Tick += (_, _) => { t.Stop(); if (codes.Code == c) codes.Code = null; Refresh(); }; t.Start();
    }

    // ---------- panels ----------
    void Fit() { var w = swell.Want(); swell.Grow(w.Width, w.Height); }
    public void Open(string p)
    {
        if (hidden) return; CloseSide(); panel = p; live.Clear(); opened = DateTime.UtcNow;
        FrameworkElement e = p switch { "music" => MusicPanel(), "render" => RenderPanel(), "timer" => TimerPanel(), "pc" => PcPanel(), "search" => SearchPanel(), _ => ClockPanel() };
        swell.Put(new Border { Width = 520, Padding = new(24, 22, 24, 20), Child = e }, true, true); Fit(); wasDown = true; watch.Start();
    }
    public void Close()
    {
        if (panel == "") { CloseSide(); return; }
        Leave(swell); if (panel == "search") { afterSearch.Stop(); afterSearch.Start(); }
        panel = ""; restKey = ""; live.Clear(); Refresh(); if (!sideOpen) watch.Stop();
    }
    // ---------- panels opened from the keyboard ----------
    /// <summary>Gives a panel the keyboard. The bar never takes it otherwise, so clicking the bar leaves you typing where you were.</summary>
    void Enter(SwellWindow w)
    {
        if (hidden || !(w == side ? sideOpen : panel != "")) return; opened = DateTime.UtcNow; keyed = w; Ui.Activatable(w, true); Native.Focus(new WindowInteropHelper(w).Handle); w.Activate(); w.UpdateLayout(); w.MoveFocus(new TraversalRequest(FocusNavigationDirection.First));
    }
    void Leave(SwellWindow w)
    {
        if (keyed != w) return; keyed = null; Ui.Activatable(w, false); if (Native.GetForegroundWindow() == new WindowInteropHelper(w).Handle && lastFg != 0 && Native.IsWindow(lastFg)) Native.Focus(lastFg);
    }
    /// <summary>True when this very click already closed the panel its button belongs to, so the button should not open it again.</summary>
    bool JustShut(string p) { bool y = shut == p && DateTime.UtcNow - shutAt < TimeSpan.FromSeconds(1); shut = ""; return y; }
    void Watch() // closes an open panel on a click anywhere else
    {
        bool down = (Native.GetAsyncKeyState(1) | Native.GetAsyncKeyState(2)) != 0; if (down && !wasDown)
        {
            Native.GetCursorPos(out var p); double k = VisualTreeHelper.GetDpi(strip).DpiScaleX, x = p.X / k, y = p.Y / k; var scr = Ui.Screen(strip); double sh = scr.Height, dist = (set.Top ? y : sh - y) - off, cx = scr.Width / 2, low = set.Shape == BarShape.Islands ? Total : 0; // the side panel starts below the islands
            bool here = x >= 0 && x < scr.Width && y >= 0 && y < sh && dist >= 0;
            // An on-screen keyboard, the emoji panel or clipboard history types into search without taking its place in front.
            bool typing = keyed == swell && !strip.IsMouseOver && Native.GetForegroundWindow() == new WindowInteropHelper(swell).Handle;
            if (panel != "" && !typing && !(here && Math.Abs(x - cx) < swell.BoxW / 2 && dist < swell.BoxH + 8)) { if (strip.IsMouseOver) { shut = panel; shutAt = DateTime.UtcNow; } Close(); }
            if (sideOpen && !(here && (x > side.Left && dist < low + side.BoxH + 8 || dist < Total && x > cx))) CloseSide();
        }
        wasDown = down; if (panel == "" && !sideOpen) watch.Stop();
    }

    FrameworkElement ClockPanel()
    {
        var today = DateTime.Today; var month = new DateTime(today.Year, today.Month, 1); var box = new ContentControl { Focusable = false };
        void Month(int focus = -1)
        {
            var first = (int)System.Globalization.CultureInfo.CurrentCulture.DateTimeFormat.FirstDayOfWeek; var g = new System.Windows.Controls.Primitives.UniformGrid { Columns = 7 }; var names = System.Globalization.CultureInfo.CurrentCulture.DateTimeFormat.AbbreviatedDayNames;
            for (int i = 0; i < 7; i++) { var n = names[(first + i) % 7]; var t = Ui.Text(n.Length > 2 ? n[..2] : n, 12, Theme.Dim); t.HorizontalAlignment = HorizontalAlignment.Center; t.Margin = new(0, 0, 0, 6); g.Children.Add(t); }
            int skip = ((int)month.DayOfWeek - first + 7) % 7; for (int i = 0; i < skip; i++) g.Children.Add(new Border());
            for (int d = 1; d <= DateTime.DaysInMonth(month.Year, month.Month); d++) { bool now = month.AddDays(d - 1) == today; var t = Ui.Text(d.ToString(), 14, now ? Theme.Bar : Theme.Ink, true, now); t.HorizontalAlignment = HorizontalAlignment.Center; g.Children.Add(new Border { Width = 32, Height = 30, CornerRadius = new(10), Background = now ? Theme.Accent : null, Child = t }); }
            var nav = Ui.Row(4, Ui.Btn(Ui.Glyph("\uE76B", 12), () => { month = month.AddMonths(-1); Month(0); Fit(); }, pad: new(10), name: "Previous month"), Ui.Btn(Ui.Glyph("\uE76C", 12), () => { month = month.AddMonths(1); Month(1); Fit(); }, pad: new(10), name: "Next month"));
            box.Content = Ui.Col(8, Ui.Split(Ui.Text(month.ToString("MMMM yyyy"), 16, null, true, true), nav), g);
            if (focus >= 0 && keyed == swell) { swell.UpdateLayout(); nav.Children[focus].Focus(); }
        }
        Month(); void T(int m) { timerEnd = DateTime.UtcNow.AddMinutes(m); timerRang = false; chosen = null; Close(); }
        return Ui.Col(16, Ui.Split(Live(() => DateTime.Now.ToString(set.Clock24 ? "HH:mm" : "h:mm tt"), 34), Ui.Text(today.ToString("dddd d MMMM"), 15, Theme.Dim)), box,
            Ui.Row(8, Ui.Text("Timer", 14, Theme.Dim), Ui.Btn("5 min", () => T(5), Theme.Soft), Ui.Btn("10 min", () => T(10), Theme.Soft), Ui.Btn("25 min", () => T(25), Theme.Soft), Ui.Btn("60 min", () => T(60), Theme.Soft)));
    }
    static string M(TimeSpan t) => t.TotalHours >= 1 ? $"{(int)t.TotalHours}:{t:mm\\:ss}" : t.ToString(@"m\:ss");
    Grid Bar_(Func<double> f)
    {
        var fill = new Border { Height = 6, CornerRadius = new(3), Background = Theme.Accent, HorizontalAlignment = HorizontalAlignment.Left }; var g = new Grid(); g.Children.Add(new Border { Height = 6, CornerRadius = new(3), Background = Theme.Soft }); g.Children.Add(fill);
        void Set() { var v = f(); fill.Width = double.IsFinite(v) ? Math.Clamp(v, 0, 1) * 472 : 0; } Set(); live.Add(Set); return g;
    }
    FrameworkElement MusicPanel()
    {
        var art = new ContentControl { Content = Art(76), Focusable = false }; var last = media.Title; var lastArt = media.Art; live.Add(() => { if (last != media.Title || lastArt != media.Art) { last = media.Title; lastArt = media.Art; art.Content = Art(76); } });
        var title = Live(() => media.Title, 19); title.MaxWidth = 236; var who = Live(() => media.Artist, 13, false, Theme.Dim); who.MaxWidth = 236; title.HorizontalAlignment = who.HorizontalAlignment = HorizontalAlignment.Left;
        var play = Ui.Glyph("\uE769"); play.Foreground = Theme.Bar; live.Add(() => play.Text = media.Playing ? "\uE769" : "\uE768"); play.Text = media.Playing ? "\uE769" : "\uE768";
        var btns = Ui.Row(6, Ui.Btn(Ui.Glyph("\uE892"), () => media.Do("prev"), pad: new(11), name: "Previous"), Ui.Btn(play, () => { media.Do("play"); foreach (var f in live) f(); }, Theme.Accent, pad: new(13), name: "Play or pause"), Ui.Btn(Ui.Glyph("\uE893"), () => media.Do("next"), pad: new(11), name: "Next")); btns.VerticalAlignment = VerticalAlignment.Center;
        return Ui.Col(14, Ui.Split(Ui.Row(14, art, Ui.Col(2, title, who)), btns), Bar_(() => media.Pos / media.Len), Ui.Split(Live(() => M(media.Pos), 13, true, Theme.Dim), Live(() => M(media.Len), 13, true, Theme.Dim)));
    }
    FrameworkElement Meter(Func<string> v, string cap) => Ui.Col(2, Live(v, 18), Ui.Text(cap, 13, Theme.Dim));
    FrameworkElement Meters()
    {
        var g = new System.Windows.Controls.Primitives.UniformGrid { Rows = 1 };
        if (stats.Gpu) g.Children.Add(Meter(() => stats.Known ? $"{stats.VramUsed:0.0} of {stats.VramTotal:0} GB" : "–", "Graphics memory"));
        g.Children.Add(Meter(() => $"{stats.RamUsed:0.0} of {stats.RamTotal:0} GB", "Memory"));
        if (stats.Gpu) g.Children.Add(Meter(() => stats.Known ? $"{stats.Temp}°C" : "–", "Graphics card")); return g;
    }
    FrameworkElement RenderPanel() => Ui.Col(16,
        Ui.Split(Ui.Col(2, Ui.Text("Rendering", 19, null, true, true), Live(() => video.Left + (video.Waiting > 0 ? $", {video.Waiting} more waiting" : ""), 13, false, Theme.Dim)), Live(Pct, 30)),
        Bar_(() => video.Percent / 100), Meters(), DeepBox(), Ui.Text("The percentage is an estimate from your past renders.", 12, Theme.Dim));
    FrameworkElement PcPanel() => Ui.Col(18, Meters(), DeepBox());

    FrameworkElement? DeepBox()
    {
        if (!deep.Available) return null; var box = new ContentControl { Focusable = false };
        void Say(string s) { box.Content = Ui.Text(s, 14, Theme.Dim); Fit(); }
        async Task Try(Func<Task> f) { try { await f(); } catch (Exception e) { Log.Write("Deep work: " + e.Message); Say("Deep Work did not answer. Details are in ledge.log."); } }
        void Idle() { box.Content = Ui.Row(8, Ui.Btn("Free up memory", () => _ = Try(Preview), Theme.Soft), Ui.Btn("Open renderer", () => { try { Process.Start(new ProcessStartInfo(set.RenderOpenUrl == "" ? set.RenderUrl : set.RenderOpenUrl) { UseShellExecute = true }); } catch { } Close(); }, Theme.Soft)); }
        async Task Preview()
        {
            Say("Checking open apps…");
            if (await deep.Active())
            {
                if (video.Running) { Say("Deep Work is on. Reopen your apps after the render."); return; }
                box.Content = Ui.Row(12, Ui.Text("Deep Work is on.", 14), Ui.Btn("Reopen my apps", () => _ = Try(async () => { Say("Reopening…"); await deep.Reopen(); Idle(); Fit(); }), Theme.Accent, Theme.Bar)); Fit(); return;
            }
            var p = await deep.Preview(); if (p.Apps.Length == 0) { Say("Nothing to close right now."); return; }
            var t = Ui.Text($"This closes {string.Join(", ", p.Apps)} and frees about {p.Gb:0.0} GB. Save your work in them first.", 14); t.TextWrapping = TextWrapping.Wrap;
            box.Content = Ui.Col(12, t, Ui.Row(8, Ui.Btn(p.Apps.Length == 1 ? "Close 1 app" : $"Close {p.Apps.Length} apps", () => _ = Try(async () => { Say("Closing…"); await deep.Close(); Say("Done. Come back here to reopen them."); }), Theme.Accent, Theme.Bar), Ui.Btn("Keep them open", () => { Idle(); Fit(); }, Theme.Soft))); Fit();
        }
        Idle(); return box;
    }
    FrameworkElement TimerPanel() => Ui.Split(Live(Left_, 44), Ui.Row(8, Ui.Btn("Add 1 min", () => { timerEnd = (timerEnd > DateTime.UtcNow ? timerEnd : DateTime.UtcNow)?.AddMinutes(1); timerRang = false; Refresh(); }, Theme.Soft), Ui.Btn("Stop timer", () => { timerEnd = null; Close(); }, Theme.Accent, Theme.Bar)));

    // ---------- search ----------
    TextBox? box; List<Hit> hits = new(); int sel; StackPanel? list; int version;
    public void OpenSearch()
    {
        if (hidden) return; if (panel != "") Close(); Remember(Native.GetForegroundWindow());
        Search.Warm(set); Open("search"); keyed = swell; Ui.Activatable(swell, true); Native.Focus(new WindowInteropHelper(swell).Handle); swell.Activate(); swell.UpdateLayout(); Keyboard.Focus(box);
        swell.Dispatcher.BeginInvoke(DispatcherPriority.Input, () => { if (panel == "search" && !box!.IsKeyboardFocused) { swell.Activate(); Keyboard.Focus(box); } });
    }
    FrameworkElement SearchPanel()
    {
        box = new TextBox { Background = Brushes.Transparent, BorderThickness = new(0), Foreground = Theme.Ink, CaretBrush = Theme.Accent, FontFamily = Theme.Num, FontWeight = FontWeights.SemiBold, FontSize = 23, SelectionBrush = Theme.Accent, Padding = new(0) }; System.Windows.Automation.AutomationProperties.SetName(box, "Search");
        var hint = Ui.Text("Search, or try 18% of 240", 23, Theme.Dim, true); hint.IsHitTestVisible = false; hint.Margin = new(3, 0, 0, 0); var g = new Grid(); g.Children.Add(hint); g.Children.Add(box);
        list = new StackPanel { MinHeight = 39 }; box.TextChanged += (_, _) => { hint.Visibility = box.Text == "" ? Visibility.Visible : Visibility.Hidden; Find(); };
        Find(); return Ui.Col(12, g, new Border { Height = 1, Background = Theme.Soft }, list);
    }
    async void Find()
    {
        var q = box!.Text; int v = ++version; sel = 0; hits = Search.Quick(q, set); var quick = hits.Take(7).ToList(); var web = Search.Web(q.Trim()); if (q.Trim() != "") hits = quick.Append(web).ToList(); Show();
        if (q.Trim().Length < 3) return; await Task.Delay(140); if (v != version) return; var files = await Task.Run(() => Search.Files(q)); if (v != version || files.Count == 0) return; await Windows_.Fetch(files, () => v == version); if (v != version || panel != "search") return;
        // Files arrive a moment later. The line already picked stays picked and the first line never changes, so Enter runs what was on screen when you pressed it.
        var cur = sel < hits.Count ? hits[sel] : null; var keep = quick.Take(Math.Max(sel + 1, Math.Max(3, 7 - files.Count))).ToList();
        hits = (keep.Count == 0 ? files.Prepend(web) : keep.Concat(files).Take(7).Append(web)).ToList(); sel = cur == null ? 0 : Math.Max(0, hits.IndexOf(cur)); Show();
    }
    void Show()
    {
        list!.Children.Clear();
        for (int i = 0; i < hits.Count && i < 8; i++)
        {
            var h = hits[i]; var ic = h.IconKey != null ? Windows_.Icon(h.IconKey, null, 32) : null; FrameworkElement pic = ic != null ? new Image { Source = ic, Width = 22, Height = 22 } : Ui.Glyph(h.Glyph, 18); pic.Width = 24;
            var t = Ui.Text(h.Title, h.Big ? 20 : 14, null, h.Big, h.Big); t.MaxWidth = 300; var c = Ui.Text(h.Hint, 13, Theme.Dim); c.MaxWidth = 120;
            var b = Ui.Btn(Ui.Split(Ui.Row(12, pic, t), c), () => Run(h), i == sel ? Theme.Soft : null, pad: new(10, 0, 10, 0)); System.Windows.Automation.AutomationProperties.SetName(b, h.Title); b.HorizontalContentAlignment = HorizontalAlignment.Stretch; b.Height = 39; b.Focusable = false; list.Children.Add(b);
        }
        if (hits.Count == 0) list.Children.Add(new Border { Padding = new(10), Child = Ui.Text("Type an app, a file, a sum, or “timer 10 min”.", 14, Theme.Dim) });
        if (panel == "search") Fit();
    }
    IntPtr asked; // the window you were in when a question was asked, in case the answer is Cancel
    void Run(Hit h) { asked = lastFg; if (!h.Back) lastFg = 0; Close(); h.Run(); }
    void SwellKey(object s, KeyEventArgs e)
    {
        if (e.Key == Key.Escape) { Close(); e.Handled = true; }
        if (panel != "search" || hits.Count == 0) return;
        if (e.Key == Key.Enter) { Run(hits[sel]); e.Handled = true; }
        else if (e.Key is Key.Down or Key.Up) { int n = Math.Min(8, hits.Count); sel = (sel + (e.Key == Key.Down ? 1 : n - 1)) % n; Show(); e.Handled = true; }
    }

    // ---------- apps, left ----------
    void BuildApps()
    {
        wins = Windows_.List(); var fg = Windows_.Listed(wins, Native.GetForegroundWindow()); var groups = wins.GroupBy(w => w.Key).ToDictionary(g => g.Key, g => g.ToList());
        // Keep the order steady: pinned first, then in the order apps were first seen.
        order.RemoveAll(k => !groups.ContainsKey(k) || set.Pins.Contains(k)); foreach (var k in groups.Keys) if (!set.Pins.Contains(k) && !order.Contains(k)) order.Add(k);
        var all = set.Pins.Concat(order).ToList(); var key = string.Join("|", all.Select(k => k + (groups.TryGetValue(k, out var g) ? g.Count + (g.Any(w => w.H == fg) ? "*" : "") : "0"))) + AppIndex.Apps.Count;
        if (key == appsKey) return; if (apps.IsMouseCaptureWithin) { windowsChanged = true; return; } appsKey = key; // not while a button is held down, or it would be gone before you let go
        apps.Children.Clear(); double size = Math.Min(42, set.Height - 6);
        apps.Children.Add(Sized(Ui.Btn(Ui.Glyph("\uE721", 18), () => { if (panel == "search") Close(); else if (!JustShut("search")) OpenSearch(); }, pad: new(0), name: "Search"), size));
        double room = Ui.Screen(strip).Width / 2 - 330; int max = Math.Max(1, (int)(room / size)); var rest = new List<string>();
        // On a small screen the open apps come first, and the rest go behind one button.
        if (all.Count > max) { var keep = all.OrderBy(k => groups.ContainsKey(k) ? 0 : 1).Take(max - 1).ToHashSet(); rest = all.Where(k => !keep.Contains(k)).ToList(); all = all.Where(keep.Contains).ToList(); }
        foreach (var k in all)
        {
            groups.TryGetValue(k, out var ws); var exe = ws?[0].Exe; var g = new Grid { Width = size, Height = size }; var ic = Windows_.Icon(k, exe);
            g.Children.Add(ic != null ? new Image { Source = ic, Width = 26, Height = 26 } : Ui.Glyph("\uECAA", 20)); if (g.Children[0] is Image im) RenderOptions.SetBitmapScalingMode(im, BitmapScalingMode.HighQuality);
            if (ws != null) { bool on = ws.Any(w => w.H == fg); g.Children.Add(new Border { Width = on ? 16 : ws.Count > 1 ? 10 : 5, Height = 3, CornerRadius = new(1.5), Background = on ? Theme.Accent : Theme.Dim, VerticalAlignment = VerticalAlignment.Bottom, HorizontalAlignment = HorizontalAlignment.Center }); }
            var name = Windows_.Name(k, exe, groups.GetValueOrDefault(k)?[0].Title); IntPtr at = 0; var b = Sized(Ui.Btn(g, () => { ClickApp(k, at); at = 0; }, pad: new(0), name: name), size);
            b.PreviewMouseLeftButtonDown += (_, _) => at = Native.GetForegroundWindow(); // pressing the button can close search, which changes what is in front
            b.MouseDown += (_, e) => { if (e.ChangedButton == MouseButton.Middle) Windows_.Launch(k, exe); }; b.MouseRightButtonUp += (_, e) => { e.Handled = true; AppMenu(k, name); }; apps.Children.Add(b);
        }
        if (rest.Count > 0) apps.Children.Add(Sized(Ui.Btn(Ui.Glyph("\uE712", 16), () => Pop(rest.Select(k => (object)Item(Windows_.Name(k, groups.GetValueOrDefault(k)?[0].Exe, groups.GetValueOrDefault(k)?[0].Title).Replace("_", "__"), () => ClickApp(k))).ToArray()), pad: new(0), name: "More apps"), size));
    }
    readonly List<string> order = new();
    static Button Sized(Button b, double s) { b.Width = b.Height = s; b.VerticalAlignment = VerticalAlignment.Center; return b; }
    void ClickApp(string k, IntPtr at = 0)
    {
        var ws = Windows_.List().Where(w => w.Key == k).ToList(); if (ws.Count == 0) { Windows_.Launch(k); return; }
        var fg = Windows_.Listed(ws, at != 0 ? at : Native.GetForegroundWindow()); var i = ws.FindIndex(w => w.H == fg);
        if (i < 0) Native.Focus(ws[0].H); else if (ws.Count == 1) Native.Minimise(fg); else Native.Focus(ws[^1].H); // the least recent one, so clicks go round all of them
    }

    // ---------- status, right ----------
    readonly List<Action> rightLive = new();
    void BuildRight()
    {
        right.Children.Clear(); rightLive.Clear();
        if (set.ShowVram || set.ShowTemp) stats.UseGpu();
        void Stat(string cap, Func<string> f) { var v = Ui.Text(f(), 15, null, true, true); rightLive.Add(() => { var s = f(); if (v.Text != s) v.Text = s; }); right.Children.Add(Ui.Btn(Ui.Row(7, Ui.Text(cap, 12, Theme.Dim), v), () => { if (panel == "pc") Close(); else if (!JustShut("pc")) Open("pc"); }, pad: new(10, 8, 10, 8), name: "Memory and graphics")); }
        if (set.ShowVram && stats.Gpu) Stat("VRAM", () => stats.Known ? $"{stats.VramUsed:0.0} GB" : "–"); if (set.ShowRam) Stat("RAM", () => $"{stats.RamPct}%"); if (set.ShowTemp && stats.Gpu) Stat("GPU", () => stats.Known ? $"{stats.Temp}°" : "–");
        if (set.HideTaskbar) right.Children.Add(Ui.Btn(Ui.Glyph(set.Top ? "\uE70D" : "\uE70E", 12), () => { if (sideOpen && sideKind == "tray") CloseSide(); else OpenTray(); }, pad: new(10), name: "Icons from other apps"));
        var ng = Ui.Glyph(net); var sg = Ui.Glyph(sound); var quick = Ui.Btn(Ui.Row(12, ng, sg), () => { if (sideOpen && sideKind == "controls") CloseSide(); else OpenSide(); }, pad: new(10), name: "Quick controls");
        bool told = false; void Signs() { if (told && ng.Text == net && sg.Text == sound) return; told = true; ng.Text = net; sg.Text = sound; var say = Net.Name(net) + (sound == "\uE74F" ? ", no sound" : ""); quick.ToolTip = Ui.Tip(say); System.Windows.Automation.AutomationProperties.SetHelpText(quick, say); }
        rightLive.Add(Signs); right.Children.Add(quick);
        if (set.ShowClock)
        {
            var t = Ui.Text("", 18, null, true, true);
            void Now() { var a = DateTime.Now.ToString(set.Clock24 ? "HH:mm" : "h:mm tt"); if (t.Text != a) t.Text = a; }
            Now(); rightLive.Add(Now); right.Children.Add(Ui.Btn(t, () => { if (panel == "clock") Close(); else if (!JustShut("clock")) Open("clock"); }, pad: new(10, 6, 10, 6), name: "Time and calendar"));
        }
        foreach (FrameworkElement e in right.Children) e.VerticalAlignment = VerticalAlignment.Center;
    }
    public void OpenSide()
    {
        if (hidden) return; if (panel != "") Close(); CloseSide(); sideKind = "controls";
        var g = new System.Windows.Controls.Primitives.UniformGrid { Columns = 2, Margin = new(-4) };
        async void Radio(string n, Windows.Devices.Radios.RadioKind k)
        {
            var cap = Ui.Text("Checking…", 12); var t = Tile(n, cap, out var paint); g.Children.Add(t); var r = await Radios.Get(k); if (r == null) { cap.Text = "Not available"; t.IsEnabled = false; return; }
            void P() { bool on = r.State == Windows.Devices.Radios.RadioState.On; cap.Text = on ? "On" : "Off"; paint(on); } P(); t.Click += async (_, _) => { if (!await Radios.Set(r, r.State != Windows.Devices.Radios.RadioState.On)) cap.Text = "Windows said no"; else P(); };
        }
        Radio("Wi-Fi", Windows.Devices.Radios.RadioKind.WiFi); Radio("Bluetooth", Windows.Devices.Radios.RadioKind.Bluetooth);
        { var cap = Ui.Text("", 12); var t = Tile("Mute", cap, out var paint); void P() { bool m = Sound.Muted; cap.Text = m ? "Sound is off" : "Sound is on"; paint(m); } P(); t.Click += (_, _) => { Sound.Muted = !Sound.Muted; P(); }; if (!Sound.Any) { cap.Text = "No sound device"; t.IsEnabled = false; } g.Children.Add(t); }
        { var t = Tile("Settings", Ui.Text("Change the bar", 12), out _); t.Click += (_, _) => { CloseSide(); OpenSettings(); }; g.Children.Add(t); }
        FrameworkElement Line(string n, Slider s) { var r = new Grid(); r.ColumnDefinitions.Add(new() { Width = new(84) }); r.ColumnDefinitions.Add(new()); r.Children.Add(Ui.Text(n)); Grid.SetColumn(s, 1); r.Children.Add(s); return r; }
        var bright = new ContentControl { Focusable = false }; 
        var vol = Ui.Slider(Sound.Level, v => Sound.Level = v, "Volume"); if (!Sound.Any) { vol.IsEnabled = false; vol.Opacity = .45; }
        ShowSide(Ui.Col(14, g, Line("Volume", vol), bright));
        AddBrightness();
        async void AddBrightness()
        {
            try { var v = await Brightness.Get(); if (v < 0) Log.Write("Brightness: this monitor did not answer."); else if (sideOpen && sideKind == "controls") { bright.Content = Line("Brightness", Ui.Slider(v, x => Brightness.Set((int)x), "Brightness")); FitSide(); } }
            catch (Exception e) { Log.Write("Brightness: " + e); }
        }
    }
    void FitSide() { var w = side.Want(); side.Grow(w.Width, w.Height); }
    void ShowSide(FrameworkElement content)
    {
        sideOpen = true; wasDown = true; bool isl = set.Shape == BarShape.Islands; double over = isl ? 0 : set.Height - 14;
        var wrap = new Border { Padding = new(0, set.Top ? over : 0, 0, set.Top ? 0 : over), Child = new Border { Width = 320, Padding = new(20), Child = content } };
        side.Place(set); SideTop();
        side.Put(wrap, true, true); side.Grow(320, isl ? 1 : set.Height, false); FitSide(); watch.Start();
    }
    /// <summary>Icons other apps keep in the notification area, with the same clicks as usual.</summary>
    public void OpenTray()
    {
        if (hidden) return; if (panel != "") Close(); CloseSide(); sideKind = "tray"; var host = new ContentControl { Focusable = false }; bool twice = false;
        // The panel stays until a second click can no longer come. Closed sooner, that click would land on the window behind.
        var wait = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(Native.GetDoubleClickTime()) }; wait.Tick += (_, _) => { wait.Stop(); Shut(); };
        void Shut() { if (sideOpen && trayHost == host) CloseSide(); }
        void Fill()
        {
            var list = tray.Icons.ToList(); if (list.Count == 0) { host.Content = Ui.Text("No app is using a tray icon right now.", 14, Theme.Dim); return; }
            var g = new WrapPanel { Margin = new(-4) };
            foreach (var i in list)
            {
                var im = new Image { Source = i.Image, Width = 20, Height = 20 }; var b = Ui.Btn(im, () => { if (twice) { Shut(); return; } TrayHost.Click(i, false); wait.Stop(); wait.Start(); }, pad: new(0), name: i.Tip == "" ? "Icon without a name" : i.Tip); b.Width = b.Height = 44; b.Margin = new(4);
                b.ContextMenuOpening += (_, e) => { if (e.CursorLeft >= 0) return; e.Handled = true; TrayHost.Click(i, true); wait.Stop(); wait.Start(); }; // the menu key or Shift+F10
                b.MouseDoubleClick += (_, e) => { if (e.ChangedButton != MouseButton.Left) return; wait.Stop(); twice = true; TrayHost.Click(i, false, true); }; b.MouseRightButtonUp += (_, e) => { e.Handled = true; CloseSide(); TrayHost.Click(i, true); }; g.Children.Add(b);
            }
            host.Content = g;
        }
        Fill(); trayHost = host; ShowSide(host);
    }
    ContentControl? trayHost;
    Button Tile(string n, TextBlock cap, out Action<bool> paint)
    {
        var a = Ui.Text(n, 14, bold: true); var b = Ui.Btn(Ui.Col(1, a, cap), () => { }, Theme.Soft, radius: 12, pad: new(12, 10, 12, 10)); System.Windows.Automation.AutomationProperties.SetName(b, n); b.Margin = new(4); b.HorizontalContentAlignment = HorizontalAlignment.Left; cap.Foreground = Theme.Dim;
        paint = on => { b.Background = on ? Theme.Accent : Theme.Soft; b.Tag = on ? Theme.Accent : Theme.Hover; a.Foreground = on ? Theme.Bar : Theme.Ink; cap.Foreground = on ? Theme.Bar : Theme.Dim; }; return b;
    }
    void CloseSide() { if (!sideOpen) return; Leave(side); sideOpen = false; trayHost = null; side.Put(null, false); side.Grow(0, 0, false); }

    // ---------- menus ----------
    static MenuItem Item(string s, Action a) { var i = new MenuItem { Header = s }; i.Click += (_, _) => a(); return i; }
    static void Pop(params object[] items) { var m = new ContextMenu { FontFamily = Theme.Txt, FontSize = 14 }; foreach (var i in items) m.Items.Add(i); m.Placement = System.Windows.Controls.Primitives.PlacementMode.MousePoint; m.IsOpen = true; if (PresentationSource.FromVisual(m) is HwndSource s) Native.SetForegroundWindow(s.Handle); }
    void Menu()
    {
        var shape = new MenuItem { Header = "Shape" }; foreach (var v in Enum.GetValues<BarShape>()) { var i = Item(v.ToString(), () => { set.Shape = v; set.Save(); Apply(); }); i.IsChecked = set.Shape == v; shape.Items.Add(i); }
        Pop(Item("Settings", () => OpenSettings()), shape, Item(set.Top ? "Move to bottom" : "Move to top", () => { set.Top = !set.Top; set.Save(); Apply(); }), Item("Task Manager", () => { try { Process.Start(new ProcessStartInfo("taskmgr") { UseShellExecute = true }); } catch { } }), new Separator(), Item("Quit Ledge", () => Quit()));
    }
    void AppMenu(string k, string name)
    {
        var ws = Windows_.List().Where(w => w.Key == k).ToList(); var l = new List<object>();
        foreach (var w in ws.Take(8)) l.Add(Item((w.Title.Length > 50 ? w.Title[..50] + "…" : w.Title).Replace("_", "__"), () => Native.Focus(w.H))); if (ws.Count > 0) l.Add(new Separator());
        l.Add(Item("Open " + (ws.Count > 0 ? "a new window" : name.Replace("_", "__")), () => Windows_.Launch(k, ws.FirstOrDefault()?.Exe)));
        l.Add(set.Pins.Contains(k) ? Item("Unpin", () => { set.Pins.Remove(k); set.Save(); BuildApps(); }) : Item("Pin", () => { set.Pins.Add(k); set.Save(); BuildApps(); }));
        if (ws.Count > 0) l.Add(Item(ws.Count == 1 ? "Close window" : $"Close {ws.Count} windows", () => { foreach (var w in ws) Native.CloseWindow(w.H); })); Pop(l.ToArray());
    }
    public void Switch(string c) => switcher.Do(c, false);
}
