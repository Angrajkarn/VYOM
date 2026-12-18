import { create } from 'zustand'
import { devtools, persist } from 'zustand/middleware'
import type { Task, ExecutionPlan, ExecutionStep, StepStatus, ToolResult, WorkflowDefinition } from '@/types'

interface TaskState {
  // Current task
  currentTask: Task | null
  currentPlan: ExecutionPlan | null

  // Task list
  tasks: Task[]
  activeTaskIds: string[]

  // Workflows
  workflows: WorkflowDefinition[]

  // Tools
  toolManifests: Record<string, any>

  // VYOM State
  vyomEnabled: boolean
  vyomMinimized: boolean
  vyomExpanded: boolean

  // Actions
  setCurrentTask: (task: Task | null) => void
  setCurrentPlan: (plan: ExecutionPlan | null) => void
  updateStepStatus: (stepId: string, status: StepStatus, result?: ToolResult) => void
  addTask: (task: Task) => void
  updateTask: (taskId: string, updates: Partial<Task>) => void
  removeTask: (taskId: string) => void
  setTasks: (tasks: Task[]) => void
  addWorkflow: (workflow: WorkflowDefinition) => void
  updateWorkflow: (workflowId: string, updates: Partial<WorkflowDefinition>) => void
  removeWorkflow: (workflowId: string) => void
  setToolManifests: (manifests: Record<string, any>) => void

  // VYOM Actions
  setVyomEnabled: (enabled: boolean) => void
  setVyomMinimized: (minimized: boolean) => void
  setVyomExpanded: (expanded: boolean) => void
  toggleVyom: () => void
  toggleVyomMinimized: () => void
  toggleVyomExpanded: () => void
}

export const useTaskStore = create<TaskState>()(
  devtools(
    (set) => ({
      currentTask: null,
      currentPlan: null,
      tasks: [],
      activeTaskIds: [],
      workflows: [],
      toolManifests: {},

      setCurrentTask: (task) => set({ currentTask: task }),
      setCurrentPlan: (plan) => set({ currentPlan: plan }),

      updateStepStatus: (stepId, status, result) =>
        set((state) => {
          if (!state.currentPlan) return state
          const steps = state.currentPlan.steps.map((step) =>
            step.id === stepId ? { ...step, status, result } : step
          )
          return { currentPlan: { ...state.currentPlan, steps } }
        }),

      addTask: (task) =>
        set((state) => ({
          tasks: [task, ...state.tasks],
          activeTaskIds: [task.id, ...state.activeTaskIds],
        })),

      updateTask: (taskId, updates) =>
        set((state) => ({
          tasks: state.tasks.map((t) => (t.id === taskId ? { ...t, ...updates } : t)),
        })),

      removeTask: (taskId) =>
        set((state) => ({
          tasks: state.tasks.filter((t) => t.id !== taskId),
          activeTaskIds: state.activeTaskIds.filter((id) => id !== taskId),
        })),

      setTasks: (tasks) => set({ tasks }),

      addWorkflow: (workflow) =>
        set((state) => ({ workflows: [workflow, ...state.workflows] })),

      updateWorkflow: (workflowId, updates) =>
        set((state) => ({
          workflows: state.workflows.map((w) =>
            w.id === workflowId ? { ...w, ...updates } : w
          ),
        })),

      removeWorkflow: (workflowId) =>
        set((state) => ({
          workflows: state.workflows.filter((w) => w.id !== workflowId),
        })),

      setToolManifests: (manifests) => set({ toolManifests: manifests }),

      // VYOM Actions
      setVyomEnabled: (enabled) => set({ vyomEnabled: enabled }),
      setVyomMinimized: (minimized) => set({ vyomMinimized: minimized }),
      setVyomExpanded: (expanded) => set({ vyomExpanded: expanded }),
      toggleVyom: () => set((state) => ({ vyomEnabled: !state.vyomEnabled })),
      toggleVyomMinimized: () => set((state) => ({ vyomMinimized: !state.vyomMinimized })),
      toggleVyomExpanded: () => set((state) => ({ vyomExpanded: !state.vyomExpanded })),
    }),
    { name: 'vyom-task-store' }
  )
)