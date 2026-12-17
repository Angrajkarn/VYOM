using System;
using System.Collections.Generic;
using System.Linq;
using System.Runtime.InteropServices;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Automation;

namespace Vyom;

record Step(string Verb, string Value, string Text = "")
{
    public static Step[] Parse(string input)
    {
        if (input.Length > 1500 || input.Any(char.IsControl)) throw new ArgumentException("Invalid input");
        var plan = new List<Step>();
        foreach (var raw in input.Split(" | "))
        {
            var parts = raw.Trim().Split(' ', 2);
            if (parts.Length != 2 || string.IsNullOrWhiteSpace(parts[1]))
                throw new ArgumentException("Use focus WINDOW | verify LABEL");
            var verb = parts[0].ToLowerInvariant();
            if (verb is not ("focus" or "verify" or "click" or "set" or "seek"))
                throw new ArgumentException("Use focus, seek, verify, click or set");
            var values = verb == "set" ? parts[1].Split(" = ", 2) : new[] { parts[1] };
            if ((verb == "set" && values.Length != 2) || values.Any(string.IsNullOrWhiteSpace))
                throw new ArgumentException("Use set FIELD = TEXT");
            plan.Add(new Step(verb, values[0].Trim(), values.Length == 2 ? values[1] : ""));
        }
        if (plan.Count > 12 || plan[0].Verb != "focus" ||
            plan.Where((s,i) => s.Verb == "click" && (i+1 == plan.Count || plan[i+1].Verb != "verify")).Any())
            throw new ArgumentException("Start with focus, use up to 12 steps and follow each click with verify");
        return plan.ToArray();
    }
}

sealed class UnverifiedException(string message) : InvalidOperationException(message) {}

static class Desktop
{
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr window);
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    internal record Window(IntPtr Handle, int Pid, string Title);
    internal record Action(Step Step, Window Target);

    static Window Resolve(string title)
    {
        var windows = AutomationElement.RootElement.FindAll(TreeScope.Children,
            new PropertyCondition(AutomationElement.NameProperty, title, PropertyConditionFlags.IgnoreCase))
            .Cast<AutomationElement>().Where(w => w.Current.ProcessId != Environment.ProcessId &&
                !w.Current.IsOffscreen && w.Current.NativeWindowHandle != 0).ToArray();
        if (windows.Length != 1) throw new InvalidOperationException("Need one visible window with that exact title");
        var w = windows[0].Current;
        return new Window(new IntPtr(w.NativeWindowHandle), w.ProcessId, w.Name);
    }

    public static Action[] Bind(Step[] steps)
    {
        Window current = null;
        return steps.Select(step => {
            if (step.Verb == "focus") current = Resolve(step.Value);
            return new Action(step, current);
        }).ToArray();
    }

    static AutomationElement Find(Window window, string label, bool missingAllowed = false)
    {
        var matches = AutomationElement.FromHandle(window.Handle).FindAll(TreeScope.Descendants,
            new PropertyCondition(AutomationElement.NameProperty, label, PropertyConditionFlags.IgnoreCase))
            .Cast<AutomationElement>().Where(e => !e.Current.IsOffscreen && e.Current.ProcessId == window.Pid).ToList();
        if (missingAllowed && matches.Count == 0) return null;
        if (matches.Count != 1 || matches[0].Current.IsPassword)
            throw new InvalidOperationException("Expected one visible non-password element");
        return matches[0];
    }

    public static async Task Run(Action[] actions, CancellationToken token)
    {
        for (int i = 0; i < actions.Length; i++)
        {
            var (step, target) = actions[i];
            void Check(bool focus = true)
            {
                token.ThrowIfCancellationRequested();
                var current = AutomationElement.FromHandle(target.Handle).Current;
                if (current.ProcessId != target.Pid || (focus && GetForegroundWindow() != target.Handle))
                    throw new InvalidOperationException("Window or focus changed");
            }
            Check(step.Verb != "focus");
            if (step.Verb == "focus")
            {
                if (Resolve(step.Value) != target) throw new InvalidOperationException("Target changed");
                token.ThrowIfCancellationRequested();
                SetForegroundWindow(target.Handle);
                for (int n = 0; n < 20 && GetForegroundWindow() != target.Handle; n++)
                    await Task.Delay(50, token);
                Check();
            }
            else if (step.Verb == "seek")
            {
                if (Find(target, step.Value, true) == null)
                {
                    var items = AutomationElement.FromHandle(target.Handle).FindAll(TreeScope.Descendants,
                        new PropertyCondition(AutomationElement.NameProperty, step.Value, PropertyConditionFlags.IgnoreCase))
                        .Cast<AutomationElement>().Where(e => e.Current.ProcessId == target.Pid).ToList();
                    if (items.Count != 1 || items[0].Current.IsPassword ||
                        !items[0].TryGetCurrentPattern(ScrollItemPattern.Pattern, out var pattern))
                        throw new UnverifiedException($"Cannot scroll to {step.Value}");
                    Check();
                    ((ScrollItemPattern)pattern).ScrollIntoView();
                    for (int n = 0; n < 10 && Find(target, step.Value, true) == null; n++)
                        await Task.Delay(100, token);
                    Check();
                    if (Find(target, step.Value, true) == null)
                        throw new UnverifiedException($"Cannot locate {step.Value}");
                }
                Check();
            }
            else if (step.Verb == "verify")
            {
                int consecutive = 0;
                for (int n = 0; ; n++)
                {
                    Check();
                    consecutive = Find(target, step.Value, true) == null ? 0 : consecutive + 1;
                    if (consecutive >= 2) break;
                    if (n >= 20) throw new UnverifiedException($"Step {i+1} did not confirm {step.Value}");
                    await Task.Delay(100, token);
                }
                Check();
            }
            else if (step.Verb == "click")
            {
                if (Find(target, actions[i+1].Step.Value, true) != null)
                    throw new InvalidOperationException("Expected result already visible");
                var invoke = (InvokePattern)Find(target, step.Value).GetCurrentPattern(InvokePattern.Pattern);
                Check();
                invoke.Invoke();
            }
            else
            {
                var field = Find(target, step.Value);
                if (field.Current.ControlType != ControlType.Edit)
                    throw new InvalidOperationException("Expected an edit field");
                var value = (ValuePattern)field.GetCurrentPattern(ValuePattern.Pattern);
                if (value.Current.IsReadOnly) throw new InvalidOperationException("Read-only field");
                Check();
                value.SetValue(step.Text);
                Check();
                if (value.Current.Value != step.Text) throw new InvalidOperationException("Field verification failed");
            }
        }
    }
}
