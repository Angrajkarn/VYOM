'use client'

import { useState } from 'react'
import { Tab, Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Terminal } from '@/components/browser/Terminal'
import { LiveBrowserView } from '@/components/browser/LiveBrowserView'
import { FileExplorer } from '@/components/files/FileExplorer'
import { ExecutionLogs } from '@/components/logs/ExecutionLogs'
import { ToolInspector } from '@/components/tools/ToolInspector'

export function RightWorkspace() {
  return (
    <Tabs defaultValue="browser" className="flex flex-col h-full">
      <TabsList className="grid w-full grid-cols-5 bg-card border-b border-border">
        <TabsTrigger value="browser">🌐 Browser</TabsTrigger>
        <TabsTrigger value="terminal">🖥 Terminal</TabsTrigger>
        <TabsTrigger value="files">📁 Files</TabsTrigger>
        <TabsTrigger value="logs">📊 Logs</TabsTrigger>
        <TabsTrigger value="tools">🔧 Tools</TabsTrigger>
      </TabsList>

      <TabsContent value="browser" className="flex-1 p-0">
        <LiveBrowserView />
      </TabsContent>

      <TabsContent value="terminal" className="flex-1 p-0">
        <Terminal />
      </TabsContent>

      <TabsContent value="files" className="flex-1 p-0">
        <FileExplorer />
      </TabsContent>

      <TabsContent value="logs" className="flex-1 p-0">
        <ExecutionLogs />
      </TabsContent>

      <TabsContent value="tools" className="flex-1 p-0">
        <ToolInspector />
      </TabsContent>
    </Tabs>
  )
}