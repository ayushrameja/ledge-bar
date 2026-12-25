using System.Windows.Interop;
namespace Ledge;

/// <summary>Alt+Tab with live previews. Type letters to narrow the list; let go of Alt to switch.</summary>
class Switcher : Window
{
    const double W = 248, PH = 140; public new event Action? Closed;
    readonly WrapPanel cards = new() { HorizontalAlignment = HorizontalAlignment.Center }; readonly TextBlock head = Ui.Text("", 18, null, true, true); readonly List<(IntPtr id, FrameworkElement slot)> thumbs = new();
    List<Win> all = new(), shown = new(); string filter = ""; int sel; IntPtr hwnd; bool open;
    public Switcher()
    {
        WindowStyle = WindowStyle.None; ResizeMode = ResizeMode.NoResize; ShowInTaskbar = false; Topmost = true; ShowActivated = false; Background = Theme.Bar; Title = "Ledge"; UseLayoutRounding = true;
        head.HorizontalAlignment = HorizontalAlignment.Center; head.Margin = new(0, 0, 0, 14); Content = new Border { Padding = new(20, 18, 20, 12), Child = Ui.Col(0, head, cards) };
    }
    public void Do(string c)
    {
        switch (c)
        {
            case "open": all = Windows_.List(); if (all.Count == 0) { Closed?.Invoke(); return; } filter = ""; open = true; sel = all.Count > 1 ? 1 : 0; Build(); break;
            case "next" when open && shown.Count > 0: sel = (sel + 1) % shown.Count; Mark(); break;
            case "prev" when open && shown.Count > 0: sel = (sel + shown.Count - 1) % shown.Count; Mark(); break;
            case "commit": var pick = open && sel < shown.Count ? shown[sel] : null; Done(); if (pick != null) Native.Focus(pick.H); break;
            case "cancel": Done(); break;
            case "back" when open: if (filter != "") { filter = filter[..^1]; sel = 0; Build(); } break;
            default: if (open && c.Length == 1) { filter += c; sel = 0; Build(); } break;
        }
    }
    void Done() { open = false; Drop(); Hide(); Closed?.Invoke(); }
    void Drop() { foreach (var t in thumbs) Native.DwmUnregisterThumbnail(t.id); thumbs.Clear(); }
    void Build()
    {
        if (hwnd == 0) { Ui.Style(this); hwnd = new WindowInteropHelper(this).Handle; int round = 2; Native.DwmSetWindowAttribute(hwnd, 33, ref round, 4); }
        Drop(); cards.Children.Clear(); shown = all.Where(w => (w.Title + " " + Windows_.Name(w.Key, w.Exe)).Contains(filter, StringComparison.CurrentCultureIgnoreCase)).Take(15).ToList();
        head.Text = filter == "" ? "Type a window’s name" : shown.Count == 0 ? $"No open window matches “{filter}”" : filter; head.Foreground = filter == "" ? Theme.Dim : Theme.Ink;
        int cols = Math.Clamp(filter == "" ? shown.Count : Math.Min(all.Count, 15), 2, Math.Max(2, Math.Min(5, (int)((SystemParameters.PrimaryScreenWidth - 120) / W)))); cards.Width = Math.Min(cols, Math.Max(1, shown.Count)) * W; ((FrameworkElement)Content).MinWidth = cols * W + 40;
        var slots = new List<FrameworkElement>();
        for (int n = 0; n < shown.Count; n++)
        {
            var w = shown[n]; int at = n; var ic = Windows_.Icon(w.Key, w.Exe); var slot = new Border { Height = PH, CornerRadius = new(6), Background = Theme.Soft, Child = ic != null ? new Image { Source = ic, Width = 48, Height = 48 } : null }; slots.Add(slot);
            var t = Ui.Text(w.Title, 13, bold: true); t.MaxWidth = W - 74; var card = new Border { Width = W - 8, Margin = new(4), Padding = new(9), CornerRadius = new(12), BorderThickness = new(3), BorderBrush = Brushes.Transparent, Background = Brushes.Transparent, Child = Ui.Col(8, slot, Ui.Row(8, ic != null ? new Image { Source = ic, Width = 18, Height = 18 } : null, t)) };
            card.MouseLeftButtonUp += (_, _) => { sel = at; Do("commit"); }; cards.Children.Add(card);
        }
        Mark(); ((FrameworkElement)Content).Measure(new(double.PositiveInfinity, double.PositiveInfinity)); var d = ((FrameworkElement)Content).DesiredSize; Width = d.Width; Height = d.Height;
        Left = (SystemParameters.PrimaryScreenWidth - Width) / 2; Top = (SystemParameters.PrimaryScreenHeight - Height) / 2; Show(); UpdateLayout();
        double k = VisualTreeHelper.GetDpi(this).DpiScaleX;
        for (int n = 0; n < shown.Count; n++)
        {
            if (Native.IsIconic(shown[n].H) || Native.DwmRegisterThumbnail(hwnd, shown[n].H, out var id) != 0) continue; thumbs.Add((id, slots[n])); Native.DwmQueryThumbnailSourceSize(id, out var s); if (s.W < 1 || s.H < 1) continue;
            var p = slots[n].TranslatePoint(new(0, 0), this); double sw = slots[n].ActualWidth, r = Math.Min(sw / s.W, PH / s.H), tw = s.W * r, th = s.H * r, x = p.X + (sw - tw) / 2, y = p.Y + (PH - th) / 2;
            var q = new Native.THUMBPROPS { flags = 0x1 | 0x4 | 0x8, opacity = 255, visible = 1, dest = new() { L = (int)(x * k), T = (int)(y * k), R = (int)((x + tw) * k), B = (int)((y + th) * k) } }; Native.DwmUpdateThumbnailProperties(id, ref q);
        }
    }
    void Mark() { for (int i = 0; i < cards.Children.Count; i++) ((Border)cards.Children[i]).BorderBrush = i == sel ? Theme.Accent : Brushes.Transparent; }
}
