import { createIsomorphicFn } from '@tanstack/react-start'
import { getRequest } from '@tanstack/react-start/server'

import type { Sky } from '../types'

/** Each scene and the hour of the visitor's day it starts at, in order. Before the first, it is still night. */
const SKIES: [number, Sky][] = [
  [5, 'dawn'],
  [7, 'morning'],
  [10, 'midday'],
  [14, 'afternoon'],
  [16.5, 'golden-hour'],
  [17.5, 'sunset'],
  [18.5, 'afterglow'],
  [19.5, 'dusk'],
  [21, 'night'],
]

/** The scene for the time of day it is now in timeZone, or in this runtime's own zone without one. */
const skyIn = (timeZone?: string): Sky => {
  const parts = new Intl.DateTimeFormat('en-GB', { timeZone, hour: 'numeric', minute: 'numeric', hourCycle: 'h23' }).formatToParts(new Date())
  const part = (type: string) => Number(parts.find((p) => p.type === type)?.value ?? 0)
  const hour = part('hour') + part('minute') / 60
  return SKIES.filter(([from]) => hour >= from).at(-1)?.[1] ?? 'night'
}

/**
 * The scene for the visitor's time of day. The server renders the page in the visitor's zone, which Cloudflare reads
 * off their address, so the right print is the one the page asks for and the loader waits on; the browser, which has
 * its own clock, only needs it when there was no server render.
 */
export const currentSky = createIsomorphicFn()
  .server(() => skyIn((getRequest() as Request & { cf?: { timezone?: string } }).cf?.timezone))
  .client(() => skyIn())
