export type CameraState =
  | 'offline'
  | 'local_access_disabled'
  | 'needs_credentials'
  | 'wrong_credentials'
  | 'ready'
  | 'unknown'

export type Status = { state: CameraState; host: string | null; scanning: boolean }
export type Direction = 'up' | 'down' | 'left' | 'right'

async function call<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await fetch(`/api/${path}`, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!response.ok) throw new Error(String(response.status))
  return response.json()
}

export const getStatus = () => call<Status>('status')
export const discover = () => call<Status>('discover', 'POST')
export const move = (direction: Direction) => call('move', 'POST', { direction })
export const saveLogin = (user: string, password: string) =>
  call<{ state: CameraState; saved: boolean }>('credentials', 'PUT', { user, password })

export type Label = 'person' | 'cat' | 'dog'
export type Detection = { id: number; label: Label; score: number; box: [number, number, number, number] }
export type Detections = { running: boolean; error: string | null; follow: boolean; detections: Detection[] }
export type Appearance = {
  id: number; label: Label; track_id: number; start_ts: number; end_ts: number
  clip: string | null; thumb: string | null
}
export type Counter = { label: Label; total: number; last_ts: number }
export type Summary = { counters: Counter[]; today: Counter[]; last: Appearance | null }

export const getDetections = () => call<Detections>('detections')
export const setFollow = (enabled: boolean) => call<{ follow: boolean }>('follow', 'PUT', { enabled })
export const getEvents = (limit = 40) => call<Appearance[]>(`events?limit=${limit}`)
export const getSummary = () => call<Summary>('summary')

export type Settings = { record: boolean; follow: boolean; max_gb: number; used_gb: number }
export const getSettings = () => call<Settings>('settings')
export const putSettings = (change: Partial<Omit<Settings, 'used_gb'>>) => call<Settings>('settings', 'PUT', change)
