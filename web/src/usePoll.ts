import { useEffect, useState } from 'react'

/** Poll an API call every `ms`, keeping the last good value. */
export function usePoll<T>(load: () => Promise<T>, ms: number): T | null {
  const [value, setValue] = useState<T | null>(null)
  useEffect(() => {
    let live = true
    const tick = () => load().then((v) => live && setValue(v)).catch(() => {})
    tick()
    const timer = setInterval(tick, ms)
    return () => {
      live = false
      clearInterval(timer)
    }
  }, [load, ms])
  return value
}
