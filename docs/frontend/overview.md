# Frontend Architecture

VYOM's frontend is a modern, responsive three-pane workspace built with Next.js 15, React 18, and TypeScript.

## Tech Stack

| Component | Technology |
|-----------|------------|
| Framework | Next.js 15 (App Router) |
| Language | TypeScript 5 |
| Styling | Tailwind CSS 3.4 |
| State | Zustand + TanStack Query |
| Visualization | React Flow 11 |
| Terminal | xterm.js 5 |
| Editor | Monaco Editor |
| Icons | Lucide React |
| Date | date-fns |

## Project Structure

```
apps/web/
├── src/
│   ├── app/                    # Next.js App Router pages
│   │   ├── api/                # API routes (proxy to backend)
│   │   ├── layout.tsx          # Root layout
│   │   ├── page.tsx            # Main workspace
│   │   └── globals.css         # Global styles
│   ├── components/
│   │   ├── layout/             # Workspace layout components
│   │   │   ├── Workspace.tsx   # Main three-pane layout
│   │   │   ├── LeftSidebar.tsx # Navigation sidebar
│   │   │   ├── MainWorkspace.tsx # Central workspace
│   │   │   ├── RightWorkspace.tsx # Right panel
│   │   │   └── ExecutionTimeline.tsx # Bottom timeline
│   │   ├── task/               # Task-related components
│   │   │   ├── TaskComposer.tsx    # Task creation form
│   │   │   ├── ExecutionPlanView.tsx # DAG visualization
│   │   │   ├── TaskDetail.tsx      # Task detail view
│   │   │   ├── TaskComposer.tsx    # Task creation
│   │   │   └── WorkflowNodeConfig.tsx # Node configuration
│   │   ├── workflow/           # Workflow builder
│   │   │   ├── WorkflowBuilder.tsx   # Main builder
│   │   │   ├── WorkflowSidebar.tsx   # Node palette
│   │   │   ├── WorkflowToolbar.tsx   # Top toolbar
│   │   │   ├── WorkflowNodeComponent.tsx # Node rendering
│   │   │   ├── WorkflowNodeConfig.tsx  # Node config panel
│   │   │   └── VariableManager.tsx   # Variable management
│   │   ├── browser/            # Browser automation
│   │   │   ├── LiveBrowserView.tsx   # iframe browser
│   │   │   └── Terminal.tsx          # xterm.js terminal
│   │   ├── files/              # File explorer
│   │   │   └── FileExplorer.tsx
│   │   ├── logs/               # Execution logs
│   │   │   └── ExecutionLogs.tsx
│   │   ├── tools/              # Tool inspector
│   │   │   └── ToolInspector.tsx
│   │   ├── workflow/           # Workflow components
│   │   │   ├── WorkflowSettings.tsx  # Settings modal
│   │   │   └── VariableManager.tsx   # Variable panel
│   │   └── ui/                 # Base UI components
│   │       └── tabs.tsx        # Tab component
│   ├── hooks/                  # Custom React hooks
│   │   ├── useTaskStore.ts     # Zustand store
│   │   ├── useWebSocket.ts     # WebSocket connection
│   │   └── useKeyboardShortcuts.ts
│   ├── lib/                    # Utilities
│   │   ├── api.ts              # API client
│   │   ├── utils.ts            # Helpers
│   │   └── validations.ts      # Zod schemas
│   ├── stores/                 # Zustand stores
│   │   └── useTaskStore.ts
│   └── types/                  # TypeScript types
│       ├── index.ts            # Core types
│       └── workflow.ts         # Workflow types
├── public/                     # Static assets
├── package.json
├── tsconfig.json
├── tailwind.config.ts
├── next.config.js
└── package.json
```

## Three-Pane Workspace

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

### Left Sidebar Components

- **New Task**: Create new task
- **Active/Failed Tasks**: Filterable task lists
- **Library**: Memory, Workflows, Schedule, Integrations, Performance
- **Collapsible sections** with keyboard shortcuts

### Main Workspace

- **Task Composer**: Objective, source text, execution settings
- **Execution Plan View**: React Flow DAG with node status
- **Task Detail**: Step-by-step execution with logs

### Right Workspace (Tabs)

| Tab | Component | Purpose |
|-----|-----------|---------|
| Browser | `LiveBrowserView` | iframe-based browser with address bar |
| Terminal | `Terminal` | xterm.js with shell |
| Files | `FileExplorer` | Tree view with search |
| Logs | `ExecutionLogs` | Real-time log streaming |
| Tools | `ToolInspector` | Available tools with schemas |

## State Management

### Zustand Store (`useTaskStore`)

```typescript
interface TaskState {
  currentTask: Task | null;
  currentPlan: ExecutionPlan | null;
  tasks: Task[];
  activeTaskIds: string[];
  workflows: WorkflowDefinition[];
  toolManifests: ToolManifest[];
  
  setCurrentTask: (task: Task | null) => void;
  setCurrentPlan: (plan: ExecutionPlan | null) => void;
  updateStepStatus: (stepId: string, status: StepStatus, result?: ToolResult) => void;
  addTask: (task: Task) => void;
  updateTask: (taskId: string, updates: Partial<Task>) => void;
  removeTask: (taskId: string) => void;
}
```

### TanStack Query

