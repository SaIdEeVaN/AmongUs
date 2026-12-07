import { useState } from 'react'
import { api, session } from './api.js'
import { Btn, Login } from './ui.jsx'

/** Staff sign-in shared by the moderator and admin consoles. */
export function StaffGate({ title, subtitle, roles, children }) {
  const [who, setWho] = useState(session.get('staff'))
  const [error, setError] = useState('')
  if (!who) {
    return (
      <Login title={title} subtitle={subtitle} error={error}
        fields={[['username', 'Username (mod1, admin, mc, judge1)', 'text'], ['password', 'Password', 'password']]}
        onSubmit={async (v) => {
          try {
            const r = await api('/api/staff/login', { method: 'POST', body: { username: v.username, password: v.password }, kind: 'staff' })
            session.set('staff', r); setWho(r)
          } catch (e) { setError(e.message) }
        }} />
    )
  }
  if (roles && !roles.includes(who.role)) {
    return (
      <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center gap-4 p-6">
        <h1 className="m-0 font-display text-2xl font-bold">Wrong console</h1>
        <p className="text-muted">You are signed in as <b>{who.username}</b> ({who.role}). This page is for {roles.join(' or ')}.</p>
        <Btn onClick={() => { session.clear('staff'); window.location.reload() }}>Sign out</Btn>
      </main>
    )
  }
  return children(who, () => { session.clear('staff'); window.location.reload() })
}
