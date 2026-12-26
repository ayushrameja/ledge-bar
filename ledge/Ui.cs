using System.Windows.Documents;
using System.Windows.Input;
using System.Windows.Interop;
using System.Windows.Media.Animation;
using System.Windows.Shapes;
namespace Ledge;

/// <summary>Small building blocks shared by every window.</summary>
static class Ui
{
    /// <summary>Templates freeze any brush placed in them directly, which would stop recolouring; binding through this avoids that.</summary>
    public class Live { public Brush Accent => Theme.Accent; }
    /// <summary>Gives one control the palette by name. (App-wide resources get frozen too.)</summary>
    public static T Skin<T>(T e) where T : FrameworkElement
    { foreach (var (n, b) in new[] { ("Bar", Theme.Bar), ("Ink", Theme.Ink), ("Accent", Theme.Accent), ("Soft", Theme.Soft), ("Hover", Theme.Hover) }) e.Resources[n] = b; return e; }
    public static readonly FontFamily Icons = new("Segoe Fluent Icons, Segoe MDL2 Assets");
    /// <summary>The main screen in WPF units, at the scale this window has now. WPF's own figure keeps the scale the app started with.</summary>
    public static Size Screen(Visual v) { var s = Native.Screen; var k = VisualTreeHelper.GetDpi(v).DpiScaleX; return new(s.R / k, s.B / k); }
    public static TextBlock Text(string s, double size = 14, Brush? b = null, bool num = false, bool bold = false)
    {
        var t = new TextBlock { Text = s, FontSize = size, Foreground = b ?? Theme.Ink, FontFamily = num ? Theme.Num : Theme.Txt, FontWeight = bold ? FontWeights.SemiBold : FontWeights.Normal, VerticalAlignment = VerticalAlignment.Center, TextTrimming = TextTrimming.CharacterEllipsis };
        if (num) Typography.SetNumeralAlignment(t, FontNumeralAlignment.Tabular); return t; // digits of one width, so a running clock does not twitch
    }
    public static TextBlock Glyph(string g, double size = 17) => new() { Text = g, FontFamily = Icons, FontSize = size, Foreground = Theme.Ink, VerticalAlignment = VerticalAlignment.Center, HorizontalAlignment = HorizontalAlignment.Center };
    public static StackPanel Row(double gap, params UIElement?[] kids) => Stack(Orientation.Horizontal, gap, kids);
    public static StackPanel Col(double gap, params UIElement?[] kids) => Stack(Orientation.Vertical, gap, kids);
    static StackPanel Stack(Orientation o, double gap, UIElement?[] kids)
    {
        var s = new StackPanel { Orientation = o }; bool first = true;
        foreach (var k in kids) { if (k == null) continue; if (!first && k is FrameworkElement f) f.Margin = o == Orientation.Horizontal ? new(f.Margin.Left + gap, f.Margin.Top, f.Margin.Right, f.Margin.Bottom) : new(f.Margin.Left, f.Margin.Top + gap, f.Margin.Right, f.Margin.Bottom); s.Children.Add(k); first = false; }
        return s;
    }
    public static Grid Split(UIElement left, UIElement right)
    { var g = new Grid(); g.ColumnDefinitions.Add(new()); g.ColumnDefinitions.Add(new() { Width = GridLength.Auto }); Grid.SetColumn(right, 1); g.Children.Add(left); g.Children.Add(right); return g; }

