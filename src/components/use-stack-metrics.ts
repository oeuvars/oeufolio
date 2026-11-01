import { useEffect, useState } from 'react'

import type { StackMetrics } from '../types'

const clamp = (min: number, value: number, max: number) => Math.min(max, Math.max(min, value))

const fallback: StackMetrics = {
  width: 1440,
  height: 900,
  rem: 16,
  mobile: false,
  overlap: 16,
  band: 30.4,
  protrude: 33.6,
  strip: clamp(128, 172.8, 208),
  spine: clamp(104, 172.8, 192),
  contact: clamp(112, 129.6, 160),
  end: 51.2,
}

/** The size of the fixed layer the stack is laid in. An in-app browser on a phone can report a window shorter than
 * that layer (innerHeight short of the toolbar it draws over the page), which would leave the layer's foot bare. */
const viewport = () => {
  const probe = document.createElement('div')
  probe.style.cssText = 'position:fixed;inset:0;visibility:hidden;pointer-events:none'
  document.body.appendChild(probe)
  const { width, height } = probe.getBoundingClientRect()
  probe.remove()
  return { innerWidth: Math.max(width, window.innerWidth), innerHeight: Math.max(height, window.innerHeight) }
}

const measure = (): StackMetrics => {
  const rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16
  const { innerWidth, innerHeight } = viewport()
  const mobile = innerWidth < 768
  // On a phone the spine stands down the window's left edge, as on a wide screen, as wide as lets its post fill the
  // window's height with its cats whole beside it. A wide screen has room for it wider than its height alone gives.
  const spine = mobile ? 4 * rem : clamp(6.5 * rem, Math.max(0.17 * innerHeight, 0.12 * innerWidth), 12 * rem)
  // On a phone the stack is turned on its side (SiteShell), so it runs the window's height, and it is as deep as the
  // window is wide past the spine, under whose torn edge it runs a rem.
  const width = mobile ? innerHeight : innerWidth
  const height = mobile ? innerWidth - spine + rem : innerHeight

  return {
    width,
    height,
    rem,
    mobile,
    overlap: rem,
    band: (mobile ? 0.98 : 1.9) * rem,
    protrude: (mobile ? 1.05 : 2.1) * rem,
    strip: mobile ? 5.4 * rem : clamp(8 * rem, 0.12 * width, 13 * rem),
    spine,
    contact: clamp(7 * rem, 0.09 * width, 10 * rem),
    end: 3.2 * rem,
  }
}

/** Viewport-derived sheet geometry in pixels, so sheets can be positioned by spring animation. */
export const useStackMetrics = () => {
  const [metrics, setMetrics] = useState<StackMetrics>(fallback)
  const [ready, setReady] = useState(false)

  useEffect(() => {
    const update = () => setMetrics(measure())
    update()
    const frame = requestAnimationFrame(() => setReady(true))
    window.addEventListener('resize', update)
    // A phone's toolbar coming and going resizes the visual viewport, which not every browser reports as a resize.
    window.visualViewport?.addEventListener('resize', update)
    return () => {
      cancelAnimationFrame(frame)
      window.removeEventListener('resize', update)
      window.visualViewport?.removeEventListener('resize', update)
    }
  }, [])

  return { metrics, ready }
}
