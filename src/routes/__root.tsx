import { HeadContent, Outlet, Scripts, createRootRoute, useRouterState } from '@tanstack/react-router'
import { useLayoutEffect, useRef } from 'react'

import { ErrorPage, InStack } from '../components/error-page'
import { Loader, cover } from '../components/loader'
import { NotFound } from '../components/not-found'
import { SiteShell } from '../components/site-shell'
import { pages, site } from '../content'
import { currentSky } from '../lib/sky'

import appCss from '../styles.css?url'

const RootLayout = () => {
  const { sky } = Route.useLoaderData()
  // A path that is not a page, a page that broke, and a page that is not one of the folders (the résumé) have no
  // strip to open, so each is shown on its own, outside the stack.
  const bare = useRouterState({
    select: (state) => state.matches.some((match) => match._notFound || match.status === 'error' || match.staticData.bare),
  })
  // Coming into the stack from a bare page mounts every picture of it at once, without a load to put the loader up.
  // A layout effect lays it over them before they are first painted.
  const wasBare = useRef(bare)
  useLayoutEffect(() => {
    if (wasBare.current && !bare) cover()
    wasBare.current = bare
  }, [bare])
  if (bare) return <Outlet />

  return (
    <InStack.Provider value>
      <SiteShell sky={sky}>
        <Outlet />
      </SiteShell>
    </InStack.Provider>
  )
}

const RootDocument = ({ children }: { children: React.ReactNode }) => {
  return (
    <html lang="en" className="bg-black">
      <head>
        <HeadContent />
      </head>
      <body>
        <Loader />
        {children}

        <Scripts />
      </body>
    </html>
  )
}

export const Route = createRootRoute({
  head: () => ({
    meta: [
      {
        charSet: 'utf-8',
      },
      {
        name: 'viewport',
        content: 'width=device-width, initial-scale=1',
      },
      // The phone's status bar and the browser's chrome round the page are black, as the desk at the window's top is.
      { name: 'theme-color', content: '#000000' },
      // What a page without a head of its own (the 404) is called. Every page sets its own.
      {
        title: site.name,
      },
      {
        name: 'description',
        content: pages.basics.description,
      },
      { name: 'author', content: site.name },
      { property: 'og:site_name', content: site.name },
      { property: 'og:locale', content: site.locale },
      { name: 'twitter:site', content: site.x },
      { name: 'twitter:creator', content: site.x },
    ],
    links: [
      {
        rel: 'icon',
        href: '/favicon.ico',
        sizes: 'any',
      },
      {
        rel: 'apple-touch-icon',
        href: '/apple-touch-icon.png',
      },
      {
        rel: 'manifest',
        href: '/site.webmanifest',
      },
      {
        rel: 'stylesheet',
        href: appCss,
      },
    ],
  }),
  // The scene is the one the page was first rendered in, kept for as long as the page is open.
  loader: () => ({ sky: currentSky() }),
  shouldReload: false,
  shellComponent: RootDocument,
  component: RootLayout,
  notFoundComponent: NotFound,
  errorComponent: ErrorPage,
})