    /// <summary>A real button (keyboard and screen readers work) with none of the stock Windows look.</summary>
    public static Button Btn(object content, Action click, Brush? bg = null, Brush? fg = null, double radius = 10, Thickness? pad = null, string? name = null, Brush? hover = null)
    {
        var b = new Button { Content = content is string s ? Text(s, 14, fg, bold: true) : content, Background = bg ?? Brushes.Transparent, Padding = pad ?? new(14, 8, 14, 8), Cursor = Cursors.Hand, Tag = hover ?? Theme.Hover, FocusVisualStyle = Focus, SnapsToDevicePixels = true };
        var f = new FrameworkElementFactory(typeof(Border)); f.Name = "b"; f.SetValue(Border.CornerRadiusProperty, new CornerRadius(radius));
        f.SetBinding(Border.BackgroundProperty, new System.Windows.Data.Binding("Background") { RelativeSource = System.Windows.Data.RelativeSource.TemplatedParent });
        f.SetBinding(Border.PaddingProperty, new System.Windows.Data.Binding("Padding") { RelativeSource = System.Windows.Data.RelativeSource.TemplatedParent });
        var c = new FrameworkElementFactory(typeof(ContentPresenter)); c.SetBinding(FrameworkElement.HorizontalAlignmentProperty, new System.Windows.Data.Binding("HorizontalContentAlignment") { RelativeSource = System.Windows.Data.RelativeSource.TemplatedParent }); c.SetValue(FrameworkElement.VerticalAlignmentProperty, VerticalAlignment.Center); f.AppendChild(c);
        var t = new ControlTemplate(typeof(Button)) { VisualTree = f };
        var tr = new Trigger { Property = UIElement.IsMouseOverProperty, Value = true };
        tr.Setters.Add(bg == null || bg == Theme.Soft ? new Setter(Border.BackgroundProperty, new System.Windows.Data.Binding("Tag") { RelativeSource = System.Windows.Data.RelativeSource.TemplatedParent }, "b") : new Setter(UIElement.OpacityProperty, .88, "b"));
        t.Triggers.Add(tr); b.Template = t; b.Click += (_, _) => click();
        var label = name ?? (content as string); if (label != null) { System.Windows.Automation.AutomationProperties.SetName(b, label); if (name != null) b.ToolTip = Tip(name); }
        return b;
    }
    public static ToolTip Tip(string s) => new() { Content = Text(s, 13), Background = Theme.Bar, BorderBrush = Theme.Hover, Padding = new(10, 6, 10, 6) };
    static readonly Style Focus = MakeFocus();
    static Style MakeFocus()
    {
        var r = new FrameworkElementFactory(typeof(Rectangle)); r.SetBinding(Shape.StrokeProperty, new System.Windows.Data.Binding(nameof(Live.Accent)) { Source = new Live() }); r.SetValue(Shape.StrokeThicknessProperty, 2.0); r.SetValue(Rectangle.RadiusXProperty, 10.0); r.SetValue(Rectangle.RadiusYProperty, 10.0);
        var s = new Style(); s.Setters.Add(new Setter(Control.TemplateProperty, new ControlTemplate(typeof(Control)) { VisualTree = r })); return s;
    }
    public static Slider Slider(double v, Action<double> changed, string name, double min = 0, double max = 100)
    {
        var s = new Slider { Minimum = min, Maximum = max, Value = v, SmallChange = 1, LargeChange = 10, IsMoveToPointEnabled = true, VerticalAlignment = VerticalAlignment.Center, FocusVisualStyle = Focus, Height = 24, Cursor = Cursors.Hand };
        System.Windows.Automation.AutomationProperties.SetName(s, name);
        // A plain track: filled part in the accent colour, round handle.
        var xaml = "<ControlTemplate xmlns='http://schemas.microsoft.com/winfx/2006/xaml/presentation' xmlns:x='http://schemas.microsoft.com/winfx/2006/xaml' TargetType='Slider'><Grid Background='Transparent'><Border x:Name='bg' Height='6' CornerRadius='3' VerticalAlignment='Center'/><Track x:Name='PART_Track'><Track.DecreaseRepeatButton><RepeatButton Command='Slider.DecreaseLarge'><RepeatButton.Template><ControlTemplate><Grid Background='Transparent'><Border Height='6' CornerRadius='3' Background='{DynamicResource Accent}'/></Grid></ControlTemplate></RepeatButton.Template></RepeatButton></Track.DecreaseRepeatButton><Track.IncreaseRepeatButton><RepeatButton Command='Slider.IncreaseLarge'><RepeatButton.Template><ControlTemplate><Grid Background='Transparent'><Border Height='6' CornerRadius='3' Background='{DynamicResource Soft}'/></Grid></ControlTemplate></RepeatButton.Template></RepeatButton></Track.IncreaseRepeatButton><Track.Thumb><Thumb><Thumb.Template><ControlTemplate><Ellipse Width='16' Height='16' Fill='{DynamicResource Accent}'/></ControlTemplate></Thumb.Template></Thumb></Track.Thumb></Track></Grid></ControlTemplate>";
        s.Template = (ControlTemplate)System.Windows.Markup.XamlReader.Parse(xaml);
        s.ValueChanged += (_, e) => changed(e.NewValue); return Skin(s);
    }
    public static void Style(Window w, bool noActivate = true)
    {
        var h = new WindowInteropHelper(w).EnsureHandle(); long x = Native.GetWindowLongPtr(h, -20);
        Native.SetWindowLongPtr(h, -20, (IntPtr)(x | 0x80L | (noActivate ? 0x08000000L : 0L)));
    }
    public static void Activatable(Window w, bool on)
    { var h = new WindowInteropHelper(w).Handle; long x = Native.GetWindowLongPtr(h, -20); Native.SetWindowLongPtr(h, -20, (IntPtr)(on ? x & ~0x08000000L : x | 0x08000000L)); }
}

