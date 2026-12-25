using System.Globalization; using System.Runtime.InteropServices; using Ledge;
static class T {
 static int bad; static void Is(object? got, object? want, string n) { bool ok = Equals(got, want); if (!ok) bad++; Console.WriteLine($"{(ok ? "ok  " : "FAIL")} {n} -> {got ?? "null"}{(ok ? "" : " wanted " + (want ?? "null"))}"); }
 static void Main(string[] a) { if (a.Length > 0) { var t = new Thread(() => { Directory.CreateDirectory(a[0]); Shots.Run(a[0]); }); t.SetApartmentState(ApartmentState.STA); t.Start(); t.Join(); } else Go().Wait(); }
 [DllImport("kernel32.dll")] static extern bool SetFileTime(Microsoft.Win32.SafeHandles.SafeFileHandle h, nint a, nint b, ref long w);
 /// <summary>Runs key presses through the real rules, with a pretend keyboard. Nothing is sent to Windows.</summary>
 static void KeysAndWindows() {
  var held = new HashSet<uint>(); var said = new List<string>(); int nudges = 0; var k = new Keys { Held = v => held.Contains((uint)v), Nudge = () => nudges++ }; k.WinTapped += () => said.Add("win"); k.Switcher += c => said.Add(c);
  bool Down(uint v) { bool eaten = k.Handle(v, true, held.Contains(0xA4)); if (!eaten) held.Add(v); return eaten; } bool Up(uint v) { bool eaten = k.Handle(v, false, false); if (!eaten) held.Remove(v); return eaten; } string Said() { var r = string.Join(",", said); said.Clear(); return r; }
  Down(0x5B); Up(0x5B); Is(Said(), "win", "a tap of Win opens search"); Down(0x5B); Down(0x5B); Down(0x5B); Up(0x5B); Is(Said(), "win", "a long press counts once");
  Down(0x5B); Down(0x45); Up(0x45); Up(0x5B); Is(Said(), "", "Win+E is left to Windows"); Down(0x5B); Down(0x4C); held.Clear(); Down(0x5B); Up(0x5B); Is(Said(), "win", "the first tap after Win+L works");
  Down(0xA2); Down(0xA4); Is(Down(9), true, "Tab is taken while Alt is held"); Is(Up(9), true, "and so is its release"); Is(Up(0xA2), false, "a Ctrl pressed earlier is let go"); Up(0xA4); Is(Said(), "open,commit", "Alt+Tab opens and commits"); Is(k.SwitcherOpen, false, "and ends"); Is(held.Count, 0, "no key stays down");
  Down(0xA4); Down(9); Down(0x43); Up(0x43); Down(0x1B); Up(0x1B); Is(Said(), "open,c,cancel", "typing filters, Esc cancels"); Up(0xA4);
  Win W(int h) => new((IntPtr)h, "w" + h, "k", null); var l = new List<Win> { W(9), W(1), W(2), W(3) };
  var (o, p) = Switcher.Order(l, 1, h => h == 9); Is(string.Join(",", o.Select(w => w.H)) + " " + p, "1,2,3,9 1", "always-on-top windows do not take the first places"); (o, p) = Switcher.Order(l, 9, h => h == 9); Is(string.Join(",", o.Select(w => w.H)) + " " + p, "9,1,2,3 1", "unless one is in use"); (o, p) = Switcher.Order(l, 77, h => h == 9); Is(o[p].H, (IntPtr)1, "from the desktop or settings, the last used window comes first");
 }
 static Task Taskbar() { Is(WindowsTaskbar.Main != 0, true, "Explorer's taskbar found"); Is(WindowsTaskbar.Edge() is 1 or 3, true, "its edge is known"); Is(WindowsTaskbar.Hidden, false, "and the tests did not hide it"); return Task.CompletedTask; }
 static async Task Go() {
  foreach (var (q, r) in new (string, double?)[] { ("18% of 240", 43.2), ("12*(3+4)", 84), ("2^10", 1024), ("7 x 6", 42), ("1,200/4", 300), ("-5+2", -3), ("2--3", 5), ("0.1+0.2", .3), ("240", null), ("1/0", null), ("chrome", null), ("offer 50%", null), ("(2+3", null), ("5+", null), ("-2^2", -4) }) Is(Search.Sum(q), r, q);
  Is(Search.Sum("1,20,000+5"), 120005.0, "Indian grouping"); Is(Search.Sum("1,5*2"), null, "a comma that fits no reading gives no answer");
  var home = CultureInfo.CurrentCulture;
  CultureInfo.CurrentCulture = new("de-DE"); foreach (var (q, r) in new (string, double?)[] { ("1,5*2", 3), ("43,2*2", 86.4), ("1.234,5*2", 2469), ("1.200/4", 300), ("0.125*8", 1), ("1.5*2", 3) }) Is(Search.Sum(q), r, "German " + q);
  CultureInfo.CurrentCulture = new("fr-FR"); Is(Search.Sum("1,5*2"), 3.0, "French 1,5*2");
  foreach (var c in new[] { "ar-SA", "fa-IR", "ja-JP", "hu-HU", "th-TH", "en-IN" }) { CultureInfo.CurrentCulture = new(c); App.PlainDates(); var d = new DateTime(2026, 12, 25); Is(d.ToString("%d") + "/" + d.ToString("%M"), "25/12", "calendar matches the month grid in " + c); }
  CultureInfo.CurrentCulture = home;
  KeysAndWindows();
  foreach (var (q, r) in new (string, string?)[] { ("Your verification code is 482 913", "482 913"), ("G-482913 is your Google code", "482913"), ("Use 4821 to log in", "4821"), ("OTP for payment of ₹2500 is 771204. Do not share", "771204"), ("Your order 55812 has shipped", null), ("Lunch at 1300?", null), ("Code review moved to 2026-12-28", null) }) Is(LoginCodes.Find(q), r, q);
  var s = new Settings(); var st = new Stats(); st.UseGpu(); st.Poll(); Console.WriteLine($"stats gpu={st.Gpu} vram={st.VramUsed:0.0}/{st.VramTotal:0.0} ram={st.RamUsed:0.0}/{st.RamTotal:0.0} temp={st.Temp}");
  Console.WriteLine($"files: {Search.Files("render").Count}, volume {Sound.Level:0} muted {Sound.Muted}, brightness {await Brightness.Get()}, wifi {(await Radios.Get(Windows.Devices.Radios.RadioKind.WiFi))?.State}, bt {(await Radios.Get(Windows.Devices.Radios.RadioKind.Bluetooth))?.State}");
  var fl = new FileList(); fl.Add(Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../ledge"))); fl.Done(); Is(fl.Find(["filel"]).FirstOrDefault()?.EndsWith(@"ledge\FileList.cs"), true, "file found in the list with its full path"); Is(fl.Find(["zzqq"]).Count, 0, "no false matches"); Is(fl.Find(["a"]).Count <= 4, true, "at most four matches");
  // A file whose date is past the year 9999, as damaged archives make.
  var odd = Path.Combine(Path.GetTempPath(), "ledge-odd-" + Guid.NewGuid().ToString("N")[..8]); Directory.CreateDirectory(odd); var of = Path.Combine(odd, "strange date.txt"); File.WriteAllText(of, "x"); using (var fh = File.OpenHandle(of, FileMode.Open, FileAccess.ReadWrite)) { long far = 0x3FFFFFFFFFFFFFFF; SetFileTime(fh, 0, 0, ref far); }
  bool threw = false; try { _ = File.GetLastWriteTimeUtc(of); } catch { threw = true; } Is(threw, true, "the odd date really is unreadable"); var ol = new FileList(); ol.Add(odd); ol.Done(); Is(ol.Find(["strange"]).Count, 1, "a file with an odd date is still found"); File.Delete(of); Directory.Delete(odd);
  // A folder icon goes on and comes off again without losing what was in desktop.ini.
  var tf = Path.Combine(Path.GetTempPath(), "ledge-look-" + Guid.NewGuid().ToString("N")[..8]); Directory.CreateDirectory(tf); var ico = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../icons/code.ico"));
  FolderLook.Apply(tf, ico); Is(FolderLook.Read(tf).icon?.EndsWith("code.ico"), true, "folder icon set"); FolderLook.Undo(tf); Is(FolderLook.Read(tf).icon, null, "folder icon taken off"); Is(FolderLook.CanUndo(tf), false, "undo used up"); Is(FolderLook.Problem(@"C:\") != null, true, "whole drives refused"); Is(FolderLook.Problem(@"C:\Windows\System32") != null, true, "Windows folders refused");
  foreach (var x in new DirectoryInfo(tf).GetFiles()) { x.Attributes = FileAttributes.Normal; x.Delete(); } new DirectoryInfo(tf) { Attributes = FileAttributes.Directory }.Delete();
  // Old icons are never forgotten because their list was damaged or busy.
  var st0 = FolderLook.Store; FolderLook.Store = Path.Combine(Path.GetTempPath(), "ledge-store-" + Guid.NewGuid().ToString("N")[..8] + ".json"); File.WriteAllText(FolderLook.Store, "{ broken"); Is(FolderLook.CanUndo(@"C:\x"), false, "damaged folder list reads as empty"); Is(File.Exists(FolderLook.Store + ".broken"), true, "and a copy is kept");
  using (new FileStream(FolderLook.Store, FileMode.Open, FileAccess.ReadWrite, FileShare.None)) { bool stopped = false; try { FolderLook.CanUndo(@"C:\x"); } catch (IOException) { stopped = true; } Is(stopped, true, "a busy folder list stops the change"); } File.Delete(FolderLook.Store); File.Delete(FolderLook.Store + ".broken"); FolderLook.Store = st0;
  Is(App.CanGoOn(new InvalidOperationException()), true, "one odd error is survived"); Is(App.CanGoOn(new OutOfMemoryException()), false, "running out of memory is not"); Is(Enumerable.Range(0, 30).All(_ => App.CanGoOn(new Exception())), false, "nor is a stream of errors");
  Is(new DeepWork(s).Available, false, "memory tool off by default"); if (new DeepWork(Settings.Load()) is { Available: true } dw) { var p = await dw.Preview(); Console.WriteLine($"deep work preview only: {p.Apps.Length} apps, {p.Gb} GB"); }
  // A pretend ComfyUI server: one job running, two waiting, past renders of 300, 400 and 500 seconds.
  var l = new System.Net.HttpListener(); l.Prefixes.Add("http://127.0.0.1:18188/"); l.Start(); bool oldServer = false; var asked = new List<string>(); long now = DateTimeOffset.Now.ToUnixTimeMilliseconds();
  _ = Task.Run(async () => { while (true) { var c = await l.GetContextAsync(); asked.Add(c.Request.Url!.AbsolutePath); if (oldServer && c.Request.Url.Query.Contains("pending")) { c.Response.StatusCode = 404; c.Response.Close(); continue; } string J(int d) => $"{{\"id\":\"d{d}\",\"status\":\"completed\",\"create_time\":{now-9000000},\"execution_start_time\":{now-5000000},\"execution_end_time\":{now-5000000+d*1000}}}"; var b = System.Text.Encoding.UTF8.GetBytes(c.Request.Url!.AbsolutePath == "/queue" ? "{\"queue_running\":[[1,\"job\"]],\"queue_pending\":[[2,\"a\"],[3,\"b\"]]}" : c.Request.Url.Query.Contains("pending") ? "{\"jobs\":[{\"id\":\"a\",\"status\":\"pending\"},{\"id\":\"job\",\"status\":\"in_progress\"},{\"id\":\"b\",\"status\":\"pending\"}]}" : $"{{\"jobs\":[{{\"id\":\"job\",\"status\":\"in_progress\",\"create_time\":{now-200000}}},{J(300)},{J(400)},{J(500)}]}}"); c.Response.OutputStream.Write(b); c.Response.Close(); } });
  s.RenderUrl = "http://127.0.0.1:18188"; var v = new Renders(s); await v.Poll(); Is(v.Running, true, "render seen"); Is(v.Waiting, 2, "waiting"); Is(Math.Round(v.Percent / 5) * 5, 50.0, "percent near 50"); Console.WriteLine(v.Left); Is(asked.Contains("/queue"), false, "the heavy list is not asked for");
  oldServer = true; v = new Renders(s); await v.Poll(); Is((v.Running, v.Waiting), (true, 2), "an older ComfyUI still works");
  s.RenderUrl = "http://127.0.0.1:1"; v = new Renders(s); await v.Poll(); Is(v.Running, false, "server off");
  await Taskbar();
  Console.WriteLine(bad == 0 ? "ALL PASSED" : bad + " FAILED"); }
}
