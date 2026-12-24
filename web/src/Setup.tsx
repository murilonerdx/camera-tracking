import Check from 'lucide-react/icons/check'
import type { ReactNode } from 'react'
import type { Status } from './api'
import { LoginForm } from './LoginForm'

function Step({ number, title, done, current, children }: {
  number: number; title: string; done: boolean; current: boolean; children: ReactNode
}) {
  return (
    <li className="grid grid-cols-[3rem_1fr] gap-4" aria-current={current ? 'step' : undefined}>
      <span
        className={`grid size-12 place-items-center rounded-full text-xl font-bold ${
          done ? 'bg-iris/20 text-iris' : current ? 'bg-iris text-night' : 'border-2 border-line text-slate'
        }`}
      >
        {done ? <Check aria-label="Done" /> : number}
      </span>
      <div className="pb-10 pt-2">
        <h2 className="text-2xl font-semibold">{title}</h2>
        {(current || done) && <div className="mt-3 max-w-[62ch] space-y-4 leading-relaxed">{children}</div>}
      </div>
    </li>
  )
}

export function Setup({ status, onScan, onSaved }: { status: Status; onScan: () => void; onSaved: () => void }) {
  const found = status.state !== 'offline'
  const enabled = found && status.state !== 'local_access_disabled'
  return (
    <main className="mx-auto max-w-3xl px-5 py-10">
      <h1 className="mb-10 text-4xl font-bold sm:text-5xl">Connect your camera</h1>
      <ol>
        <Step number={1} title="Find the camera" done={found} current={!found}>
          {found ? (
            <p>Found at {status.host}.</p>
          ) : (
            <>
              <p>Keep the camera powered on and on the same Wi-Fi as this computer. The search takes about 15 seconds.</p>
              <button
                onClick={onScan}
                disabled={status.scanning}
                className="rounded-lg bg-iris px-5 py-3 font-semibold text-night disabled:opacity-60"
              >
                {status.scanning ? 'Searching…' : 'Search again'}
              </button>
            </>
          )}
        </Step>
        <Step number={2} title="Turn on NVR connection in the Yoosee app" done={enabled} current={found && !enabled}>
          {enabled ? (
            <p>On. The camera accepts connections from this computer.</p>
          ) : (
            <>
              <p>The camera ships with computer access turned off. On your phone:</p>
              <ol className="list-decimal space-y-2 pl-6 marker:font-semibold">
                <li>Open the Yoosee app and tap your camera.</li>
                <li>Tap the gear to open its settings.</li>
                <li>Open “NVR connection” (“Conexão NVR”) and turn it on.</li>
                <li>Under “Change password”, set a new password used only here.</li>
              </ol>
              <p>This page notices on its own once it is on. Menu names vary a little between app versions.</p>
              <p>If the option is missing, this model may not allow computer access.</p>
            </>
          )}
        </Step>
        <Step number={3} title="Enter user and password" done={false} current={enabled}>
          <p>Use the NVR connection password, not your Yoosee account password. The user is usually admin.</p>
          <LoginForm onSaved={onSaved} />
        </Step>
      </ol>
    </main>
  )
}
