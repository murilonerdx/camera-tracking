import { type FormEvent, useState } from 'react'
import { saveLogin } from './api'

const MESSAGES: Record<string, string> = {
  wrong_credentials: 'A câmera recusou essa senha. Confira a que você definiu em Conexão NVR.',
  offline: 'A câmera não respondeu. Veja se ela está ligada e tente de novo.',
  local_access_disabled: 'A Conexão NVR está desligada. Ative no app Yoosee e tente de novo.',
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
        setError(MESSAGES[result.state] ?? 'Não foi possível confirmar a senha.')
      }
    } catch {
      setError('Não foi possível salvar. Confira o usuário e a senha e tente de novo.')
    } finally {
      setBusy(false)
    }
  }

  const field = 'mt-1 block w-full rounded-lg border border-slate/50 bg-white px-3 py-2.5'
  return (
    <form onSubmit={submit} className="max-w-sm space-y-4">
      <label className="block font-medium">
        Usuário
        <input className={field} value={user} onChange={(e) => setUser(e.target.value)} autoComplete="off" required />
      </label>
      <label className="block font-medium">
        Senha da Conexão NVR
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
      <button disabled={busy} className="rounded-lg bg-ink px-5 py-3 font-semibold text-white disabled:opacity-60">
        {busy ? 'Testando na câmera…' : 'Testar e salvar'}
      </button>
      <p className="text-sm text-slate">
        Fica salva nas variáveis de ambiente do seu usuário do Windows, fora da pasta do projeto.
      </p>
    </form>
  )
}
