import { useCallback, useEffect, useState } from 'react'
import { type Status, discover, getStatus } from './api'
import { Live } from './Live'
import { Setup } from './Setup'

export default function App() {
  const [status, setStatus] = useState<Status | null>(null)
  const [down, setDown] = useState(false)

  const refresh = useCallback(async () => {
    try {
      setStatus(await getStatus())
      setDown(false)
    } catch {
      setDown(true)
    }
  }, [])

  const settled = status?.state === 'ready' || status?.state === 'unknown'
  useEffect(() => {
    void refresh()
    const timer = setInterval(refresh, settled ? 30000 : 5000)
    return () => clearInterval(timer)
  }, [refresh, settled])

  if (down) {
    return (
      <main className="mx-auto max-w-xl px-5 py-24">
        <h1 className="text-3xl font-bold">The camera service is not running</h1>
        <p className="mt-3 text-lg">In the project folder, run <code>uv run camtrack serve</code>. This page comes back on its own.</p>
      </main>
    )
  }
  if (!status) return <p className="p-10 text-lg">Checking the camera…</p>
  if (settled) return <Live host={status.host ?? ''} onSaved={refresh} />
  return (
    <Setup
      status={status}
      onSaved={refresh}
      onScan={async () => {
        setStatus({ ...status, scanning: true })
        try {
          setStatus(await discover())
        } catch {
          setDown(true)
        }
      }}
    />
  )
}
