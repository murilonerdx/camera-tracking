import Settings from 'lucide-react/icons/settings'
import X from 'lucide-react/icons/x'
import { useState } from 'react'
import { EyeControl } from './EyeControl'
import { LoginForm } from './LoginForm'
import { useLiveVideo } from './useLiveVideo'

export function Live({ host, onSaved }: { host: string; onSaved: () => void }) {
  const [settings, setSettings] = useState(false)
  const { videoRef, state, setPlaying } = useLiveVideo(true)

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
          <video
            ref={videoRef}
            autoPlay
            muted
            playsInline
            aria-label="Imagem ao vivo da câmera"
            className="absolute inset-0 size-full object-contain"
            onPlaying={setPlaying}
          />
          {state !== 'playing' && (
            <p role="status" className="relative px-6 text-center text-lg">
              {state === 'connecting'
                ? 'Abrindo o vídeo… pode levar alguns segundos.'
                : 'O vídeo caiu. Reconectando…'}
            </p>
          )}
        </div>
        <aside className="rounded-xl bg-pane p-6">
          {settings ? (
            <>
              <h2 className="mb-1 text-xl font-semibold">Acesso à câmera</h2>
              <p className="mb-5 text-slate">Conectada em {host}. Mudou a senha no app? Atualize aqui.</p>
              <LoginForm onSaved={() => { setSettings(false); onSaved() }} />
            </>
          ) : (
            <EyeControl />
          )}
        </aside>
      </div>
    </main>
  )
}
