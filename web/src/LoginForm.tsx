import { type FormEvent, useState } from 'react'
import { saveLogin } from './api'

const MESSAGES: Record<string, string> = {
  wrong_credentials: 'The camera refused this password. Check the one you set under NVR connection.',
  offline: 'The camera did not answer. Check that it is on and try again.',
  local_access_disabled: 'NVR connection is off. Turn it on in the Yoosee app and try again.',
}

export function LoginForm({ onSaved }: { onSaved: () => void }) {
  const [user, setUser] = useState('admin')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const result = await saveLogin(user, password)
      if (result.saved) {
        setPassword('')
        onSaved()
      } else {
        setError(MESSAGES[result.state] ?? 'Could not confirm the password.')
      }
    } catch {
      setError('Could not save. Check the user and password and try again.')
    } finally {
      setBusy(false)
    }
  }

  const field = 'mt-1 block w-full rounded-lg border border-line bg-night px-3 py-2.5'
  return (
    <form onSubmit={submit} className="max-w-sm space-y-4">
      <label className="block font-medium">
        User
        <input className={field} value={user} onChange={(e) => setUser(e.target.value)} autoComplete="off" required />
      </label>
      <label className="block font-medium">
        NVR connection password
        <input
          className={field}
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete="off"
          required
        />
      </label>
      {error && (
        <p role="alert" className="text-alarm">
          {error}
        </p>
      )}
      <button disabled={busy} className="rounded-lg bg-iris px-5 py-3 font-semibold text-night disabled:opacity-60">
        {busy ? 'Testing on the camera…' : 'Test and save'}
      </button>
      <p className="text-sm text-slate">
        Stored in your Windows user environment variables, outside the project folder.
      </p>
    </form>
  )
}
