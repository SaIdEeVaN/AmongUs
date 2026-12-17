import { useState } from 'react'
import { api, session, signOut, useSession } from './api.js'
import { Btn, Login } from './ui.jsx'

/** Staff sign-in shared by the moderator and admin consoles. */
export function StaffGate({ title, subtitle, roles, children }) {
  const who = useSession('staff')
  const [error, setError] = useState('')
  const out = () => signOut('staff')
  if (!who) {
    return (
      <Login kicker="Staff access" title={title} subtitle={subtitle} error={error}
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
    return (
      <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center gap-4 p-6">
        <h1 className="m-0 font-display text-2xl font-bold">Wrong console</h1>
        <p className="text-muted">You are signed in as <b>{who.username}</b> ({who.role}). This page is for {roles.join(' or ')}.</p>
        <Btn onClick={out}>Sign out</Btn>
      </main>
    )
  }
  return children(who, out)
}
