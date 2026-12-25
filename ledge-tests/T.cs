using Ledge;
static class T {
 static int bad; static void Is(object? got, object? want, string n) { bool ok = Equals(got, want); if (!ok) bad++; Console.WriteLine($"{(ok ? "ok  " : "FAIL")} {n} -> {got ?? "null"}{(ok ? "" : " wanted " + (want ?? "null"))}"); }
 static void Main(string[] a) { if (a.Length > 0) { var t = new Thread(() => { Directory.CreateDirectory(a[0]); Shots.Run(a[0]); }); t.SetApartmentState(ApartmentState.STA); t.Start(); t.Join(); } else Go().Wait(); }
 static async Task Go() {
  foreach (var (q, r) in new (string, double?)[] { ("18% of 240", 43.2), ("12*(3+4)", 84), ("2^10", 1024), ("7 x 6", 42), ("1,200/4", 300), ("-5+2", -3), ("2--3", 5), ("0.1+0.2", .3), ("240", null), ("1/0", null), ("chrome", null), ("offer 50%", null), ("(2+3", null), ("5+", null), ("-2^2", -4) }) Is(Search.Sum(q), r, q);
  foreach (var (q, r) in new (string, string?)[] { ("Your verification code is 482 913", "482 913"), ("G-482913 is your Google code", "482913"), ("Use 4821 to log in", "4821"), ("OTP for payment of ₹2500 is 771204. Do not share", "771204"), ("Your order 55812 has shipped", null), ("Lunch at 1300?", null), ("Code review moved to 2026-12-28", null) }) Is(LoginCodes.Find(q), r, q);
  var s = new Settings(); var st = new Stats(); st.UseGpu(); st.Poll(); Console.WriteLine($"stats gpu={st.Gpu} vram={st.VramUsed:0.0}/{st.VramTotal:0.0} ram={st.RamUsed:0.0}/{st.RamTotal:0.0} temp={st.Temp}");
  Console.WriteLine($"files: {Search.Files("render").Count}, volume {Sound.Level:0} muted {Sound.Muted}, brightness {await Brightness.Get()}, wifi {(await Radios.Get(Windows.Devices.Radios.RadioKind.WiFi))?.State}, bt {(await Radios.Get(Windows.Devices.Radios.RadioKind.Bluetooth))?.State}");
  var fl = new FileList(); fl.Add(Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../ledge"))); fl.Done(); Is(fl.Find(["filel"]).FirstOrDefault()?.EndsWith(@"ledge\FileList.cs"), true, "file found in the list with its full path"); Is(fl.Find(["zzqq"]).Count, 0, "no false matches"); Is(fl.Find(["a"]).Count <= 4, true, "at most four matches");
  Is(new DeepWork(s).Available, false, "memory tool off by default"); if (new DeepWork(Settings.Load()) is { Available: true } dw) { var p = await dw.Preview(); Console.WriteLine($"deep work preview only: {p.Apps.Length} apps, {p.Gb} GB"); }
  // A pretend ComfyUI server: one job running, two waiting, past renders of 300, 400 and 500 seconds.
  var l = new System.Net.HttpListener(); l.Prefixes.Add("http://127.0.0.1:18188/"); l.Start(); long now = DateTimeOffset.Now.ToUnixTimeMilliseconds();
  _ = Task.Run(async () => { while (true) { var c = await l.GetContextAsync(); string J(int d) => $"{{\"id\":\"d{d}\",\"status\":\"completed\",\"create_time\":{now-9000000},\"execution_start_time\":{now-5000000},\"execution_end_time\":{now-5000000+d*1000}}}"; var b = System.Text.Encoding.UTF8.GetBytes(c.Request.Url!.AbsolutePath == "/queue" ? "{\"queue_running\":[[1,\"job\"]],\"queue_pending\":[[2,\"a\"],[3,\"b\"]]}" : $"{{\"jobs\":[{{\"id\":\"job\",\"status\":\"in_progress\",\"create_time\":{now-200000}}},{J(300)},{J(400)},{J(500)}]}}"); c.Response.OutputStream.Write(b); c.Response.Close(); } });
  s.RenderUrl = "http://127.0.0.1:18188"; var v = new Renders(s); await v.Poll(); Is(v.Running, true, "render seen"); Is(v.Waiting, 2, "waiting"); Is(Math.Round(v.Percent / 5) * 5, 50.0, "percent near 50"); Console.WriteLine(v.Left);
  s.RenderUrl = "http://127.0.0.1:1"; v = new Renders(s); await v.Poll(); Is(v.Running, false, "server off");
  Console.WriteLine(bad == 0 ? "ALL PASSED" : bad + " FAILED"); }
}
