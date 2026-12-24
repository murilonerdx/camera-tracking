import X from 'lucide-react/icons/x'
import { useState } from 'react'
import { type Appearance, type Summary, getEvents, getSummary } from './api'
import { LABELS, ago, clock } from './labels'
import { usePoll } from './usePoll'

function Today({ summary }: { summary: Summary | null }) {
  const counts = Object.fromEntries((summary?.today ?? []).map((c) => [c.label, c]))
  const last = summary?.last
  return (
    <section aria-labelledby="today">
      <h2 id="today" className="text-lg font-semibold">Last 24 hours</h2>
      <div className="mt-3 grid grid-cols-3 gap-3">
        {(['cat', 'person', 'dog'] as const).map((label) => {
          const { plural, color, Icon } = LABELS[label]
          const count = counts[label]
          return (
            <div key={label} className="rounded-xl bg-pane p-4">
              <Icon size={22} style={{ color }} aria-hidden />
              <p className="mt-2 text-4xl font-bold tabular-nums">{count?.total ?? 0}</p>
              <p className="text-slate">{plural}</p>
              <p className="mt-1 text-sm text-slate">{count ? `last ${ago(count.last_ts)}` : 'not seen'}</p>
            </div>
          )
        })}
      </div>
      {last && (
        <p className="mt-3 text-slate">
          Last activity: {LABELS[last.label].name.toLowerCase()} at {clock(last.start_ts)}, {ago(last.end_ts)}.
        </p>
      )}
    </section>
  )
}

function Player({ item, onClose }: { item: Appearance; onClose: () => void }) {
  const { name } = LABELS[item.label]
  return (
    <div role="dialog" aria-modal aria-label={`${name} clip`} onClick={onClose}
      className="fixed inset-0 z-20 grid place-items-center bg-night/85 p-4">
      <div className="w-full max-w-4xl" onClick={(e) => e.stopPropagation()}>
        <div className="mb-2 flex items-center justify-between">
          <p className="text-lg font-semibold">{name} at {clock(item.start_ts)}</p>
          <button onClick={onClose} className="flex items-center gap-1 rounded-lg px-3 py-2 hover:bg-ink/10">
            <X size={20} /> Close
          </button>
        </div>
        <video src={`/media/clips/${item.clip}`} controls autoPlay className="aspect-video w-full rounded-xl bg-black" />
      </div>
    </div>
  )
}

export function Timeline() {
  const summary = usePoll(getSummary, 10000)
  const events = usePoll(getEvents, 10000)
  const [open, setOpen] = useState<Appearance | null>(null)

  return (
    <div className="space-y-8">
      <Today summary={summary} />
      <section aria-labelledby="seen">
        <h2 id="seen" className="text-lg font-semibold">What the camera saw</h2>
        {events && events.length === 0 && (
          <p className="mt-3 rounded-xl border border-dashed border-line p-6 text-slate">
            Nothing yet. People and pets show up here with a short clip as soon as the camera spots them.
          </p>
        )}
        <ol className="mt-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {events?.map((item) => {
            const { name, color, Icon } = LABELS[item.label]
            const seconds = Math.max(1, Math.round(item.end_ts - item.start_ts))
            return (
              <li key={item.id}>
                <button
                  disabled={!item.clip}
                  onClick={() => setOpen(item)}
                  className="group block w-full overflow-hidden rounded-xl bg-pane text-left hover:ring-2 hover:ring-iris disabled:cursor-default"
                >
                  <div className="aspect-video bg-night">
                    {item.thumb && <img src={`/media/thumbs/${item.thumb}`} alt="" loading="lazy" className="size-full object-cover"
                      onError={(e) => { e.currentTarget.style.visibility = 'hidden' }} />}
                  </div>
                  <div className="flex items-center gap-2 px-3 py-2.5">
                    <Icon size={18} style={{ color }} aria-hidden />
                    <span className="font-medium">{name}</span>
                    <span className="ml-auto text-sm tabular-nums text-slate">{clock(item.start_ts)} · {seconds}s</span>
                  </div>
                </button>
              </li>
            )
          })}
        </ol>
      </section>
      {open && <Player item={open} onClose={() => setOpen(null)} />}
    </div>
  )
}
