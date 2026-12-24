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
