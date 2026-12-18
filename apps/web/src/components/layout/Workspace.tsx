'use client'

import { useState } from 'react'
import { LeftSidebar } from './LeftSidebar'
import { MainWorkspace } from './MainWorkspace'
import { RightWorkspace } from './RightWorkspace'
import { ExecutionTimeline } from './ExecutionTimeline'

export function Workspace() {
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [rightPanelOpen, setRightPanelOpen] = useState(true)

  return (
    <div className="flex h-screen bg-background overflow-hidden">
      {/* Left Sidebar */}
      <aside className={`flex flex-col transition-all duration-300 ${
        sidebarOpen ? 'w-72' : 'w-16'
      } bg-card border-r border-border`}>
        <LeftSidebar collapsed={!sidebarOpen} onToggle={setSidebarOpen} />
      </aside>

      {/* Main Workspace */}
      <main className="flex-1 flex flex-col min-w-0 overflow-hidden">
        <MainWorkspace />
      </main>

      {/* Right Workspace */}
      <aside className={`flex flex-col transition-all duration-300 ${
        rightPanelOpen ? 'w-96' : 'w-0 overflow-hidden'
      } bg-card border-l border-border`}>
        <RightWorkspace />
      </aside>

      {/* Execution Timeline - Bottom */}
      <ExecutionTimeline />

      {/* Toggle buttons */}
      <button
        onClick={() => setSidebarOpen(!sidebarOpen)}
        className="fixed left-4 top-4 z-50 p-2 rounded-lg bg-card border border-border shadow-lg hover:bg-accent transition-colors"
        aria-label={sidebarOpen ? 'Collapse sidebar' : 'Expand sidebar'}
      >
        {sidebarOpen ? '◀' : '▶'}
      </button>

      <button
        onClick={() => setRightPanelOpen(!rightPanelOpen)}
        className="fixed right-4 top-4 z-50 p-2 rounded-lg bg-card border border-border shadow-lg hover:bg-accent transition-colors"
        aria-label={rightPanelOpen ? 'Collapse right panel' : 'Expand right panel'}
      >
        {rightPanelOpen ? '▶' : '◀'}
      </button>
    </div>
  )
}