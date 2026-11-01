import { readFileSync } from 'node:fs'
import { defineConfig, minifySync } from 'vite'
import type { Plugin } from 'vite'

import { cloudflare } from '@cloudflare/vite-plugin'

import { tanstackStart } from '@tanstack/react-start/plugin/vite'

import viteReact from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// A `?raw` script is inlined into the page as written, comments and all, so a build minifies it first.
const minifiedRaw: Plugin = {
  name: 'minified-raw',
  apply: 'build',
  enforce: 'pre',
  load(id) {
    if (!id.endsWith('.js?raw')) return
    const file = id.slice(0, -'?raw'.length)
    const { code, errors } = minifySync(file, readFileSync(file, 'utf8'), { compress: true, mangle: { toplevel: true }, codegen: { removeWhitespace: true } })
    if (errors.length) this.error(errors[0]!.message)
    return `export default ${JSON.stringify(code)}`
  },
}

const config = defineConfig({
  resolve: { tsconfigPaths: true },
  plugins: [minifiedRaw, cloudflare({ viteEnvironment: { name: 'ssr' } }), tailwindcss(), tanstackStart({ router: { generatedRouteTree: 'route-tree.gen.ts' } }), viteReact()],
})

export default config
