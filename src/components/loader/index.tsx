import script from './tetons.js?raw'

/**
 * The picture laid over the site while its pictures come in (tetons.js). Its script runs where it stands, at the top
 * of the body, before the bundle loads, and fills the empty box above it; React leaves the box's inside alone. The
 * loaders that came before it are kept in crows.js and sketch.js.
 */
/**
 * Lays the picture over the page again. The script runs once per document load, so a page put up in the browser after
 * one that had no pictures of its own (the résumé, a 404) needs it run here, before the new page is first painted.
 */
export const cover = () => {
  // Still over the page from the load, or from an earlier cover.
  if (document.getElementById('loader')?.hasChildNodes()) return
  new Function(script)()
}

export const Loader = () => (
  <>
    <div id="loader" suppressHydrationWarning dangerouslySetInnerHTML={{ __html: '' }} />
    <script dangerouslySetInnerHTML={{ __html: script }} />
  </>
)
