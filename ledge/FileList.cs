using System.Runtime;
namespace Ledge;

/// <summary>Up to 150,000 file names in one block of text, each with its folder's number and its date.</summary>
class FileList
{
    const int Most = 150_000;
    struct Item { public int At, Folder; public uint When; public byte Len; }
    char[] text = new char[1 << 18]; int used; Item[] items = new Item[1 << 13]; int count; readonly List<int> folders = new(); readonly List<string> roots = new();
    static readonly EnumerationOptions Opt = new() { IgnoreInaccessible = true, AttributesToSkip = FileAttributes.Hidden | FileAttributes.System | FileAttributes.ReparsePoint };
    public int Count => count;

    public void Add(string root) { if (!Directory.Exists(root)) return; roots.Add(root); folders.Add(-roots.Count); Walk(new DirectoryInfo(root), folders.Count - 1, 0); }
    void Walk(DirectoryInfo d, int folder, int depth)
    {
        try
        {
            foreach (var f in d.EnumerateFileSystemInfos("*", Opt))
            {
                if (count >= Most) return; if (f.Name.Length > 255) continue;
                if (used + f.Name.Length > text.Length) Array.Resize(ref text, text.Length * 2); if (count == items.Length) Array.Resize(ref items, count * 2);
                f.Name.CopyTo(0, text, used, f.Name.Length);
                items[count] = new() { At = used, Len = (byte)f.Name.Length, Folder = folder, When = When(f) }; used += f.Name.Length; count++;
                if (f is DirectoryInfo s && depth < 8 && s.Name is not ("node_modules" or "__pycache__" or "bin" or "obj") && !s.Name.StartsWith('.')) { folders.Add(count - 1); Walk(s, folders.Count - 1, depth + 1); }
            }
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException) { }
    }
    /// <summary>A damaged file can carry a date past the year 9999, which .NET refuses to read.</summary>
    static uint When(FileSystemInfo f) { try { return (uint)Math.Clamp(new DateTimeOffset(f.LastWriteTimeUtc).ToUnixTimeSeconds(), 0, uint.MaxValue); } catch (ArgumentOutOfRangeException) { return 0; } }
    /// <summary>Gives back the spare room left from growing.</summary>
    public void Done() { Array.Resize(ref text, used); Array.Resize(ref items, count); folders.TrimExcess(); }
    ReadOnlySpan<char> Name(int i) => text.AsSpan(items[i].At, items[i].Len);
    string Folder(int f) => folders[f] < 0 ? roots[-folders[f] - 1] : Full(folders[f]);
    string Full(int i) => Path.Combine(Folder(items[i].Folder), Name(i).ToString());

    /// <summary>The four best matches: names that start with the first word, then the newest.</summary>
    public List<string> Find(string[] words)
    {
        var best = new List<(bool start, uint when, int i)>();
        for (int i = 0; i < count; i++)
        {
            var n = Name(i); bool all = true; foreach (var w in words) if (!n.Contains(w, StringComparison.OrdinalIgnoreCase)) { all = false; break; }
            if (!all) continue; best.Add((n.StartsWith(words[0], StringComparison.OrdinalIgnoreCase), items[i].When, i));
            if (best.Count > 4) best.Remove(best.Min());
        }
        return best.OrderDescending().Select(b => Full(b.i)).ToList();
    }
}

static class Memory
{
    /// <summary>Hands back what starting up left behind. Used after big one-off jobs, never on a timer.</summary>
    public static void Tidy() { GCSettings.LargeObjectHeapCompactionMode = GCLargeObjectHeapCompactionMode.CompactOnce; GC.Collect(2, GCCollectionMode.Aggressive, true, true); }
}
