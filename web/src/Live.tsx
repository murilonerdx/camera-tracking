import Crosshair from 'lucide-react/icons/crosshair'
import Film from 'lucide-react/icons/film'
import Settings from 'lucide-react/icons/settings'
import X from 'lucide-react/icons/x'
import { useState } from 'react'
import { type Settings, getDetections, getSettings, putSettings } from './api'
import { EyeControl } from './EyeControl'
import { LABELS } from './labels'
import { LoginForm } from './LoginForm'
import { Timeline } from './Timeline'
import { usePoll } from './usePoll'
import { useLiveVideo } from './useLiveVideo'

function Boxes() {
  const data = usePoll(getDetections, 250)
  return (
    <>
      {data?.detections.map((d) => {
        const [x1, y1, x2, y2] = d.box
        const { name, color } = LABELS[d.label]
        return (
          <div key={d.id} className="pointer-events-none absolute rounded-md border-2 transition-all duration-200"
            style={{ left: `${x1 * 100}%`, top: `${y1 * 100}%`, width: `${(x2 - x1) * 100}%`, height: `${(y2 - y1) * 100}%`, borderColor: color }}>
            <span className="absolute -top-7 left-0 whitespace-nowrap rounded px-1.5 py-0.5 text-sm font-semibold text-night" style={{ background: color }}>
              {name} {Math.round(d.score * 100)}%
            </span>
          </div>
        )
      })}
    </>
  )
}

function Switch({ on, busy, onToggle, Icon, label }: {
  on: boolean; busy: boolean; onToggle: () => void; Icon: typeof Crosshair; label: string
}) {
  return (
    <button role="switch" aria-checked={on} disabled={busy} onClick={onToggle}
      className={`flex w-full items-center gap-3 rounded-xl px-4 py-3 font-semibold ${on ? 'bg-iris text-night' : 'bg-night text-ink hover:bg-line'}`}>
      <Icon size={20} />
      {label}
      <span className="ml-auto text-sm">{on ? 'On' : 'Off'}</span>
    </button>
  )
}

function Options() {
  const status = usePoll(getDetections, 3000)
  const loaded = usePoll(getSettings, 15000)
  const [settings, setSettings] = useState<Settings | null>(null)
  const [busy, setBusy] = useState(false)
  const current = settings ?? loaded
  const change = async (patch: Partial<Settings>) => {
    setBusy(true)
    try { setSettings(await putSettings(patch)) } finally { setBusy(false) }
  }
  if (!current) return null
  const detecting = status?.error ? 'Detection is not running.' : !status?.running ? 'Detection is starting…' : null
  return (
    <div className="mt-6 space-y-5 border-t border-line pt-5">
      {detecting && <p className="text-sm text-alarm">{detecting}</p>}
      <div>
        <Switch on={current.follow} busy={busy} Icon={Crosshair} label="Follow what moves"
          onToggle={() => change({ follow: !current.follow })} />
        <p className="mt-2 text-sm text-slate">
          {current.follow ? 'The camera turns toward pets first, then people.' : 'The camera stays where you leave it.'}
        </p>
      </div>
      <div>
        <Switch on={current.record} busy={busy} Icon={Film} label="Record clips"
          onToggle={() => change({ record: !current.record })} />
        <p className="mt-2 text-sm text-slate">
          {current.record ? 'Short clips are saved when someone appears.' : 'Only the time and a snapshot are kept.'}
        </p>
        <label className="mt-3 flex items-center gap-2 text-sm text-slate">
          Keep up to
          <select value={current.max_gb} disabled={busy} onChange={(e) => change({ max_gb: Number(e.target.value) })}
            className="rounded-lg border border-line bg-night px-2 py-1 text-ink">
            {[1, 2, 5, 10, 20, 50].map((gb) => <option key={gb} value={gb}>{gb} GB</option>)}
          </select>
          of clips
        </label>
        <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-night" aria-hidden>
          <div className="h-full bg-iris" style={{ width: `${Math.min(100, (current.used_gb / current.max_gb) * 100)}%` }} />
        </div>
        <p className="mt-1 text-sm text-slate">{current.used_gb} GB used. The oldest clips are deleted first.</p>
      </div>
    </div>
  )
}

export function Live({ host, onSaved }: { host: string; onSaved: () => void }) {
  const [settings, setSettings] = useState(false)
  const { videoRef, state, setPlaying } = useLiveVideo(true)

  return (
    <main className="mx-auto max-w-[1600px] px-4 py-5 sm:px-6">
      <header className="mb-4 flex items-center gap-3">
        <h1 className="text-2xl font-bold">Home camera</h1>
        <span className={`flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-sm ${state === 'playing' ? 'bg-cat/15 text-cat' : 'bg-line text-slate'}`}>
          <span className={`size-2 rounded-full ${state === 'playing' ? 'animate-pulse bg-cat' : 'bg-slate'}`} />
          {state === 'playing' ? 'Live' : 'Offline'}
        </span>
        <button
          onClick={() => setSettings(!settings)}
          aria-expanded={settings}
          className="ml-auto flex items-center gap-2 rounded-lg px-3 py-2 font-medium hover:bg-ink/10"
        >
          {settings ? <X size={20} /> : <Settings size={20} />}
          {settings ? 'Close' : 'Camera access'}
        </button>
      </header>
      <div className="grid items-start gap-6 lg:grid-cols-[1fr_19rem]">
        <div className="relative grid aspect-video place-items-center overflow-hidden rounded-2xl bg-black">
          <video ref={videoRef} autoPlay muted playsInline aria-label="Live camera view"
            className="absolute inset-0 size-full object-contain" onPlaying={setPlaying} />
          {state === 'playing' ? (
            <div className="absolute inset-0"><Boxes /></div>
          ) : (
            <p role="status" className="relative px-6 text-center text-lg">
              {state === 'connecting' ? 'Opening the video… this can take a few seconds.' : 'Video dropped. Reconnecting…'}
            </p>
          )}
        </div>
        <aside className="rounded-2xl bg-pane p-6">
          {settings ? (
            <>
              <h2 className="mb-1 text-xl font-semibold">Camera access</h2>
              <p className="mb-5 text-slate">Connected at {host}. Changed the password in the app? Update it here.</p>
              <LoginForm onSaved={() => { setSettings(false); onSaved() }} />
            </>
          ) : (
            <>
              <EyeControl />
              <Options />
            </>
          )}
        </aside>
      </div>
      <div className="mt-8"><Timeline /></div>
    </main>
  )
}
