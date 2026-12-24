import { useEffect, useRef, useState } from 'react'

export type VideoState = 'connecting' | 'playing' | 'failed'

function iceGathered(pc: RTCPeerConnection, timeoutMs = 2000) {
  if (pc.iceGatheringState === 'complete') return Promise.resolve()
  return new Promise<void>((done) => {
    const finish = () => {
      pc.removeEventListener('icegatheringstatechange', check)
      done()
    }
    const check = () => pc.iceGatheringState === 'complete' && finish()
    pc.addEventListener('icegatheringstatechange', check)
    setTimeout(finish, timeoutMs) // local candidates arrive almost at once
  })
}

/** Plays the camera over WebRTC and reconnects by itself when the link drops. */
export function useLiveVideo(enabled: boolean) {
  const videoRef = useRef<HTMLVideoElement>(null)
  const [state, setState] = useState<VideoState>('connecting')

  useEffect(() => {
    if (!enabled) return
    let stopped = false
    let pc: RTCPeerConnection | null = null
    let retry: ReturnType<typeof setTimeout> | undefined

    const scheduleRetry = () => {
      if (stopped) return
      setState('failed')
      pc?.close()
      retry = setTimeout(connect, 3000)
    }

    async function connect() {
      setState('connecting')
      pc = new RTCPeerConnection()
      pc.addTransceiver('video', { direction: 'recvonly' })
      pc.ontrack = (event) => {
        const video = videoRef.current
        if (video) video.srcObject = event.streams[0] ?? new MediaStream([event.track])
      }
      pc.onconnectionstatechange = () => {
        if (pc && ['failed', 'disconnected', 'closed'].includes(pc.connectionState)) scheduleRetry()
      }
      try {
        await pc.setLocalDescription(await pc.createOffer())
        await iceGathered(pc)
        const response = await fetch('/api/webrtc', {
          method: 'POST',
          headers: { 'Content-Type': 'application/sdp' },
          body: pc.localDescription!.sdp,
        })
        if (!response.ok) throw new Error(String(response.status))
        await pc.setRemoteDescription({ type: 'answer', sdp: await response.text() })
      } catch {
        scheduleRetry()
      }
    }

    void connect()
    return () => {
      stopped = true
      clearTimeout(retry)
      pc?.close()
    }
  }, [enabled])

  return { videoRef, state, setPlaying: () => setState('playing') }
}
