'use client'

import { useState, useRef, useEffect } from 'react'
import { RefreshCw, Maximize2, Minimize2, Search, Shield, Loader2 } from 'lucide-react'
import { clsx } from 'clsx'

interface LiveBrowserViewProps {
  url?: string
  onNavigate?: (url: string) => void
}

export function LiveBrowserView({ url: initialUrl = 'about:blank', onNavigate }: LiveBrowserViewProps) {
  const [url, setUrl] = useState(initialUrl)
  const [isLoading, setIsLoading] = useState(false)
  const [isFullscreen, setIsFullscreen] = useState(false)
  const iframeRef = useRef<HTMLIFrameElement>(null)

  useEffect(() => {
    if (iframeRef.current) {
      iframeRef.current.src = url
    }
  }, [url])

  const handleNavigate = (e: React.FormEvent) => {
    e.preventDefault()
    let newUrl = url
    if (!newUrl.startsWith('http://') && !newUrl.startsWith('https://') && !newUrl.startsWith('about:')) {
      newUrl = 'https://' + newUrl
    }
    setUrl(newUrl)
    onNavigate?.(newUrl)
  }

  const handleMessage = (e: MessageEvent) => {
    if (e.data.type === 'navigation') {
      setUrl(e.data.url)
    }
  }

  useEffect(() => {
    window.addEventListener('message', handleMessage)
    return () => window.removeEventListener('message', handleMessage)
  }, [])

  const toggleFullscreen = () => {
    if (iframeRef.current) {
      if (!isFullscreen) {
        iframeRef.current.requestFullscreen()
      } else {
        document.exitFullscreen()
      }
      setIsFullscreen(!isFullscreen)
    }
  }

  return (
    <div className="flex flex-col h-full bg-background">
      {/* Address Bar */}
      <div className="flex items-center gap-2 p-2 border-b border-border bg-card">
        <form onSubmit={handleNavigate} className="flex-1 flex items-center gap-2">
          <Shield className="w-4 h-4 text-muted-foreground" />
          <input
            type="text"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleNavigate(e)}
            className={clsx(
              'flex-1 px-3 py-2 rounded-lg border border-input bg-background',
              'focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent',
              'text-sm font-mono'
            )}
            placeholder="Enter URL..."
          />
          <button
            type="submit"
            className="px-3 py-2 rounded-lg bg-primary text-primary-foreground text-sm hover:bg-primary/90 transition-colors"
          >
            Go
          </button>
        </form>

        <div className="flex items-center gap-1">
          <button
            onClick={() => iframeRef.current?.contentWindow?.location.reload()}
            disabled={isLoading}
            className="p-2 rounded-lg hover:bg-accent transition-colors disabled:opacity-50"
            title="Reload"
          >
            {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />}
          </button>
          <button
            onClick={toggleFullscreen}
            className="p-2 rounded-lg hover:bg-accent transition-colors"
            title={isFullscreen ? 'Exit fullscreen' : 'Fullscreen'}
          >
            {isFullscreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
          </button>
        </div>
      </div>

      {/* Browser Viewport */}
      <div className="flex-1 relative overflow-hidden">
        <iframe
          ref={iframeRef}
          src={url}
          className="w-full h-full border-0"
          sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-modals allow-downloads"
          onLoad={() => setIsLoading(false)}
          onLoadStart={() => setIsLoading(true)}
        />
        {isLoading && (
          <div className="absolute inset-0 flex items-center justify-center bg-background/80 z-10">
            <Loader2 className="w-8 h-8 animate-spin text-primary" />
          </div>
        )}
      </div>
    </div>
  )
}