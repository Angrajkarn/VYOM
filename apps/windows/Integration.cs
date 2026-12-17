using System;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Forms;

namespace Vyom;

static class Integration
{
    [DllImport("user32.dll")] static extern bool AllowSetForegroundWindow(int pid);

    public static void Fixture(int owner)
    {
        using var first = new Form { Text = "VYOM Test A " + owner };
        using var second = new Form { Text = "VYOM Test B " + owner };
        var button = new Button { Text = "Reveal", Dock = DockStyle.Top };
        button.Click += (_,_) => button.Text = "Verified";
        first.Controls.Add(button);
        second.Controls.Add(new TextBox { AccessibleName = "Draft", Dock = DockStyle.Top });
        second.FormClosed += (_,_) => Application.ExitThread();
        first.Shown += (_,_) => {
            second.Show();
            AllowSetForegroundWindow(owner);
        };
        Application.Run(first);
    }

    public static int Test()
    {
        int owner = Environment.ProcessId;
        using var fixture = Process.Start(Environment.ProcessPath, "--fixture " + owner);
        try
        {
            if (!fixture.WaitForInputIdle(15000)) return 4;
            var steps = Step.Parse($"focus VYOM Test A {owner} | click Reveal | verify Verified | focus VYOM Test B {owner} | set Draft = Example");
            using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(25));
            var token = timeout.Token;
            System.Threading.Tasks.Task.Run(async () => {
                var actions = Desktop.Bind(steps);
                await Desktop.Run(actions, token);
                try { await Desktop.Run(actions, token); }
                catch (InvalidOperationException e) when (e.Message == "Expected result already visible") { return; }
                throw new Exception("Existing result incorrectly accepted");
            }, token).GetAwaiter().GetResult();
            return 0;
        }
        catch (Exception e) { Console.Error.WriteLine(e); return 5; }
        finally { if (!fixture.HasExited) fixture.CloseMainWindow(); }
    }
}
