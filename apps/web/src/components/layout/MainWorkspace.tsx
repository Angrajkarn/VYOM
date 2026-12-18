'use client'

import { useState } from 'react'
import { Send, X, RotateCw, Download, Edit2, ChevronLeft, ChevronRight } from 'lucide-react'
import { clsx } from 'clsx'
import { useTaskStore } from '@/stores/useTaskStore'
import { TaskComposer } from '@/components/task/TaskComposer'
import { ExecutionPlanView } from '@/components/task/ExecutionPlanView'
import { TaskDetail } from '@/components/task/TaskDetail'

export function MainWorkspace() {
  const { currentTask, currentPlan, setCurrentPlan } = useTaskStore()
  const [view, setView] = useState<'composer' | 'plan' | 'detail'>('composer')

  if (currentTask && view === 'detail') {
    return <TaskDetail task={currentTask} onBack={() => setView('plan')} />
  }

  if (currentPlan) {
    return (
      <div className="flex flex-col h-full">
        <ExecutionPlanView
          plan={currentPlan}
          onBack={() => setView('composer')}
          onDetail={() => setView('detail')}
        />
      </div>
    )
  }

  return <TaskComposer onPlanCreated={() => setView('plan')} />
}