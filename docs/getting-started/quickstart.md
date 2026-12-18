# Quick Start

Run your first autonomous task in under 5 minutes.

## Prerequisites

- VYOM installed and running (see [Installation](/getting-started/installation.md))
- At least one model provider configured (OpenAI, Anthropic, Ollama, or Gemini)

## Your First Task

### 1. Open the Workspace

Navigate to `http://localhost:3000` (or your configured port).

You'll see the three-pane workspace:
- **Left Sidebar**: Navigation, tasks, workflows, memory
- **Main Workspace**: Task composer, execution plan, results
- **Right Panel**: Live browser, terminal, files, logs

### 2. Create a Task

Click **New Task** (or press `Alt+N`).

Enter an objective:
```
Research the top 5 AI companies by funding and save as CSV
```

Paste some source text (optional):
```
OpenAI - $11.3B
Anthropic - $7.6B
Google DeepMind - $2.5B
Cohere - $445M
Stability AI - $101M
```

### 3. Generate Plan

Click **Plan** to generate the execution plan.

You'll see a DAG (Directed Acyclic Graph) with steps:
1. **research** - Extract company data from source
2. **extract** - Parse funding amounts
3. **sort** - Sort by funding descending
4. **file** - Save as CSV

### 4. Run the Task

Click **Run Task** to execute.

Watch the **Execution Timeline** at the bottom for real-time progress:
- Each step shows: status, duration, verification
- Green = completed, Blue = running, Red = failed
- Click any step to see details

### 3. View Results

When complete, click **Download** on the file step to get your CSV.

## Next Steps

- Try [Browser Automation](/examples/web-research.md) for live web research
- Build a [Workflow](/frontend/workflow-builder.md) for reusable automation
- Explore [Connectors](/connectors/overview.md) for Gmail, GitHub, Drive, Calendar
- Learn about [Workflows](/frontend/workflow-builder.md) for complex automation