/// <summary>Draws the one shape that grows out of the bar, with curved shoulders where it meets the edge.</summary>
class SwellShape : FrameworkElement
{
    static DependencyProperty P(string n) => DependencyProperty.Register(n, typeof(double), typeof(SwellShape), new FrameworkPropertyMetadata(0.0, FrameworkPropertyMetadataOptions.AffectsRender));
    public static readonly DependencyProperty ShapeWProperty = P("ShapeW"), ShapeHProperty = P("ShapeH");
    public double ShapeW { get => (double)GetValue(ShapeWProperty); set => SetValue(ShapeWProperty, value); }
    public double ShapeH { get => (double)GetValue(ShapeHProperty); set => SetValue(ShapeHProperty, value); }
    public double Strip = 48, Gap; public bool Top, Island;
    /// <summary>Leaves the part over the bar empty, so buttons underneath stay visible and clickable.</summary>
    public bool KeepBarFree;
    protected override void OnRender(DrawingContext dc)
    {
        double w = ShapeW, h = ShapeH, cx = ActualWidth / 2, H = ActualHeight; if (w < 1 || h < 1 || KeepBarFree && !Island && h <= Strip) return;
        if (Island) { var y0 = Top ? Gap : H - Gap - h; var rr = Math.Min(22, h / 2.6); dc.DrawRoundedRectangle(Theme.Bar, null, new(cx - w / 2, y0, w, h), rr, rr); return; }
        double rise = Math.Max(0, h - Strip), r = Math.Min(22, rise / 2), e = Math.Min(18, rise / 2), x0 = cx - w / 2, x1 = cx + w / 2;
        Point Q(double x, double up) => new(x, Top ? up : H - up); // "up" is the distance from the screen edge
        var cw = Top ? SweepDirection.Counterclockwise : SweepDirection.Clockwise; var cc = Top ? SweepDirection.Clockwise : SweepDirection.Counterclockwise;
        double foot = KeepBarFree ? Strip : 0; var g = new StreamGeometry();
        using (var c = g.Open())
        {
            c.BeginFigure(Q(x0 - e, foot), true, true); c.LineTo(Q(x0 - e, Strip), true, false);
            c.ArcTo(Q(x0, Strip + e), new(e, e), 0, false, cc, true, false); c.LineTo(Q(x0, h - r), true, false);
            c.ArcTo(Q(x0 + r, h), new(r, r), 0, false, cw, true, false); c.LineTo(Q(x1 - r, h), true, false);
            c.ArcTo(Q(x1, h - r), new(r, r), 0, false, cw, true, false); c.LineTo(Q(x1, Strip + e), true, false);
            c.ArcTo(Q(x1 + e, Strip), new(e, e), 0, false, cc, true, false); c.LineTo(Q(x1 + e, foot), true, false);
        }
        g.Freeze(); dc.DrawGeometry(Theme.Bar, null, g);
    }
}

