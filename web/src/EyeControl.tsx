import ChevronDown from 'lucide-react/icons/chevron-down'
import ChevronLeft from 'lucide-react/icons/chevron-left'
import ChevronRight from 'lucide-react/icons/chevron-right'
import ChevronUp from 'lucide-react/icons/chevron-up'
import { useCallback, useEffect, useRef, useState } from 'react'
import { type Direction, move } from './api'

const KEYS: Record<string, Direction> = {
  ArrowUp: 'up',
  ArrowDown: 'down',
  ArrowLeft: 'left',
  ArrowRight: 'right',
}
const PADS = [
  { direction: 'up', label: 'Mover para cima', Icon: ChevronUp, place: 'left-1/2 top-1 -translate-x-1/2' },
  { direction: 'down', label: 'Mover para baixo', Icon: ChevronDown, place: 'bottom-1 left-1/2 -translate-x-1/2' },
  { direction: 'left', label: 'Mover para a esquerda', Icon: ChevronLeft, place: 'left-1 top-1/2 -translate-y-1/2' },
  { direction: 'right', label: 'Mover para a direita', Icon: ChevronRight, place: 'right-1 top-1/2 -translate-y-1/2' },
] as const
const GAZE: Record<Direction, string> = {
  up: 'translate(0,-22px)',
  down: 'translate(0,22px)',
  left: 'translate(-30px,0)',
  right: 'translate(30px,0)',
}

/** A cat's eye: the pupil looks where the camera is being sent. */
export function EyeControl() {
  const [gaze, setGaze] = useState<Direction | null>(null)
  const [failed, setFailed] = useState(false)
  const held = useRef<Direction | null>(null)
  const running = useRef(false)

  const start = useCallback(async (direction: Direction) => {
    held.current = direction
    setGaze(direction)
    if (running.current) return
    running.current = true
    // The camera moves one small step per command and each takes ~0.3 s,
    // so keep a few commands in flight while a direction is held.
    const worker = async () => {
      while (held.current) {
        try {
          await move(held.current)
          setFailed(false)
        } catch {
          setFailed(true)
          held.current = null
          setGaze(null)
        }
      }
    }
    await Promise.all([worker(), worker(), worker()])
    running.current = false
  }, [])

  const stop = useCallback(() => {
    held.current = null
    setGaze(null)
  }, [])

  useEffect(() => {
    const down = (event: KeyboardEvent) => {
      const typing = (event.target as HTMLElement).closest('input, textarea, select')
      if (typing || event.repeat || !KEYS[event.key]) return
      event.preventDefault()
      void start(KEYS[event.key])
    }
    const up = (event: KeyboardEvent) => {
      if (KEYS[event.key]) stop()
    }
    window.addEventListener('keydown', down)
    window.addEventListener('keyup', up)
    window.addEventListener('pointerup', stop)
    window.addEventListener('blur', stop)
    return () => {
      window.removeEventListener('keydown', down)
      window.removeEventListener('keyup', up)
      window.removeEventListener('pointerup', stop)
      window.removeEventListener('blur', stop)
      stop()
    }
  }, [start, stop])

  return (
    <div>
      <div className="relative mx-auto size-60 rounded-full bg-iris">
        <div
          aria-hidden
          className="absolute left-1/2 top-1/2 -ml-5 -mt-15 h-30 w-10 rounded-[50%] bg-ink transition-transform duration-150"
          style={{ transform: gaze ? GAZE[gaze] : undefined }}
        />
        {PADS.map(({ direction, label, Icon, place }) => (
          <button
            key={direction}
            aria-label={label}
            className={`absolute ${place} grid size-14 touch-none place-items-center rounded-full text-ink hover:bg-ink/10 active:bg-ink/20`}
            onPointerDown={() => void start(direction)}
            onClick={(event) => {
              if (event.detail !== 0) return // pointer presses are handled above
              void start(direction)
              setTimeout(stop, 100)
            }}
          >
            <Icon size={32} />
          </button>
        ))}
      </div>
      <p role="status" className={`mt-5 text-center ${failed ? 'text-alarm' : 'text-slate'}`}>
        {failed ? 'A câmera recusou o movimento. Tente de novo.' : 'Segure uma direção ou use as setas do teclado.'}
      </p>
    </div>
  )
}
