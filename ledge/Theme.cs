using System.Windows.Media.Animation;
using System.Windows.Media.Imaging;
namespace Ledge;

/// <summary>Shared brushes. Changing a palette recolours every open window at once.</summary>
static class Theme
{
    public static readonly SolidColorBrush Bar = new(), Ink = new(), Accent = new(), Soft = new(), Dim = new(), Hover = new();
    public static readonly Dictionary<string, string> Letterings = new() { ["Ledge"] = "Bahnschrift, Segoe UI", ["Soft"] = "Segoe UI Variable Display, Segoe UI", ["Classic"] = "Sitka Heading, Georgia", ["Typed"] = "Cascadia Mono, Consolas" };
    /// <summary>Used for the time, numbers and headings. Each choice comes with Windows 11.</summary>
    public static FontFamily Num { get; private set; } = new(Letterings["Ledge"]);
    public static void Letters(string name) => Num = new(Letterings.GetValueOrDefault(name, Letterings["Ledge"]));
    public static readonly FontFamily Txt = new("Segoe UI Variable Text, Segoe UI");
    public static readonly Dictionary<string, (string bar, string ink, string accent)> Presets = new()
    { ["Monsoon"] = ("#12302c", "#e8f0e8", "#f0c35a"), ["Dusk"] = ("#231a36", "#f5eaf0", "#ffad8a"), ["Salt"] = ("#eef4f8", "#17303f", "#0f6c9c") };

    static Color Mix(Color a, Color b, double t) => Color.FromRgb((byte)(a.R * t + b.R * (1 - t)), (byte)(a.G * t + b.G * (1 - t)), (byte)(a.B * t + b.B * (1 - t)));
    /// <summary>Always leaves an animation attached: WPF cannot freeze a brush that has one, so shared brushes stay changeable.</summary>
    static void Set(SolidColorBrush b, Color c, bool animate)
    {
        var from = b.Color; b.Color = c;
        b.BeginAnimation(SolidColorBrush.ColorProperty, new ColorAnimation(animate ? from : c, c, TimeSpan.FromMilliseconds(animate ? 450 : 0)));
    }

    public static void Apply(string name, bool animate = true)
    {
        Color bar, ink, accent;
        if (Presets.TryGetValue(name, out var p)) { bar = C(p.bar); ink = C(p.ink); accent = C(p.accent); }
        else (bar, ink, accent) = FromWallpaper();
        Set(Bar, bar, animate); Set(Ink, ink, animate); Set(Accent, accent, animate);
        Set(Soft, Mix(ink, bar, .13), animate); Set(Hover, Mix(ink, bar, .22), animate); Set(Dim, Mix(ink, bar, .74), animate);
    }
    static Color C(string s) => (Color)ColorConverter.ConvertFromString(s);

    /// <summary>Takes the colours from this picture instead of the one on the desktop. Only the picture tests set it.</summary>
    public static string? Picture { get; set; }
    static string? WallpaperPath()
    {
        if (Picture != null) return Picture;
        var a = Microsoft.Win32.Registry.GetValue(@"HKEY_CURRENT_USER\Control Panel\Desktop", "WallPaper", null) as string;
        if (File.Exists(a)) return a;
        var b = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), @"Microsoft\Windows\Themes\TranscodedWallpaper");
        return File.Exists(b) ? b : null;
    }

    static (Color, Color, Color) FromWallpaper()
    {
        try
        {
            var path = WallpaperPath(); if (path == null) throw new FileNotFoundException("no wallpaper file");
            var img = new BitmapImage(); img.BeginInit(); img.CacheOption = BitmapCacheOption.OnLoad; img.CreateOptions = BitmapCreateOptions.IgnoreColorProfile | BitmapCreateOptions.IgnoreImageCache; img.DecodePixelWidth = 64; img.UriSource = new Uri(path); img.EndInit();
            var f = new FormatConvertedBitmap(img, PixelFormats.Bgr32, null, 0);
            var d = new byte[f.PixelWidth * f.PixelHeight * 4]; f.CopyPixels(d, f.PixelWidth * 4, 0);
            var hue = new double[24];
            for (int i = 0; i < d.Length; i += 4)
            {
                double b = d[i], g = d[i + 1], r = d[i + 2], M = Math.Max(r, Math.Max(g, b)), D = M - Math.Min(r, Math.Min(g, b));
                if (D < 12) continue;
                double q = M == r ? (g - b) / D : M == g ? 2 + (b - r) / D : 4 + (r - g) / D;
                hue[(int)((q * 60 + 360) % 360 / 15) % 24] += D;
            }
            int top = Array.IndexOf(hue, hue.Max()), second = -1; bool grey = hue[top] == 0; double best = hue[top] * .08;
            for (int i = 0; i < 24; i++) { int a = Math.Min(Math.Abs(i - top), 24 - Math.Abs(i - top)); if (a > 3 && hue[i] > best) { best = hue[i]; second = i; } }
            double h1 = top * 15 + 7, h2 = second < 0 ? h1 : second * 15 + 7;
            return (Hsl(h1, grey ? 0 : .34, .13), Hsl(h1, grey ? 0 : .25, .93), Hsl(h2, grey ? 0 : .8, .74));
        }
        catch (Exception e) { Log.Write("Wallpaper colours unavailable: " + e.Message); var p = Presets["Monsoon"]; return (C(p.bar), C(p.ink), C(p.accent)); }
    }
    static Color Hsl(double h, double s, double l)
    {
        double a = s * Math.Min(l, 1 - l);
        byte F(double n) { var k = (n + h / 30) % 12; return (byte)Math.Round(255 * (l - a * Math.Max(-1, Math.Min(Math.Min(k - 3, 9 - k), 1)))); }
        return Color.FromRgb(F(0), F(8), F(4));
    }
}
