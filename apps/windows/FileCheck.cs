using System;
using System.IO;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;

namespace Vyom;

// Paths come exclusively from the user picker. No file bytes go to a model.
sealed record FileCheck(string Path, string Before)
{
    static string Read(string path)
    {
        var info = new FileInfo(path);
        if (new Uri(info.FullName).IsUnc || (info.Attributes & FileAttributes.ReparsePoint) != 0)
            throw new IOException("Choose a local regular file");
        using var file = File.OpenRead(path);
        if (file.Length > 16 * 1024 * 1024) throw new IOException("Choose a file up to 16 MiB");
        var bytes = new byte[(int)file.Length];
        file.ReadExactly(bytes);
        if (file.ReadByte() != -1) throw new IOException("File changing");
        return bytes.Length == 0 ? "" : Convert.ToHexString(SHA256.HashData(bytes));
    }

    public static FileCheck Begin(string path) => new(path, Read(path));

    public async Task Verify(CancellationToken token)
    {
        string previous = null;
        for (int i = 0; i < 12; i++)
        {
            await Task.Delay(250, token).ConfigureAwait(false);
            string current;
            try { current = Read(Path); }
            catch (IOException) { previous = null; continue; }
            if (current != "" && current != Before && current == previous) return;
            previous = current;
        }
        throw new IOException("No stable file change verified");
    }

    public static void Test()
    {
        var path = System.IO.Path.GetTempFileName();
        try
        {
            var check = Begin(path);
            File.WriteAllText(path, "new content");
            check.Verify(CancellationToken.None).GetAwaiter().GetResult();
            var unchanged = Begin(path);
            try { unchanged.Verify(CancellationToken.None).GetAwaiter().GetResult(); }
            catch (IOException) { return; }
            throw new Exception("Unchanged file accepted");
        }
        finally { File.Delete(path); }
    }
}
