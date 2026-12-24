import Cat from 'lucide-react/icons/cat'
import Dog from 'lucide-react/icons/dog'
import User from 'lucide-react/icons/user'
import type { Label } from './api'

export const LABELS: Record<Label, { name: string; plural: string; color: string; Icon: typeof Cat }> = {
  person: { name: 'Person', plural: 'People', color: 'var(--color-person)', Icon: User },
  cat: { name: 'Cat', plural: 'Cats', color: 'var(--color-cat)', Icon: Cat },
  dog: { name: 'Dog', plural: 'Dogs', color: 'var(--color-dog)', Icon: Dog },
}

export function clock(ts: number) {
  return new Date(ts * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

export function ago(ts: number) {
  const s = Math.max(0, Date.now() / 1000 - ts)
  if (s < 60) return 'just now'
  if (s < 3600) return `${Math.round(s / 60)} min ago`
  if (s < 86400) return `${Math.round(s / 3600)} h ago`
  return new Date(ts * 1000).toLocaleDateString([], { day: 'numeric', month: 'short' })
}
