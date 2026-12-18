'use client'

import { useEffect, useRef, useState } from 'react'
import { Terminal as XTermTerminal } from 'xterm'
import { FitAddon } from 'xterm-addon-fit'
import { WebLinksAddon } from 'xterm-addon-web-links'
import 'xterm/css/xterm.css'
import { clsx } from 'clsx'
import { X, Maximize2, Minimize2, Copy, Trash2 } from 'lucide-react'

export function Terminal() {
  const containerRef = useRef<HTMLDivElement>(null)
  const [terminal, setTerminal] = useState<XTermTerminal | null>(null)
  const [isFullscreen, setIsFullscreen] = useState(false)
  const fitAddonRef = useRef<FitAddon>()

  useEffect(() => {
    if (!containerRef.current || terminal) return

    const term = new XTermTerminal({
      cursorBlink: true,
      fontFamily: '"JetBrains Mono", "Fira Code", monospace',
      fontSize: 13,
      lineHeight: 1.4,
      theme: {
        background: '#1e1e2e',
        foreground: '#cdd6f4',
        cursor: '#f5e0dc',
        selection: '#45475a',
        black: '#1e1e2e',
        red: '#f38ba8',
        green: '#a6e3a1',
        yellow: '#f9e2af',
        blue: '#89b4fa',
        magenta: '#f5c2e7',
        cyan: '#94e2d5',
        white: '#bac2de',
        brightBlack: '#585b70',
        brightRed: '#f38ba8',
        brightGreen: '#a6e3a1',
        brightYellow: '#f9e2af',
        brightBlue: '#89b4fa',
        brightMagenta: '#f5c2e7',
        brightCyan: '#94e2d5',
        brightWhite: '#a6adc8',
      },
    })

    const fitAddon = new FitAddon()
    const webLinksAddon = new WebLinksAddon()

    term.loadAddon(fitAddon)
    term.loadAddon(webLinksAddon)
    term.open(containerRef.current!)
    fitAddon.fit()

    // Welcome message
    term.writeln('\x1b[1;35mVYOM Terminal\x1b[0m')
    term.writeln('\x1b[2mReady for commands\x1b[0m')
    term.writeln('')

    // Shell prompt
    const prompt = '\x1b[1;36mvyom\x1b[0m:\x1b[1;34m~\x1b[0m$ '
    term.write(prompt)

    let currentLine = ''

    term.onData((data) => {
      const charCode = data.charCodeAt(0)

      // Handle special keys
      if (data === '\r') { // Enter
        term.write('\r\n')
        const command = currentLine.trim()
        currentLine = ''

        if (command) {
          term.writeln(`\x1b[2mExecuting: ${command}\x1b[0m`)
          // Would send to backend for execution
          term.writeln(`\x1b[33m[Simulated] Command "${command}" would be sent to VYOM backend\x1b[0m`)
        }
        term.write(prompt)
      } else if (charCode === 127 || data === '\x08') { // Backspace
        if (currentLine.length > 0) {
          currentLine = currentLine.slice(0, -1)
          term.write('\b \b')
        }
      } else if (data === '\t') { // Tab
        // Tab completion would go here
      } else if (data >= ' ' && data <= '~') { // Printable characters
        currentLine += data
        term.write(data)
      }
    })

    setTerminal(term)
    fitAddonRef.current = fitAddon

    const handleResize = () => fitAddon.fit()
    window.addEventListener('resize', handleResize)

    return () => {
      term.dispose()
      window.removeEventListener('resize', handleResize)
    }
  }, [])

  const clearTerminal = () => {
    terminal?.clear()
    terminal?.write('\x1b[1;35mVYOM Terminal\x1b[0m\r\n\x1b[2mReady for commands\x1b[0m\r\n\r\n')
    terminal?.write('\x1b[1;36mvyom\x1b[0m:\x1b[1;34m~\x1b[0m$ ')
  }

  const toggleFullscreen = () => setIsFullscreen(!isFullscreen)

  if (!terminal) return <div className="flex-1 flex items-center justify-center">Loading terminal...</div>

  return (
    <div className={clsx('flex flex-col h-full bg-terminal-bg', isFullscreen && 'fixed inset-0 z-50')}>
      {/* Header */}
      <div className="flex items-center justify-between px-3 py-2 border-b border-border bg-card">
        <div className="flex items-center gap-2">
          <span className="text-xs text-muted-foreground font-mono">vyom@workspace:~$</span>
        </div>
        <div className="flex items-center gap-1">
          <button onClick={clearTerminal} className="p-1.5 rounded hover:bg-accent transition-colors" title="Clear">
            <Trash2 className="w-4 h-4" />
          </button>
          <button onClick={toggleFullscreen} className="p-1.5 rounded hover:bg-accent transition-colors" title={isFullscreen ? 'Exit fullscreen' : 'Fullscreen'}>
            {isFullscreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
          </button>
        </div>
      </div>

      {/* Terminal Container */}
      <div ref={containerRef} className="flex-1" style={{ minHeight: 0 }} />
    </div>
  )
}