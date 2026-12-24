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
          done ? 'bg-ink text-white' : current ? 'bg-iris' : 'border-2 border-slate/40 text-slate'
        }`}
      >
        {done ? <Check aria-label="Concluído" /> : number}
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
      <h1 className="mb-10 text-4xl font-bold sm:text-5xl">Vamos conectar sua câmera</h1>
      <ol>
        <Step number={1} title="Encontrar a câmera" done={found} current={!found}>
          {found ? (
            <p>Encontrada em {status.host}.</p>
          ) : (
            <>
              <p>Deixe a câmera ligada e no mesmo Wi-Fi deste computador. A busca leva cerca de 15 segundos.</p>
              <button
                onClick={onScan}
                disabled={status.scanning}
                className="rounded-lg bg-ink px-5 py-3 font-semibold text-white disabled:opacity-60"
              >
                {status.scanning ? 'Procurando…' : 'Procurar de novo'}
              </button>
            </>
          )}
        </Step>
        <Step number={2} title="Ativar a Conexão NVR no app Yoosee" done={enabled} current={found && !enabled}>
          {enabled ? (
            <p>Ativada. A câmera aceita conexões deste computador.</p>
          ) : (
            <>
              <p>A câmera vem com o acesso pelo computador desligado. No celular:</p>
              <ol className="list-decimal space-y-2 pl-6 marker:font-semibold">
                <li>Abra o app Yoosee e toque na sua câmera.</li>
                <li>Toque na engrenagem para abrir as configurações.</li>
                <li>Entre em “Conexão NVR” e ative a opção.</li>
                <li>Em “Alterar senha”, defina uma senha nova, usada só aqui.</li>
              </ol>
              <p>Esta página percebe sozinha quando você ativar. Os nomes podem mudar um pouco conforme a versão do app.</p>
              <p>Se a opção não existir, esse modelo pode não permitir acesso pelo computador.</p>
            </>
          )}
        </Step>
        <Step number={3} title="Informar usuário e senha" done={false} current={enabled}>
          <p>Use a senha da Conexão NVR, não a da sua conta Yoosee. O usuário normalmente é admin.</p>
          <LoginForm onSaved={onSaved} />
        </Step>
      </ol>
    </main>
  )
}
