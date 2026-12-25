using System.Windows.Input;
using System.Windows.Interop;
using Microsoft.Win32;
namespace Ledge;

class SettingsWindow : Window
{
    readonly Settings s; readonly Bar bar; Action sync = () => { }; const string Run = @"Software\Microsoft\Windows\CurrentVersion\Run", Approved = @"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run";
    public SettingsWindow(Settings set, Bar b, Action quit)
    {
        s = set; bar = b; Title = "Ledge settings"; Width = 620; Height = 760; MinWidth = 520; MinHeight = 420; WindowStartupLocation = WindowStartupLocation.CenterScreen; Background = Theme.Bar; UseLayoutRounding = true; Icon = App.IconImage();
        SourceInitialized += (_, _) => Caption(); Theme.Bar.Changed += Recolour; base.Closed += (_, _) => Theme.Bar.Changed -= Recolour; KeyDown += (_, e) => { if (e.Key == Key.Escape) Close(); };
        var body = Ui.Col(30,
            Group("Look",
                Pick("Shape", Enum.GetNames<BarShape>(), () => s.Shape.ToString(), v => s.Shape = Enum.Parse<BarShape>(v)),
                Pick("Position", ["Top", "Bottom"], () => s.Top ? "Top" : "Bottom", v => s.Top = v == "Top"),
                Pick("Colours", ["Wallpaper", "Monsoon", "Dusk", "Salt"], () => s.Colours, v => s.Colours = v),
                Pick("Lettering", Theme.Letterings.Keys.ToArray(), () => s.Lettering, v => s.Lettering = v),
                Line("Bar height", null, HeightSlider())),
            Group("Wallpaper", Pickers.Wallpaper(s, () => sync()), Toggle("Day and night by the clock", "Night from 7 in the evening to 7 in the morning", () => s.DayNight, v => { s.DayNight = v; Wallpapers.Follow(s); }),
                Line("Your own wallpaper", "The one you had before trying these", Ui.Btn("Put it back", () => { if (!Wallpapers.PutBack(s)) MessageBox.Show(this, "There is no earlier wallpaper to put back.", "Ledge"); }, Theme.Soft))),
            Group("Folder looks", Pickers.Folders(this)),
            Group("In the bar",
                Toggle("Graphics memory", null, () => s.ShowVram, v => s.ShowVram = v), Toggle("Memory", null, () => s.ShowRam, v => s.ShowRam = v), Toggle("Graphics card temperature", null, () => s.ShowTemp, v => s.ShowTemp = v), Toggle("Time on the right", null, () => s.ShowClock, v => s.ShowClock = v), Toggle("24-hour clock", null, () => s.Clock24, v => s.Clock24 = v)),
            Group("In the centre",
                Toggle("Song that is playing", null, () => s.Song, v => s.Song = v), Toggle("ComfyUI renders", "Progress is estimated from your past renders", () => s.Render, v => s.Render = v), Codes()),
            Group("Keys and behaviour",
                Toggle("Windows key opens Ledge search", "Windows’ own Start is still in search, as “Windows Start menu”", () => s.WinKey, v => s.WinKey = v), Toggle("Replace Alt+Tab", null, () => s.AltTab, v => s.AltTab = v),
                Toggle("Hide the Windows taskbar", "It comes back when you quit Ledge", () => s.HideTaskbar, v => s.HideTaskbar = v), Toggle("Hide during full-screen games and video", "Also turns off Ledge’s keyboard shortcuts until you leave", () => s.HideInFullScreen, v => s.HideInFullScreen = v), Startup()),
            Ui.Split(Ui.Text("Ledge 0.1. It keeps no usage data.", 13, Theme.Dim), Ui.Btn("Quit Ledge", quit, Theme.Soft)));
        var bars = new Style(typeof(System.Windows.Controls.Primitives.ScrollBar)); bars.Setters.Add(new Setter(TemplateProperty, System.Windows.Markup.XamlReader.Parse("<ControlTemplate xmlns='http://schemas.microsoft.com/winfx/2006/xaml/presentation' TargetType='ScrollBar'><Track Name='PART_Track' xmlns:x='http://schemas.microsoft.com/winfx/2006/xaml' x:Name='PART_Track' IsDirectionReversed='True'><Track.Thumb><Thumb><Thumb.Template><ControlTemplate><Border Width='6' CornerRadius='3' Background='{DynamicResource Hover}'/></ControlTemplate></Thumb.Template></Thumb></Track.Thumb></Track></ControlTemplate>".Replace("Name='PART_Track' xmlns:x", "xmlns:x")))); Ui.Skin(this); Resources[typeof(System.Windows.Controls.Primitives.ScrollBar)] = bars;
        Content = new ScrollViewer { Content = new Border { Padding = new(30, 26, 30, 28), Child = body }, VerticalScrollBarVisibility = ScrollBarVisibility.Auto };
    }
    void Recolour(object? o, EventArgs e) => Caption();
    void Caption() { var h = new WindowInteropHelper(this).Handle; if (h == 0) return; int C(Color c) => c.R | c.G << 8 | c.B << 16; int a = C(Theme.Bar.Color), t = C(Theme.Ink.Color); Native.DwmSetWindowAttribute(h, 35, ref a, 4); Native.DwmSetWindowAttribute(h, 36, ref t, 4); }
    void Changed() { s.Save(); bar.Apply(); }
    static FrameworkElement Group(string t, params UIElement[] rows) => Ui.Col(14, new UIElement[] { Ui.Text(t, 20, null, true, true) }.Concat(rows).ToArray());
    static FrameworkElement Line(string n, string? note, UIElement c)
    { FrameworkElement l = Ui.Text(n); if (note != null) { var t = Ui.Text(note, 12, Theme.Dim); t.TextWrapping = TextWrapping.Wrap; l = Ui.Col(1, l, t); } l.VerticalAlignment = VerticalAlignment.Center; l.Margin = new(0, 0, 16, 0); return Ui.Split(l, c); }
    FrameworkElement HeightSlider()
    { var t = new System.Windows.Threading.DispatcherTimer { Interval = TimeSpan.FromMilliseconds(250) }; t.Tick += (_, _) => { t.Stop(); Changed(); }; var x = Ui.Slider(s.Height, v => { s.Height = Math.Round(v); t.Stop(); t.Start(); }, "Bar height", 40, 60); x.Width = 220; return x; }
    FrameworkElement Pick(string n, string[] opts, Func<string> get, Action<string> put)
    {
        var row = new StackPanel { Orientation = Orientation.Horizontal }; void Paint()
        { bool held = row.IsKeyboardFocusWithin; row.Children.Clear(); foreach (var o in opts) { bool on = get() == o; var b = Ui.Btn(o, () => { put(o); Changed(); Paint(); }, on ? Theme.Accent : Theme.Soft, on ? Theme.Bar : null, pad: new(13, 7, 13, 7)); System.Windows.Automation.AutomationProperties.SetItemStatus(b, on ? "Selected" : ""); b.Margin = new(4, 0, 0, 0); row.Children.Add(b); if (on && held) { row.UpdateLayout(); b.Focus(); } } }
        Paint(); return Line(n, null, row);
    }
    static CheckBox Switch(string n, bool on)
    {
        var x = "<ControlTemplate xmlns='http://schemas.microsoft.com/winfx/2006/xaml/presentation' xmlns:x='http://schemas.microsoft.com/winfx/2006/xaml' TargetType='CheckBox'><Border x:Name='t' Width='44' Height='24' CornerRadius='12' Background='{DynamicResource Hover}'><Ellipse x:Name='k' Width='16' Height='16' Fill='{DynamicResource Ink}' HorizontalAlignment='Left' Margin='4,0'/></Border><ControlTemplate.Triggers><Trigger Property='IsChecked' Value='True'><Setter TargetName='t' Property='Background' Value='{DynamicResource Accent}'/><Setter TargetName='k' Property='HorizontalAlignment' Value='Right'/><Setter TargetName='k' Property='Fill' Value='{DynamicResource Bar}'/></Trigger><Trigger Property='IsKeyboardFocused' Value='True'><Setter TargetName='t' Property='BorderBrush' Value='{DynamicResource Ink}'/><Setter TargetName='t' Property='BorderThickness' Value='2'/><Setter TargetName='k' Property='Margin' Value='2,0'/></Trigger></ControlTemplate.Triggers></ControlTemplate>";
        var c = new CheckBox { IsChecked = on, Template = (ControlTemplate)System.Windows.Markup.XamlReader.Parse(x), Cursor = Cursors.Hand, VerticalAlignment = VerticalAlignment.Center, FocusVisualStyle = null }; System.Windows.Automation.AutomationProperties.SetName(c, n); return Ui.Skin(c);
    }
    FrameworkElement Toggle(string n, string? note, Func<bool> get, Action<bool> put) { var c = Switch(n, get()); sync += () => c.IsChecked = get(); c.Click += (_, _) => { put(c.IsChecked == true); Changed(); }; return Line(n, note, c); }
    FrameworkElement Codes()
    {
        var c = Switch("Login codes", s.LoginCodes);
        c.Click += async (_, _) => { bool on = c.IsChecked == true; if (on && !await bar.UseCodes(true)) { c.IsChecked = false; MessageBox.Show(this, "Windows has not given Ledge access to notifications. Open Windows Settings, Privacy and security, Notifications, and allow desktop apps, then try again.", "Ledge"); return; } s.LoginCodes = on; Changed(); };
        return Line("Login codes", "Reads your Windows notifications on this PC to find sign-in codes", c);
    }
    FrameworkElement Startup()
    {
        // Turned off in Task Manager, the entry stays and Windows keeps its own mark elsewhere. An odd first byte means off.
        using var k = Registry.CurrentUser.OpenSubKey(Run); using var a = Registry.CurrentUser.OpenSubKey(Approved); bool off = a?.GetValue("Ledge") is byte[] { Length: > 0 } b && (b[0] & 1) == 1;
        var c = Switch("Start with Windows", k?.GetValue("Ledge") != null && !off);
        c.Click += (_, _) => { using var w = Registry.CurrentUser.CreateSubKey(Run); if (c.IsChecked == true) { w.SetValue("Ledge", $"\"{Environment.ProcessPath}\""); using var ap = Registry.CurrentUser.OpenSubKey(Approved, true); ap?.DeleteValue("Ledge", false); } else w.DeleteValue("Ledge", false); }; return Line("Start with Windows", null, c);
    }
}
