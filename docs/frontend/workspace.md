# Workspace Overview

The VYOM workspace is a three-pane interface designed for efficient autonomous agent interaction.

## Layout

```
┌─────────────────────────────────────────────────────────────────┐
│ Left Sidebar (280px)  │ Main Workspace (flex) │ Right (384px) │
├────────────────────────┼───────────────────────┼───────────────┤
│ 📝 New Task            │ Task Composer         │ 🌐 Browser    │
│ ◉ Active Tasks         │                       │ 🖥 Terminal   │
│ △ Failed Tasks         │ Execution Plan        │ 📁 Files      │
│                        │ (React Flow DAG)      │ 📊 Logs       │
│ ─── Library ───        │                       │ 🔧 Tools      │
│ 🔍 Memory              │                       │               │
│ ◇ Workflows            │                       │               │
│ ⏰ Scheduled           │                       │               │
│ 🛒 Marketplace         │                       │               │
│ 📊 Performance         │                       │               │
│ ⚙ Settings             │                       │               │
├────────────────────────┼───────────────────────┼───────────────┤
│        Execution Timeline (bottom, full width)                 │
│  Step 1 ████ Step 2 ████ Step 3 ░░░ Step 4 ░░░                │
└─────────────────────────────────────────────────────────────────┘
```

## Left Sidebar

### Task Management
- **New Task** (`Alt+N`) - Create new task
- **Active Tasks** - Currently running/in-progress tasks
- **Failed Tasks** - Tasks that failed, with retry options

### Library
- **Memory** - Browse semantic/episodic/procedural memory
- **Workflows** - Saved workflow definitions
- **Scheduled** - Cron jobs and scheduled tasks
- **Integrations** - Connected services (Gmail, GitHub, etc.)
- **Performance** - Metrics and analytics

### Footer
- **Documentation** - Quick access to docs
- **Settings** - Workspace and account settings

## Main Workspace

### Task Composer
The primary interface for creating new tasks:

```
┌────────────────────────────────────────────────────────────┐
│ What should we run?                                        │
│ ┌──────────────────────────────────────────────────────┐  │
│ │ Research top 10 AI companies and save as CSV          │  │
│ └──────────────────────────────────────────────────────┘  │
│                                                            │
│ Source text (optional)                                     │
│ ┌──────────────────────────────────────────────────────┐  │
│ │ Paste notes, lists, Markdown or HTML here...          │  │
│ └──────────────────────────────────────────────────────┘  │
│                                                            │
│ ▼ Execution settings ▼                                     │
│ ┌────────────┐ ┌──────────┐ ┌────────┐ ┌──────────────┐  │
│ │ Mode       │ │ Priority │ │ Runs   │ │ Interval     │  │
│ │ Balanced ▼ │ │ Normal ▼ │ │ 1      │ │ 60 min ▼     │  │
│ └────────────┘ └──────────┘ └────────┘ └──────────────┘  │
│                                                            │
│ [ Plan ] [ Run Task ▶ ]                                    │
└────────────────────────────────────────────────────────────┘
```

### Execution Plan View
Visual DAG showing execution plan:

```
┌────────────────────────────────────────────────────────────┐
│ Research top 10 AI companies        [◀ Back] [▶ Run]      │
├────────────────────────────────────────────────────────────┤
│  ┌─────────┐     ┌─────────┐     ┌─────────┐              │
│  │ research │────▶│ extract │────▶│  file   │              │
│  │  (0)    │     │  (1)    │     │  (2)    │              │
│  └─────────┘     └────┬────┘     └─────────┘              │
│        │              │                                 │
│  ┌─────┴──────┐  ┌─────┴──────┐                          │
│  │  extract   │  │  transform │                          │
│  │   (1)      │  │   (3)      │                          │
│  └────────────┘  └────────────┘                          │
│                                                         │
│ Legend: ○ Pending  ● Running  ✓ Complete  ✗ Failed     │
└────────────────────────────────────────────────────────────┘
```

### Task Detail View
Click any task to see detailed execution:

```
┌────────────────────────────────────────────────────────────┐
│ Step 2: Extract Data                    [← Back] [Details] │
├────────────────────────────────────────────────────────────┤
│ Tool: extract          Status: ✓ Completed                 │
│ Description: Extract funding data from HTML               │
│                                                          │
│ Input:                                                    │
│   Selector: [data-testid='funding']                       │
│                                                          │
│ Output:                                                   │
│   {                                                       │
│     "company": "OpenAI",                                  │
│     "funding": "$11.3B",                                  │
│     "round": "Series E"                                   │
│   }                                                       │
│                                                          │
│ Verification: ✓ Passed (confidence: 0.95)                │
│ Duration: 1.2s | Retries: 0                               │
│                                                          │
│ Evidence:                                                 │
│   Screenshot: [view]                                      │
│   Accessibility tree: [view]                              │
│   Network requests: [view]                                │
└────────────────────────────────────────────────────────────┘
```

## Right Workspace (Tabbed)

### 🌐 Browser Tab
- Live iframe browser view
- Address bar with navigation
- Fullscreen toggle
- DevTools access

### 🖥 Terminal Tab
- xterm.js based terminal
- Full shell access
- Copy/paste support
- Font size adjustment

### 📁 Files Tab
- Tree view file explorer
- Search/filter
- Drag-drop upload
- Download/delete actions

### 📊 Logs Tab
- Real-time log streaming
- Filter by level (info/warn/error)
- Search/filter
- Export logs

### 🔧 Tools Tab
- Available tools list
- Tool schemas and examples
- Test tool execution
- Permission indicators

## Execution Timeline

Bottom panel showing real-time execution progress:

```
┌────────────────────────────────────────────────────────────┐
│ Execution Timeline                              3/4 Done   │
├────────────────────────────────────────────────────────────┤
│ ████████████████████████████░░░░░░░░░░░░░░  75%           │
│ 1. research    ✓ 1.2s  ◉                                 │
│ 2. extract     ✓ 0.8s  ◉                                 │
│ 3. transform   ● 0.3s  ◉  Running...                     │
│ 4. file        ○ 0.0s  ○  Pending                        │
│ 5. notify      ○ 0.0s  ○  Pending                        │
│                                                          │
│ [Pause] [Cancel] [Retry Failed] [View Logs]             │
└────────────────────────────────────────────────────────────┘
```

## Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| `Alt+N` | New Task |
| `Alt+P` | Plan |
| `Alt+R` | Run Task |
| `Alt+S` | Save Workflow |
| `Ctrl+K` | Command Palette |
| `Ctrl+/` | Search |
| `Escape` | Close Modal / Deselect |
| `←/→` | Navigate DAG |
| `Enter` | Select Node / Run |
| `Delete` | Delete Node |
| `Ctrl+Z` | Undo |
| `Ctrl+Y` | Redo |
| `Ctrl+S` | Save Workflow |
| `Ctrl+Shift+E` | Export Workflow |
| `Ctrl+Shift+I` | Import Workflow |

## Responsive Behavior

| Breakpoint | Layout |
|------------|--------|
| `< 768px` | Stacked: Sidebar → Main → Right (tabs) |
| `768px - 1024px` | Left sidebar collapsible, Right as drawer |
| `> 1024px` | Three-pane full layout |

## Accessibility

- WCAG 2.1 AA compliant
- Full keyboard navigation
- Screen reader support (ARIA labels)
- High contrast mode
- Focus indicators
- Reduced motion support