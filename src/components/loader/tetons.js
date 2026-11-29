// The loader, run inline at the top of the body so it is up before the bundle, the fonts or a single picture arrive.
// The Tetons at dusk, set in type, with "I hate being a loading screen its awesome" across them in green marker, as on
// the cover of "ye". A distant flock of the birds of PRS's fretboard inlays, in mother of pearl, can fly over them right
// to left in a loose V, as they fly up the neck; none do now (FLOCK.count). The type is set here, on whatever grid fits the
// screen at about three and a half pixels a character, from the photograph as studio/tetons/ascii.py worked it over
// (public/loader/tetons.webp: each point's colour, and the tone that picks its character) and the ridge it traced
// (public/loader/tetons.txt, with the birds). A hiss of noise lies over it all, and now and then the picture tears for
// a moment like a weak signal: a line or two of it slips sideways. Once everything is in, the camera pushes in on the
// writing and the picture softens and goes, while the site, a little closer behind it, settles back and sharpens. It is drawn on a canvas, one character to a cell. A classic script, not a module: no
// imports, nothing left on window.
;(() => {
  const root = document.getElementById('loader')
  if (!root) return

  const ART = '/loader/tetons.txt'
  const SHEET = '/loader/tetons.webp'
  const FONT = 'Menlo,"SF Mono",ui-monospace,Consolas,"DejaVu Sans Mono","Liberation Mono",monospace'
  // Menlo's width to its height, which the grids were set at.
  const ADVANCE = 0.602
  // The size of type, in pixels: a share of the screen's width, within bounds.
  const TYPE = { share: 1 / 400, least: 3.5, most: 5 }
  // A cell is a stroke of the ridge where between these shares of it are sky.
  const RIDGE = [0.15, 0.85]
  // How bright each cell's ground is, as a share of its colour; the character over it is in the full colour.
  const GROUND = 0.42
  // How much noise is added to each cell's tone, so like tones do not band.
  const DITHER = 0.04
  // The photograph, set as type: its shape, how much of the screen's height it fills at least, and about how far
  // down it the peaks stand, so the birds keep to the sky above them.
  const PHOTO = { width: 735, height: 359, fill: 0.7, peaks: 0.26 }
  // The sky's type: its mark, and now and then another.
  const SKY = ':'
  const SKY_ELSE = ".:'.-"
  const SKY_ODD = 0.07
  // The flock: how many birds, the nine of the PRS set in turn; how tall each is, in pixels on a screen 1440 wide;
  // how far apart they fly, in birds' widths and heights; where along its crossing it starts; how high, as a share of
  // the sky over the peaks; and how fast, in screen widths a second. None fly now; a count brings them back.
  const FLOCK = { count: 0, height: 30, apart: [1.7, 0.42], from: 0.45, high: 0.42, speed: 0.024 }
  // The writing over the mountains, as the cover's green marker is over them: its colour; how wide, as a share of the
  // screen's columns, on a wide screen and a narrow one; and where its middle lies, as a share of the screen's height.
  const WRITING = { ink: [140, 236, 112], wide: 0.32, narrow: 0.8, at: 0.42 }
  // How bright the pearl is at the flock's distance.
  const DISTANCE = 0.9
  // Mother of pearl: white with a sheen of pink, green and blue that drifts across each bird.
  const PEARL = [
    [238, 242, 244],
    [246, 226, 238],
    [226, 244, 234],
    [224, 234, 250],
  ]
  // The noise: a few tiles of speckle, one at a time at a random offset, swapped this often, in ms, at this opacity.
  const TILE = 128
  const TILES = 4
  const NOISE = 0.07
  const HISS = 50
  // The tears: the calm between them and how long each lasts, in ms; how often its bands are cut again while it does;
  // how many bands at most, how far they slip, in pixels, and the tints they take.
  const CALM = [5000, 11000]
  const TEAR = [60, 140]
  const CUT = [50, 80]
  const BANDS = 2
  const SLIP = 12
  const TINTS = ['rgba(255,255,255,.05)', 'rgba(0,0,0,.12)', 'rgba(255,48,128,.06)', 'rgba(0,255,236,.06)']
  // On the way out each bird's characters break down through these, a step every so often, over this long.
  const DECAY = '%+:. '
  const STEP = 45
  const SCATTER = 520
  // The way out, a push in on the writing, in ms and as parts of it: how far the picture is pushed in and how sharply
  // that gathers, how blurred it is at the end, when it fades (late and short, so the picture and the site are never
  // long half over each other), and the site's start, a little closer and soft, from which it settles once its share
  // of the way out begins.
  const DOLLY = { duration: 1200, push: 0.9, gather: 1.6, blur: 5, fade: [0.45, 0.85], site: { scale: 1.08, blur: 6, from: 0.35 } }
  // A page in by this is from the cache, and the paper is lifted straight off without the picture being shown.
  const QUICK = 250
  // The first time in a session the picture is shown at least this long, in ms.
  const LINGER = 3600
  // How long the bar takes to get most of the way when nothing is known of what is still to come, in ms.
  const PATIENCE = 9000
  // Past this the page is shown as it is, so a request that never ends cannot hold it shut.
  const GIVE_UP = 120000

  const random = (seed) => () => {
    seed = (seed + 0x6d2b79f5) | 0
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }

  /** What the loader was given: the night, the sky's colour, the ramp, the ridge, each bird's height in the PRS set,
   * the birds, each at the heights it was set at, by rows, and the writing, at the widths it was set at. */
  const read = (text) => {
    const lines = text.split('\n')
    const [night, sky, ramp] = lines
    const ridge = lines[3].split(' ').map(Number)
    const natural = lines[4].split(' ').map(Number)
    const birds = []
    for (let i = 5; /^\d+ \d+ \d+$/.test(lines[i] || ''); ) {
      const [bird, rows, cols] = lines[i].split(' ').map(Number)
      ;(birds[bird] ||= {})[rows] = { rows, cols, lines: lines.slice(i + 1, i + 1 + rows) }
      i += 1 + rows
    }
    const writing = []
    for (let i = lines.findIndex((line) => line.startsWith('w ')); /^w \d+ \d+$/.test(lines[i] || ''); ) {
      const [rows, cols] = lines[i].slice(2).split(' ').map(Number)
      writing.push({ rows, cols, lines: lines.slice(i + 1, i + 1 + rows) })
      i += 1 + rows
    }
    return { night, sky, ramp, ridge, natural, birds, writing }
  }

  /** The noise over the picture, and the moments it tears like a bad signal. */
  class Static {
    constructor(paper) {
      this.rand = random(19)
      const canvas = document.createElement('canvas')
      canvas.width = canvas.height = TILE
      const context = canvas.getContext('2d')
      this.tiles = []
      for (let t = 0; t < TILES; t++) {
        const image = context.createImageData(TILE, TILE)
        for (let i = 0; i < image.data.length; i += 4) {
          // Each speck light or dark, the further from grey the more it shows.
          const v = this.rand()
          image.data.fill(v > 0.5 ? 255 : 0, i, i + 3)
          image.data[i + 3] = Math.abs(v - 0.5) * 510
        }
        context.putImageData(image, 0, 0)
        this.tiles.push(`url(${canvas.toDataURL()})`)
      }
      this.noise = document.createElement('div')
      this.noise.className = 'ldr-noise'
      paper.appendChild(this.noise)
      this.bands = []
      this.peaks = [0, innerHeight]
      this.hissed = 0
      this.next = performance.now() + this.between(CALM)
      this.end = 0
      this.recut = 0
      this.hiss()
    }

    between([lo, hi]) {
      return lo + this.rand() * (hi - lo)
    }

    hiss() {
      this.noise.style.backgroundImage = this.tiles[Math.floor(this.rand() * TILES)]
      this.noise.style.backgroundPosition = `${Math.floor(this.rand() * TILE)}px ${Math.floor(this.rand() * TILE)}px`
    }

    /** Moves the noise on, and starts, recuts or ends a tear while `tearing`. */
    tick(now, tearing) {
      if (now - this.hissed >= HISS) {
        this.hissed = now
        this.hiss()
      }
      if (!tearing) {
        this.bands = []
        return
      }
      if (!this.end && now >= this.next) {
        this.end = now + this.between(TEAR)
        this.recut = now
      }
      if (!this.end) return
      if (now >= this.end) {
        this.end = 0
        this.next = now + this.between(CALM)
        this.bands = []
      } else if (now >= this.recut) {
        this.recut = now + this.between(CUT)
        this.cut()
      }
    }

    /** Cuts a fresh set of bands: mostly thin lines and a few deeper strips, each slipped sideways and tinted. Most
     * cross the peaks, where a slip shows. */
    cut() {
      const count = 1 + Math.floor(this.rand() * BANDS)
      const [high, low] = this.peaks
      this.bands = []
      for (let i = 0; i < count; i++) {
        const top = this.rand() < 0.65 ? high + this.rand() * (low - high) : this.rand() * innerHeight
        const height = this.rand() < 0.7 ? 1 + this.rand() * 2 : 4 + this.rand() ** 2 * 14
        const shift = Math.round((this.rand() - 0.5) * 2 * SLIP)
        this.bands.push({ top, height, shift, tint: TINTS[Math.floor(this.rand() * TINTS.length)] })
      }
    }
  }

  /** The picture: the mountains set in type on a canvas, and the birds flying over them. */
  class Picture {
    constructor(paper, art, sheet) {
      this.art = art
      this.sheet = sheet
      this.canvas = document.createElement('canvas')
      paper.insertBefore(this.canvas, paper.firstChild)
      this.context = this.canvas.getContext('2d')
      this.base = document.createElement('canvas')
      this.born = performance.now()
      this.lay()
    }

    /** The photograph's colour or tone, `half` 0 or 1, read over a grid of `cols` by `rows` cells, the photograph
     * lying at `left`, `top`, `wide` by `tall` in cells: the browser averages each cell's points as it scales. */
    read(half, cols, rows, left, top, wide, tall) {
      const canvas = document.createElement('canvas')
      canvas.width = cols
      canvas.height = rows
      const context = canvas.getContext('2d', { willReadFrequently: true })
      context.imageSmoothingQuality = 'high'
      const sw = this.sheet.naturalWidth
      const sh = this.sheet.naturalHeight / 2
      context.drawImage(this.sheet, 0, half * sh, sw, sh, left, top, wide, tall)
      return context.getImageData(0, 0, cols, rows).data
    }

    /** Sets the mountains on the screen as it is now. */
    lay() {
      const w = innerWidth
      const h = innerHeight
      const dpr = Math.min(devicePixelRatio || 1, 2)
      const size = Math.min(TYPE.most, Math.max(TYPE.least, w * TYPE.share))
      const cell = size * ADVANCE
      const cols = Math.ceil(w / cell)
      const rows = Math.ceil(h / size)
      Object.assign(this, { w, h, dpr, size, cell, cols, rows })
      // The photograph along the foot of the screen, as wide as it and at least so tall, in cells.
      const wide = Math.max(w, ((h * PHOTO.fill) / PHOTO.height) * PHOTO.width)
      const tall = (wide * PHOTO.height) / PHOTO.width
      const pw = wide / cell
      const ph = tall / size
      const left = (cols - pw) / 2
      const top = rows - ph
      this.peaks = [h - tall * 0.8, h - tall * 0.45]
      this.sky = h - tall * (1 - PHOTO.peaks)

      const paint = this.read(0, cols, rows, left, top, pw, ph)
      const tone = this.read(1, cols, rows, left, top, pw, ph)
      const { ramp, ridge, night, sky } = this.art
      const rand = random(23)
      const ridgeAt = (x) => ridge[Math.min(ridge.length - 1, Math.max(0, Math.round(x)))]
      // Each cell's character, and its colour as the photograph has it; the type is drawn in white, then the
      // colours laid into it.
      const chars = new Array(cols * rows)
      const colours = new ImageData(cols, rows)
      const skyRgb = [1, 3, 5].map((i) => parseInt(sky.slice(i, i + 2), 16))
      for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
          const i = r * cols + c
          // Where the cell lies in the photograph, in its points, and how much of it is sky.
          const x = ((c + 0.5 - left) / pw) * PHOTO.width
          const y0 = ((r - top) / ph) * PHOTO.height
          const y1 = ((r + 1 - top) / ph) * PHOTO.height
          const edge = ridgeAt(x)
          const share = Math.min(1, Math.max(0, (edge - y0) / (y1 - y0)))
          let char
          let rgb = [paint[i * 4], paint[i * 4 + 1], paint[i * 4 + 2]]
          if (share >= RIDGE[1]) {
            char = rand() < SKY_ODD ? SKY_ELSE[Math.floor(rand() * SKY_ELSE.length)] : SKY
            rgb = skyRgb
          } else if (share > RIDGE[0]) {
            // The ridge, in a stroke the way it runs here; in the photograph's points, y runs down.
            const run = (ridgeAt(x + 3) - ridgeAt(x - 3)) / 6
            char = Math.abs(run) > 2.5 ? '|' : run < -0.35 ? '/' : run > 0.35 ? '\\' : '_'
          } else {
            const t = Math.min(0.999, Math.max(0, tone[i * 4] / 255 + (rand() - 0.5) * 2 * DITHER))
            char = ramp[Math.floor(t * ramp.length)]
          }
          chars[i] = char
          colours.data.set([...rgb, 255], i * 4)
        }
      }
      // The writing, laid over the mountains in place of their type, with a cell of bare ground round each stroke.
      const fit = (w < 700 ? WRITING.narrow : WRITING.wide) * cols
      const words = this.art.writing.reduce((best, set) => (Math.abs(set.cols - fit) < Math.abs(best.cols - fit) ? set : best))
      const wl = Math.round((cols - words.cols) / 2)
      const wt = Math.round(rows * WRITING.at - words.rows / 2)
      const inked = colours.data.slice()
      // The cells the writing takes, strokes and bare ground, which the birds pass behind.
      this.writing = new Uint8Array(cols * rows)
      const written = (r, c) => (words.lines[r - wt] || '')[c - wl] > ' '
      for (let r = Math.max(0, wt - 1); r < Math.min(rows, wt + words.rows + 1); r++) {
        for (let c = Math.max(0, wl - 1); c < Math.min(cols, wl + words.cols + 1); c++) {
          const i = r * cols + c
          if (written(r, c)) {
            chars[i] = words.lines[r - wt][c - wl]
            inked.set(WRITING.ink, i * 4)
            this.writing[i] = 1
          } else if (written(r - 1, c) || written(r + 1, c) || written(r, c - 1) || written(r, c + 1)) {
            chars[i] = ' '
            this.writing[i] = 1
          }
        }
      }
      this.chars = chars

      for (const canvas of [this.canvas, this.base]) {
        canvas.width = Math.round(w * dpr)
        canvas.height = Math.round(h * dpr)
      }
      this.canvas.style.width = `${w}px`
      this.canvas.style.height = `${h}px`
      const base = this.base.getContext('2d')
      base.setTransform(dpr, 0, 0, dpr, 0, 0)
      this.font = `${size}px ${FONT}`
      base.font = this.font
      const metrics = base.measureText('M')
      const ascent = metrics.fontBoundingBoxAscent ?? size * 0.928
      const descent = metrics.fontBoundingBoxDescent ?? size * 0.236
      // Where CSS would put the baseline at a line height of one, as the birds were set.
      this.baseline = (size - (ascent + descent)) / 2 + ascent
      const tint = document.createElement('canvas')
      tint.width = cols
      tint.height = rows
      tint.getContext('2d').putImageData(new ImageData(inked, cols, rows), 0, 0)
      const ground = document.createElement('canvas')
      ground.width = cols
      ground.height = rows
      ground.getContext('2d').putImageData(colours, 0, 0)
      // The ink: each character in white, then its cell's colour laid into it.
      const ink = document.createElement('canvas')
      ink.width = this.base.width
      ink.height = this.base.height
      const type = ink.getContext('2d')
      type.setTransform(dpr, 0, 0, dpr, 0, 0)
      type.font = this.font
      type.fillStyle = '#fff'
      for (let i = 0; i < chars.length; i++) {
        if (chars[i] !== ' ') type.fillText(chars[i], (i % cols) * cell, Math.floor(i / cols) * size + this.baseline)
      }
      type.globalCompositeOperation = 'source-in'
      type.imageSmoothingEnabled = false
      type.drawImage(tint, 0, 0, cols * cell, rows * size)
      // The ground: each cell its own colour, dimmed, so ground and ink together read as the photograph does.
      base.fillStyle = night
      base.fillRect(0, 0, w, h)
      base.imageSmoothingEnabled = false
      base.globalAlpha = GROUND
      base.drawImage(ground, 0, 0, cols * cell, rows * size)
      base.globalAlpha = 1
      base.drawImage(ink, 0, 0, w, h)
      this.context.setTransform(dpr, 0, 0, dpr, 0, 0)
      this.flock = []
      if (!FLOCK.count) return

      // The flock: each bird in proportion to the others as the PRS set has them, at the height it was set nearest
      // that, in a loose V behind the leader, its arms trailing up and down and back, every place a little off true.
      const want = (FLOCK.height * Math.min(1.3, Math.max(0.55, w / 1440))) / size
      const nearest = (sizes, n) => sizes[Object.keys(sizes).map(Number).reduce((best, k) => (Math.abs(k - n) < Math.abs(best - n) ? k : best))]
      const { natural, birds } = this.art
      const middle = natural.slice().sort((a, b) => a - b)[natural.length >> 1]
      const flock = random(31)
      const shapes = Array.from({ length: FLOCK.count }, (_, i) => {
        const b = i % birds.length
        return nearest(birds[b], ((want * natural[b]) / middle) * (0.92 + flock() * 0.16))
      })
      // A bird's room in the V, from the birds as they were set.
      const unit = [(shapes.reduce((sum, shape) => sum + shape.cols, 0) / shapes.length) * cell, (shapes.reduce((sum, shape) => sum + shape.rows, 0) / shapes.length) * size]
      this.flock = shapes.map((shape, i) => {
        const rank = Math.ceil(i / 2)
        const side = i % 2 ? -1 : 1
        return {
          id: i,
          shape,
          x: rank * unit[0] * FLOCK.apart[0] * (0.85 + flock() * 0.3),
          y: side * rank * unit[1] * FLOCK.apart[1] * (0.8 + flock() * 0.4),
          phase: flock() * Math.PI * 2,
        }
      })
      const reach = Math.max(...this.flock.map((bird) => bird.x)) + unit[0]
      this.flock.width = reach
      this.flock.top = Math.max(-Math.min(...this.flock.map((bird) => bird.y)) + size, FLOCK.high * this.sky)
    }

    /** Where a bird of the flock is `t` seconds in, in cells: the flock across the screen, right to left, as the
     * birds face, and round again, each bird drifting a little about its place in it. */
    place(bird, t) {
      const span = this.w + this.flock.width
      const lead = this.w - ((FLOCK.from * span + FLOCK.speed * this.w * t) % span)
      const x = lead + bird.x + Math.sin(t * 0.9 + bird.phase) * this.cell * 1.5
      const y = this.flock.top + bird.y + Math.sin(t * 1.3 + bird.phase * 1.7) * this.size * 0.9
      return [Math.round(x / this.cell), Math.round(y / this.size)]
    }

    /** Draws the picture at `now`: the mountains, any tear through them, and the birds over them. On the way out,
     * `gone` says how far each of a bird's characters has broken down. */
    draw(now, bands, gone) {
      const { context, base, w, h, dpr, cell, size } = this
      context.drawImage(base, 0, 0, w, h)
      for (const { top, height, shift, tint } of bands) {
        context.drawImage(base, 0, top * dpr, base.width, height * dpr, shift, top, w, height)
        context.fillStyle = tint
        context.fillRect(0, top, w, height)
      }
      const t = Math.max(0, now - this.born) / 1000
      context.font = this.font
      for (const bird of this.flock) {
        const [c0, r0] = this.place(bird, t)
        const { lines } = bird.shape
        for (let r = 0; r < lines.length; r++) {
          const line = lines[r]
          for (let c = 0; c < line.length; c++) {
            let char = line[c]
            if (char === ' ') continue
            const x = (c0 + c) * cell
            if (x < -cell || x > w) continue
            if (this.writing[(r0 + r) * this.cols + c0 + c] && c0 + c >= 0 && c0 + c < this.cols) continue
            if (gone) {
              const step = gone(bird, r, c)
              if (step >= DECAY.length - 1) continue
              if (step >= 0) char = DECAY[step]
            }
            const y = (r0 + r) * size
            // The bird is cut out of what lies behind it, and laid in pearl that shimmers as it goes.
            context.fillStyle = this.art.night
            context.fillRect(x, y, cell, size)
            const wave = (c * 0.35 + r * 0.6 + t * 1.6 + bird.phase) % PEARL.length
            const a = PEARL[Math.floor(wave)]
            const b = PEARL[(Math.floor(wave) + 1) % PEARL.length]
            const f = wave % 1
            const k = DISTANCE
            context.fillStyle = `rgb(${(a[0] + (b[0] - a[0]) * f) * k},${(a[1] + (b[1] - a[1]) * f) * k},${(a[2] + (b[2] - a[2]) * f) * k})`
            context.fillText(char, x, y + this.baseline)
          }
        }
      }
    }
  }

  /** The pictures the page has asked for and how many of them are in, by URL. */
  class Arrivals {
    constructor() {
      this.seen = new Set()
      this.done = new Set()
      this.lastDone = 0
      this.loaded = document.readyState === 'complete'
      this.loadedAt = this.loaded ? performance.now() : 0
      addEventListener('load', () => {
        this.loaded = true
        this.loadedAt = performance.now()
      })
    }

    static picture = /\.(avif|webp|png|jpe?g|gif|svg)(\?|#|$)/i

    /** The share of what the markup has asked for so far that has come in. */
    take() {
      for (const img of document.images) if (img.currentSrc || img.src) this.seen.add(new URL(img.currentSrc || img.src, location.href).href)
      for (const node of document.querySelectorAll('[style*="url("]')) {
        for (const [, src] of node.getAttribute('style').matchAll(/url\(["']?([^"')]+)["']?\)/g)) {
          if (!src.startsWith('data:')) this.seen.add(new URL(src, location.href).href)
        }
      }
      for (const entry of performance.getEntriesByType('resource')) {
        if (!Arrivals.picture.test(entry.name) || this.done.has(entry.name)) continue
        this.done.add(entry.name)
        this.seen.add(entry.name)
        this.lastDone = Math.max(this.lastDone, entry.responseEnd)
      }
      return this.seen.size ? this.done.size / this.seen.size : 0
    }

    /** Whether everything the page asked for is in, and nothing has come in for a moment, so nothing more is coming. */
    settled(now) {
      if (!this.loaded || now - this.loadedAt < 200 || now - this.lastDone < 300) return false
      for (const img of document.images) if (!img.complete) return false
      return true
    }
  }

  /** The overlay: the picture over the page while it loads. */
  class Loader {
    constructor() {
      this.still = matchMedia('(prefers-reduced-motion: reduce)').matches
      this.started = performance.now()
      this.arrivals = new Arrivals()
      // With ?loader in the address the picture stays up, to be looked at.
      this.kept = new URLSearchParams(location.search).has('loader')
      // The picture is shown for a while once a session; after that the paper only waits for the page.
      try {
        this.seen = sessionStorage.getItem('loader') === 'played'
      } catch {
        this.seen = false
      }

      const style = document.createElement('style')
      style.textContent = `
html:has(#loader>.ldr-paper){overflow:hidden}
#loader{position:fixed;inset:0;z-index:2147483647}
#loader .ldr-paper{position:absolute;inset:0;overflow:hidden;background:#04080e}
#loader canvas{position:absolute;left:0;top:0;opacity:0;animation:ldr-in .3s ease-out forwards}
#loader .ldr-noise{position:absolute;inset:0;background-size:${TILE}px;image-rendering:pixelated;opacity:0;animation:ldr-noise .3s ${QUICK}ms ease-out forwards}
@keyframes ldr-in{to{opacity:1}}
@keyframes ldr-noise{to{opacity:${NOISE}}}`
      document.head.appendChild(style)
      this.style = style

      root.setAttribute('role', 'progressbar')
      root.setAttribute('aria-label', 'Loading')
      this.paper = document.createElement('div')
      this.paper.className = 'ldr-paper'
      this.paper.setAttribute('aria-hidden', 'true')
      root.appendChild(this.paper)
      this.static = new Static(this.paper)
      this.relay = () => {
        if (!this.picture) return
        this.picture.lay()
        this.static.peaks = this.picture.peaks
        this.picture.draw(performance.now(), [])
      }
      addEventListener('resize', this.relay)

      // The picture comes as files of its own, so the page's markup stays light; until they are in, the night it is
      // set on is shown.
      const sheet = new Image()
      sheet.fetchPriority = 'high'
      sheet.src = SHEET
      Promise.all([
        fetch(ART, { priority: 'high' }).then((reply) => (reply.ok ? reply.text() : Promise.reject(reply.status))),
        sheet.decode(),
      ])
        .then(([text]) => {
          if (this.left) return
          this.picture = new Picture(this.paper, read(text), sheet)
          this.paper.style.background = this.picture.art.night
          this.static.peaks = this.picture.peaks
          this.shownAt = performance.now()
          this.picture.draw(this.shownAt, [])
        })
        .catch(() => {})

      this.lastTake = -Infinity
      this.frame = requestAnimationFrame((now) => this.tick(now))
    }

    tick(now) {
      const age = now - this.started
      if (now - this.lastTake > 200) {
        this.lastTake = now
        const share = this.arrivals.take()
        const patience = 1 - Math.exp(-Math.max(0, age) / PATIENCE)
        root.setAttribute('aria-valuenow', String(Math.round(Math.min(1, Math.max(patience, share * 0.6)) * 100)))
        if (!this.kept && (this.arrivals.settled(now) || age > GIVE_UP)) {
          // In before the picture was shown, shown already this session, or never come: the paper is just lifted.
          if (age < QUICK || this.seen || this.still || !this.picture) return this.leave(false)
          // Otherwise it stays a while before it goes.
          if (now - this.shownAt >= LINGER) return this.leave(true)
        }
      }
      if (!this.still && this.picture) {
        this.static.tick(now, true)
        this.picture.draw(now, this.static.bands)
      }
      this.frame = requestAnimationFrame((next) => this.tick(next))
    }

    /** Takes the paper away: pushed in on and let go of if `pushed`, or lifted plainly. */
    leave(pushed) {
      this.left = true
      cancelAnimationFrame(this.frame)
      removeEventListener('resize', this.relay)
      // The page under the paper, which settles back from a little closer as the picture goes.
      const site = [...document.body.children].filter((node) => node !== root && node.tagName !== 'SCRIPT')
      const settle = (scale, blur) => {
        for (const node of site) {
          node.style.transform = scale === 1 ? '' : `scale(${scale})`
          node.style.filter = blur > 0.01 ? `blur(${blur.toFixed(2)}px)` : ''
        }
      }
      const done = () => {
        cancelAnimationFrame(this.frame)
        settle(1, 0)
        for (const node of site) node.style.transformOrigin = ''
        root.replaceChildren()
        root.removeAttribute('role')
        root.removeAttribute('aria-label')
        root.removeAttribute('aria-valuenow')
        this.style.remove()
      }
      if (!pushed) {
        this.paper.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 260, easing: 'ease-in', fill: 'forwards' })
        return setTimeout(done, 280)
      }
      try {
        sessionStorage.setItem('loader', 'played')
      } catch {}
      root.style.pointerEvents = 'none'
      // The picture and the page are both moved about the writing's middle, so the push is in on it.
      const canvas = this.picture.canvas
      canvas.style.animation = 'none'
      canvas.style.opacity = '1'
      canvas.style.transformOrigin = `50% ${WRITING.at * 100}%`
      const focus = `${innerWidth / 2}px ${innerHeight * WRITING.at + scrollY}px`
      for (const node of site) node.style.transformOrigin = focus
      // The paper's night goes, so the page shows wherever the picture has faded.
      this.paper.style.background = 'transparent'
      const noise = this.static.noise
      noise.style.animation = 'none'
      // Each bird's characters break down at a moment of their own while the birds fly on.
      const rand = random(3)
      const moments = new Map()
      let age = 0
      const gone = (bird, r, c) => {
        const key = `${bird.id}:${r}:${c}`
        if (!moments.has(key)) moments.set(key, rand() * SCATTER)
        return Math.floor((age - moments.get(key)) / STEP)
      }
      const part = (u, [from, to]) => Math.min(1, Math.max(0, (u - from) / (to - from)))
      const start = performance.now()
      const frame = (now) => {
        age = Math.max(0, now - start)
        const u = Math.min(1, age / DOLLY.duration)
        const push = u ** DOLLY.gather
        canvas.style.transform = `scale(${1 + DOLLY.push * push})`
        canvas.style.filter = `blur(${(DOLLY.blur * u * u).toFixed(2)}px)`
        const f = part(u, DOLLY.fade)
        canvas.style.opacity = String(1 - f * f * (3 - 2 * f))
        noise.style.opacity = String(NOISE * (1 - u))
        const s = 1 - (1 - part(u, [DOLLY.site.from, 1])) ** 3
        settle(DOLLY.site.scale - (DOLLY.site.scale - 1) * s, DOLLY.site.blur * (1 - s))
        this.static.tick(now, false)
        this.picture.draw(now, [], gone)
        if (u < 1) this.frame = requestAnimationFrame(frame)
        else done()
      }
      settle(DOLLY.site.scale, DOLLY.site.blur)
      this.frame = requestAnimationFrame(frame)
    }
  }

  new Loader()
})()
