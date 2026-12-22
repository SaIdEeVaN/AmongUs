import { useRef, useState } from 'react'
import { api, session, sessionEnded, signOut, useSession } from './api.js'
import { Btn, Login } from './ui.jsx'

/** act(path, message, body, after): one staff action. A second press while it runs, or just after it, is ignored: a double
    click must not record a penalty twice. Resolves to true when the server accepted it. */
export function useAct(toast, reload) {
  const locked = useRef(new Set())
  return async (path, ok, body, after) => {
    const key = [path, body?.event, body?.team].join()
    if (locked.current.has(key)) return false
    locked.current.add(key)
    try {
      const r = await api(path, { method: 'POST', body: body || {}, kind: 'staff' })
      toast(typeof ok === 'function' ? ok(r) : ok)
      reload()
      after?.(r)
      return true
    } catch (e) {
      toast(e.message, 'err')
      return false
    } finally {
      setTimeout(() => locked.current.delete(key), 800)
    }
  }
}

/** Staff sign-in shared by the moderator and admin consoles. */
export function StaffGate({ title, subtitle, roles, children }) {
  const who = useSession('staff')
  const [error, setError] = useState('')
  const out = () => signOut('staff')
  if (!who) {
    return (
      <Login kicker="Staff access" title={title} subtitle={sessionEnded('staff') ? 'Your session has ended. Sign in again.' : subtitle} error={error}
        fields={[['username', 'Username (mod1, admin, mc, judge1)', 'text'], ['password', 'Password', 'password']]}
        onSubmit={async (v) => {
          try {
            const r = await api('/api/staff/login', { method: 'POST', body: { username: v.username, password: v.password }, kind: 'staff' })
            session.set('staff', r)
          } catch (e) { setError(e.message) }
        }}>
        <a href="/" className="text-center text-sm font-bold text-cyan underline underline-offset-4">Back to the event</a>
      </Login>
    )
  }
  if (roles && !roles.includes(who.role)) {
    const home = who.role === 'moderator' ? '/mod' : '/admin'
    return (
      <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center p-5">
        <div className="hull hull-cyan flex flex-col gap-4 p-7 text-center">
          <div className="kicker">Staff access</div>
          <h1 className="title text-4xl"><span className="skew">Wrong console</span></h1>
          <p className="m-0 text-sm font-semibold text-muted">You are signed in as <b className="text-ink">{who.username}</b>. This page is for the {title.toLowerCase().replace('mc', 'MC')}.</p>
          <a href={home} className="btn btn-primary no-underline">Open your console</a>
          <Btn tone="ghost" onClick={out}>Sign out</Btn>
        </div>
      </main>
    )
  }
  return children(who, out)
}