/// <summary>A see-through window on the screen edge holding one SwellShape and its content.</summary>
class SwellWindow : Window
{
    public readonly SwellShape Shape = new(); readonly Grid host = new() { ClipToBounds = true }; readonly ContentControl body = new() { Focusable = false };
    /// <summary>How far from the screen edge the bar sits, when the Windows taskbar is there too.</summary>
    public double Off; double toW, toH; public double BoxW => toW; public double BoxH => toH;
    public SwellWindow()
    {
        WindowStyle = WindowStyle.None; AllowsTransparency = true; Background = Brushes.Transparent; ShowInTaskbar = false; Topmost = true; ResizeMode = ResizeMode.NoResize; ShowActivated = false; UseLayoutRounding = true;
        var g = new Grid(); g.Children.Add(Shape); g.Children.Add(host); host.Children.Add(body); Content = g; host.HorizontalAlignment = HorizontalAlignment.Center;
        host.SetBinding(WidthProperty, new System.Windows.Data.Binding("ShapeW") { Source = Shape }); host.SetBinding(HeightProperty, new System.Windows.Data.Binding("ShapeH") { Source = Shape });
    }
    int veil; // pictures still to be drawn before the window may be seen again
    /// <summary>Out of sight until it is redrawn. Windows moves a window at once but its picture follows a little later, so the old picture would flash in the middle of the screen.</summary>
    void Veil()
    {
        void Cloak(int on) => Native.DwmSetWindowAttribute(new WindowInteropHelper(this).Handle, 13, ref on, 4);
        void Drawn(object? o, EventArgs e) { if (--veil > 0) return; CompositionTarget.Rendering -= Drawn; Cloak(0); }
        bool waiting = veil > 0; veil = 4; Cloak(1); if (!waiting) CompositionTarget.Rendering += Drawn;
    }
    public void Place(Settings s)
    {
        if (IsVisible && Shape.Top != s.Top) Veil();
        Shape.Strip = s.Height; Shape.Top = s.Top; Shape.Island = s.Shape == BarShape.Islands; Shape.Gap = Shape.Island ? 8 : 0;
        host.VerticalAlignment = s.Top ? VerticalAlignment.Top : VerticalAlignment.Bottom; host.Margin = new(0, s.Top ? Shape.Gap : 0, 0, s.Top ? 0 : Shape.Gap);
        Top = s.Top ? Off : Ui.Screen(this).Height - Height - Off; Shape.InvalidateVisual();
    }
    /// <summary>An open panel holds on to the top of its shape, so its lines stay still while the shape grows or shrinks under them. The small resting piece is centred.</summary>
    public void Put(FrameworkElement? e, bool fade, bool panel = false)
    {
        body.Content = e; if (e == null) return;
        e.HorizontalAlignment = HorizontalAlignment.Center; e.VerticalAlignment = panel ? VerticalAlignment.Top : VerticalAlignment.Center;
        if (fade) e.BeginAnimation(OpacityProperty, new DoubleAnimation(0, 1, TimeSpan.FromMilliseconds(220)));
    }
    public Size Want() { if (body.Content is not FrameworkElement e) return default; e.UpdateLayout(); /* lets changes deep inside reach the top before measuring */ e.Measure(new(Width - 40, Height - 20)); return e.DesiredSize; }
    public void Grow(double w, double h, bool animate = true)
    {
        w = Math.Ceiling(w); h = Math.Ceiling(h); if (w == toW && h == toH) return; toW = w; toH = h;
        void A(DependencyProperty p, double v)
        { if (!animate || !SystemParameters.ClientAreaAnimation) { Shape.BeginAnimation(p, null); Shape.SetValue(p, v); } else Shape.BeginAnimation(p, new DoubleAnimation(v, TimeSpan.FromMilliseconds(320)) { EasingFunction = new QuinticEase { EasingMode = EasingMode.EaseOut } }); }
        A(SwellShape.ShapeWProperty, w); A(SwellShape.ShapeHProperty, h);
    }
}
