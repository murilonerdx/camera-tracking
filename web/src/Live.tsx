import { Settings, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { EyeControl } from './EyeControl'
import { LoginForm } from './LoginForm'

export function Live({ host, onSaved }: { host: string; onSaved: () => void }) {
  const [attempt, setAttempt] = useState(0)
  const [video, setVideo] = useState<'loading' | 'on' | 'failed'>('loading')
  const [settings, setSettings] = useState(false)

  useEffect(() => {
    if (video !== 'failed') return
    const timer = setTimeout(() => {
      setAttempt((n) => n + 1)
      setVideo('loading')
    }, 5000)
    return () => clearTimeout(timer)
  }, [video])

  return (
    <main className="mx-auto max-w-[1600px] px-4 py-5 sm:px-6">
      <header className="mb-4 flex items-center justify-between">
        <h1 className="text-2xl font-bold">Câmera de casa</h1>
        <button
          onClick={() => setSettings(!settings)}
          aria-expanded={settings}
          className="flex items-center gap-2 rounded-lg px-3 py-2 font-medium hover:bg-ink/10"
        >
          {settings ? <X size={20} /> : <Settings size={20} />}
          {settings ? 'Fechar' : 'Configurar câmera'}
        </button>
      </header>
      <div className="grid items-start gap-6 lg:grid-cols-[1fr_20rem]">
        <div className="relative grid aspect-video place-items-center overflow-hidden rounded-xl bg-ink text-white">
          <img
            key={attempt}
            src={`/api/video?n=${attempt}`}
            alt="Imagem ao vivo da câmera"
            className={video === 'on' ? 'size-full object-contain' : 'absolute size-px opacity-0'}
            onLoad={() => setVideo('on')}
            onError={() => setVideo('failed')}
          />
          {video !== 'on' && (
            <p role="status" className="px-6 text-center text-lg">
              {video === 'loading' ? 'Abrindo o vídeo…' : 'O vídeo não chegou. Nova tentativa em instantes.'}
            </p>
          )}
        </div>
        <aside className="rounded-xl bg-pane p-6">
          {settings ? (
            <>
              <h2 className="mb-1 text-xl font-semibold">Acesso à câmera</h2>
              <p className="mb-5 text-slate">Conectada em {host}. Mudou a senha no app? Atualize aqui.</p>
              <LoginForm onSaved={() => { setSettings(false); setAttempt(attempt + 1); setVideo('loading'); onSaved() }} />
            </>
          ) : (
            <EyeControl />
          )}
        </aside>
      </div>
    </main>
  )
}
