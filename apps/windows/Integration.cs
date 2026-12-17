using System;
using System.Diagnostics;
using System.Text.Json;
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
            var target = $"focus VYOM Test A {owner}";
            var steps = Step.Parse($"focus VYOM Test B {owner} | set Draft = Example");
            using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(25));
            var token = timeout.Token;
            System.Threading.Tasks.Task.Run(async () => {
                // Inject deterministic model outputs. Window discovery, focus,
                // action dispatch and verification use the production UIA code.
                string Json(string workflow) => JsonSerializer.Serialize(new { workflow });
                var first = Goal.Parse(Json(target + " | verify Missing | verify Verified"), "show result", "test", null);
                try
                {
                    await Desktop.Run(Desktop.Bind(Step.Parse(first.Workflow)), token);
                    throw new Exception("Missing label incorrectly verified");
                }
                catch (UnverifiedException) {}
                var retry = Goal.Parse(Json(target + " | seek Reveal | click Reveal | verify Verified"), first.Request, first.Model, first);
                var actions = Desktop.Bind(Step.Parse(retry.Workflow));
                await Desktop.Run(actions, token);
                await Desktop.Run(Desktop.Bind(steps), token);
                // The first click renamed Reveal to Verified. Test the missing
                // search target separately from the stale click precondition.
                try
                {
                    await Desktop.Run(actions, token);
                    throw new Exception("Missing seek target incorrectly accepted");
                }
                catch (UnverifiedException e) when (e.Message == "Cannot scroll to Reveal") {}
                var stale = Desktop.Bind(Step.Parse(target + " | click Reveal | verify Verified"));
                try { await Desktop.Run(stale, token); }
                catch (InvalidOperationException e) when (e.Message == "Expected result already visible") { return; }
                throw new Exception("Existing result incorrectly accepted");
            }, token).GetAwaiter().GetResult();
            return 0;
        }
        catch (Exception e) { Console.Error.WriteLine(e); return 5; }
        finally { if (!fixture.HasExited) fixture.CloseMainWindow(); }
    }
}