- Server state caching
- Automatic refetching
- Optimistic updates
- Background sync

## Real-time Updates

### WebSocket Connection

```typescript
const useWebSocket = (url: string) => {
  const [socket, setSocket] = useState<WebSocket>();
  const [messages, setMessages] = useState<Message[]>([]);
  
  useEffect(() => {
    const ws = new WebSocket(url);
    ws.onmessage = (e) => setMessages(prev => [...prev, JSON.parse(e.data)]);
    setSocket(ws);
    return () => ws.close();
  }, [url]);
  
  return { socket, messages, send: (msg) => socket?.send(JSON.stringify(msg)) };
}
```

### Message Types

```typescript
type WSMessage = 
  | { type: 'plan_update'; payload: ExecutionPlan }
  | { type: 'step_update'; payload: { stepId: string; status: StepStatus; result: ToolResult } }
  | { type: 'task_event'; payload: TaskEvent }
  | { type: 'approval_request'; payload: ApprovalRequest }
  | { type: 'metrics_update'; payload: Metrics }
  | { type: 'log_entry'; payload: LogEntry };
```

## Keyboard Shortcuts

```typescript
const shortcuts = {
  'alt+n': 'New Task',
  'alt+p': 'Plan',
  'alt+r': 'Run Task',
  'alt+s': 'Save Workflow',
  'alt+o': 'Open Workflow',
  'ctrl+k': 'Command Palette',
  'ctrl+/': 'Search',
  'escape': 'Close Modal / Deselect',
  'arrow keys': 'Navigate DAG',
  'enter': 'Select Node / Run',
  'delete': 'Delete Node',
  'ctrl+z': 'Undo',
  'ctrl+y': 'Redo',
};
```

## Theming

### CSS Variables

```css
:root {
  --background: 0 0% 100%;
  --foreground: 222.2 84% 4.9%;
  --card: 0 0% 100%;
  --card-foreground: 222.2 84% 4.9%;
  --primary: 262 83% 58%;
  --primary-foreground: 210 40% 98%;
  --secondary: 210 40% 96.1%;
  --secondary-foreground: 222.2 47.4% 11.2%;
  --muted: 210 40% 96.1%;
  --muted-foreground: 215.4 16.3% 46.9%;
  --accent: 210 40% 96.1%;
  --accent-foreground: 222.2 47.4% 11.2%;
  --destructive: 0 84.2% 60.2%;
  --destructive-foreground: 210 40% 98%;
  --border: 214.3 31.8% 91.4%;
  --input: 214.3 31.8% 91.4%;
  --ring: 262 83% 58%;
  --radius: 0.5rem;
}

.dark {
  --background: 222.2 84% 4.9%;
  --foreground: 210 40% 98%;
  /* ... */
}
```

### Theme Toggle

```typescript
const useTheme = () => {
  const [theme, setTheme] = useState<'light' | 'dark'>('system');
  
  useEffect(() => {
    const root = document.documentElement;
    if (theme === 'system') {
      const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
      root.classList.toggle('dark', prefersDark);
    } else {
      root.classList.toggle('dark', theme === 'dark');
    }
  }, [theme]);
  
  return { theme, setTheme };
};
```

## Responsive Design

### Breakpoints
```css
/* Tailwind defaults */
sm: 640px   /* Mobile landscape */
md: 768px   /* Tablet */
lg: 1024px  /* Desktop */
xl: 1280px  /* Large desktop */
2xl: 1536px /* Ultra-wide */
```

### Responsive Layout
```tsx
<div className="flex h-screen">
  <aside className="w-72 md:w-64 lg:w-72 flex-shrink-0">
    <LeftSidebar />
  </aside>
  <main className="flex-1 flex flex-col min-w-0">
    <MainWorkspace />
  </main>
  <aside className="hidden lg:block w-96">
    <RightWorkspace />
  </aside>
</div>
```

## Performance

### Code Splitting
```tsx
// Dynamic imports for heavy components
const WorkflowBuilder = dynamic(() => import('./WorkflowBuilder'), {
  loading: () => <Skeleton />,
  ssr: false,
});

const LiveBrowserView = dynamic(() => import('./LiveBrowserView'), {
  loading: () => <div className="h-full" />,
  ssr: false,
});
```

### Memoization
```tsx
const ExecutionPlanView = memo(({ plan, onDetail, onBack }) => {
  // ...
}, (prev, next) => 
  prev.plan.id === next.plan.id &&
  prev.plan.steps.length === next.plan.steps.length
);
```

### Virtualization
```tsx
import { FixedSizeList } from 'react-window';

<FixedSizeList
  height={600}
  itemCount={logs.length}
  itemSize={32}
  width="100%"
>
  {({ index, style }) => (
    <div style={style}>{logs[index].message}</div>
  )}
</FixedSizeList>
```

## Accessibility

- Semantic HTML
- ARIA labels and roles
- Keyboard navigation
- Focus management
- Color contrast (WCAG AA)
- Screen reader support
- Reduced motion support

## Testing

```bash
# Unit tests
npm test

# E2E tests
npm run test:e2e

# Visual regression
npm run test:visual

# Accessibility
npm run test:a11y
```

## Build & Deploy

```bash
# Development
npm run dev

# Production build
npm run build

# Preview production
npm run start

# Lint & Type Check
npm run lint
npm run type-check
```