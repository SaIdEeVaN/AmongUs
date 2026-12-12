import { useEffect, useState } from 'react'

// A tiny History-API router. The Python server answers every path with the app, so /register, /lobby ... are real URLs.
const listeners = new Set()

// /admin, /mod, /projector and /lab are separate apps in the same bundle: they need a real page load, not a client-side route.
const SEPARATE = /^\/(admin|mod|projector|lab)(\/|\?|$)/

export function navigate(to, { replace = false } = {}) {
  if (SEPARATE.test(to)) { window.location.assign(to); return }
  if (to === window.location.pathname + window.location.search) return
  window.history[replace ? 'replaceState' : 'pushState']({}, '', to)
  window.scrollTo(0, 0)
  listeners.forEach((fn) => fn())
}

export function useRoute() {
  const [, tick] = useState(0)
  useEffect(() => {
    const fn = () => tick((n) => n + 1)
    listeners.add(fn)
    window.addEventListener('popstate', fn)
    return () => { listeners.delete(fn); window.removeEventListener('popstate', fn) }
  }, [])
  return window.location.pathname.replace(/\/+$/, '') || '/'
}

export function Link({ to, children, className, onClick, ...rest }) {
  return (
    <a href={to} className={className} {...rest}
      onClick={(e) => { if (SEPARATE.test(to) || e.metaKey || e.ctrlKey || e.shiftKey || e.button) return; e.preventDefault(); onClick?.(e); navigate(to) }}>
      {children}
    </a>
  )
}
