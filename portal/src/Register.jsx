import { useState } from 'react'
import { Scene } from './art.jsx'
import { CREW_COLORS, CrewFull } from './crew.jsx'
import { TopBar } from './shell.jsx'
import { Link, navigate } from './router.jsx'
import { Btn, Field, Icon, inputClass } from './ui.jsx'
import { api, session } from './api.js'
import { usePreview } from './preview.js'
import { audio } from './audio.js'

const EMPTY = { code: '', name: '', tier: '', zone_pref: '', m1: '', m2: '', e1: '', e2: '', college: '', phone: '', consent: false }
const ZONES = ['Cafeteria', 'Navigation', 'Reactor', 'Electrical', 'Medbay']

export default function Register({ health }) {
  const [form, setForm] = useState(EMPTY)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [done, setDone] = useState(null)
  const [noContact, setNoContact] = useState(false)
  const preview = usePreview()
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })
  const open = preview || health.registration !== false

  const submit = async (e) => {
    e.preventDefault()
    if (busy || !open) return
    if (![form.e1, form.e2, form.phone].some((v) => v.trim())) {
      setError('')
      setNoContact(true)
      e.currentTarget.querySelector('input[type=email]').focus()
      return
    }
    setBusy(true); setError(''); setNoContact(false)
    try {
      const r = await api('/api/register', { method: 'POST', body: { name: form.name, tier: form.tier, zone_pref: form.zone_pref || null, members: [form.m1, form.m2], emails: [form.e1, form.e2].filter(Boolean), phone: form.phone, code: form.code, college: form.college, consent: form.consent } })
      setDone(r)
      setForm(EMPTY)
      window.scrollTo({ top: 0, behavior: 'instant' })
      audio.play('win')
    } catch (err) { setError(err.message); audio.play('err') } finally { setBusy(false) }
  }
  const enter = () => { if (!preview) session.set('team', { token: done.token, team: done.team }); navigate('/lobby') }  // the tour never signs anybody in

  return (
    <>
      <Scene variant="bay" crew />
      <TopBar mode="public" tour={!!health.demo} />
      <main className="relative mx-auto flex w-full max-w-[39rem] flex-col px-4 py-6 sm:py-10">
        {done ? (
          <section className="hull hull-cyan rise flex flex-col items-center gap-4 p-7 text-center" aria-live="polite">
            <CrewFull color={CREW_COLORS[(parseInt(done.team.id.slice(1), 10) - 1) % 12]} size={120} rim="#2ad8f7" className="bob" />
            <span className="chip border-mint/50 bg-[#0e3a25]/75 text-mint"><Icon name="checkCircle" size={14} />Registration confirmed</span>
            <h1 className="title w-full text-4xl wrap-anywhere sm:text-5xl"><span className="skew">WELCOME, {done.team.name.toUpperCase()}</span></h1>
            <p className="m-0 text-sm font-semibold text-muted">{done.zone ? `Your squad is in zone ${done.zone}, ${done.zone_name}.` : 'Zones are assigned at check-in, so every zone has a balanced mix of skill tiers.'} Save your team code and PIN now. You’ll need both to sign in again.</p>
            <dl className="m-0 grid w-full grid-cols-2 gap-px overflow-hidden rounded-xl border border-white/10 bg-white/10 text-left">
              <div className="bg-[#060d1a] p-4"><dt className="text-[.62rem] font-extrabold uppercase tracking-[.16em] text-muted">Team code</dt><dd className="m-0 mt-1 font-mono text-2xl font-bold text-cyan">{done.team.id}</dd></div>
              <div className="bg-[#060d1a] p-4"><dt className="text-[.62rem] font-extrabold uppercase tracking-[.16em] text-muted">PIN</dt><dd className="m-0 mt-1 font-mono text-2xl font-bold tracking-[.2em] text-red">{done.pin}</dd></div>
            </dl>
            <Btn onClick={enter} className="w-full !min-h-12">Enter the lobby <Icon name="arrow" size={16} className="ml-1 inline" /></Btn>
            <Btn tone="ghost" onClick={() => { setDone(null); setForm(EMPTY) }} className="w-full">Register another team</Btn>
          </section>
        ) : (
          <form onSubmit={submit} className="hull hull-cyan rise flex flex-col gap-4 p-4 sm:p-7" aria-busy={busy}>
            <div className="text-center"><div className="kicker">Squad enrollment</div><h1 className="title mt-2 text-4xl sm:text-5xl"><span className="skew">Team registration</span></h1><p className="m-0 mt-2 text-sm font-semibold text-muted">Two players per team. Include at least one email or phone number.</p></div>
            {!open && <div role="status" className="rounded-lg border border-amber/40 bg-[#3a2c08]/90 px-4 py-3 text-sm font-bold text-[#ffd873]">Registration is closed. If your team is already registered, <Link to="/login" className="underline">sign in</Link> with the code and PIN on your team card.</div>}
            {!preview && health.registration_code && (
              <Field label="Event code">
                <input className={inputClass} required autoComplete="off" maxLength={40} value={form.code} onChange={set('code')} placeholder="From your organisers" aria-label="Event code" />
                <span className="text-[.7rem] font-semibold normal-case tracking-normal text-muted">Registration is by invitation: your organisers gave this code to the teams they expect.</span>
              </Field>
            )}
            <div className="grid gap-3 sm:grid-cols-[1fr_11rem]">
              <Field label="Team name"><input className={inputClass} required minLength={2} maxLength={40} value={form.name} onChange={set('name')} placeholder="e.g. ByteBandits" /></Field>
              <Field label="Skill tier"><select className={inputClass} required value={form.tier} onChange={set('tier')}><option value="" disabled>Choose…</option><option value="beginner">Beginner</option><option value="intermediate">Intermediate</option><option value="advanced">Advanced</option></select></Field>
            </div>
            {noContact && <div role="alert" className="rounded-lg border border-[#ff5a5a]/60 bg-[#4a0f18]/80 px-3 py-2 text-sm font-bold text-[#ffb0b0]">Enter an email here, or a contact phone below, so the organisers can reach your team.</div>}
            {[['Participant 1 (squad lead)', 'm1', 'e1'], ['Participant 2 (co-pilot)', 'm2', 'e2']].map(([label, name, mail]) => (
              <fieldset key={name} className="m-0 min-w-0 rounded-xl border border-white/10 bg-black/20 p-3">
                <legend className="px-1 text-[.64rem] font-extrabold uppercase tracking-[.16em] text-cyan"><Icon name="users" size={12} className="mr-1 inline" />{label}</legend>
                <div className="grid gap-2 sm:grid-cols-2">
                  <input className={inputClass} required maxLength={40} value={form[name]} onChange={set(name)} placeholder="Name" aria-label={`${label} name`} />
                  <input className={inputClass} type="email" maxLength={120} value={form[mail]} onChange={set(mail)} placeholder="name@college.edu" aria-label={`${label} e-mail`} />
                </div>
              </fieldset>
            ))}
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="College (optional)"><input className={inputClass} maxLength={60} value={form.college} onChange={set('college')} placeholder="College or institution" /></Field>
              <Field label="Contact phone"><input className={inputClass} type="tel" inputMode="tel" autoComplete="tel" maxLength={20} value={form.phone} onChange={set('phone')} placeholder="+91 98765 43210" /></Field>
            </div>
            <Field label="Preferred zone (optional)">
              <select className={inputClass} value={form.zone_pref} onChange={set('zone_pref')}><option value="">No preference</option>{ZONES.map((z, i) => <option key={z} value={i + 1}>Zone {i + 1} · {z}</option>)}</select>
              <span className="text-[.7rem] font-semibold normal-case tracking-normal text-muted">Organisers balance zones by skill level. Your preference is not guaranteed.</span>
            </Field>
            <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-white/10 bg-black/20 p-3 text-sm font-semibold text-muted">
              <input type="checkbox" required checked={form.consent} onChange={set('consent')} className="mt-0.5 size-4 shrink-0 accent-cyan" />
              <span>We have read the rules and agree to fair play. We’ll only use reversible sabotage within our zone.</span>
            </label>
            {error && <div role="alert" className="rounded-lg border border-[#ff5a5a]/60 bg-[#4a0f18]/80 px-3 py-2 text-sm font-bold text-[#ffb0b0]">{error}</div>}
            <Btn type="submit" disabled={busy || !open} className="!min-h-12">{busy ? 'Registering…' : <>Register team <Icon name="arrow" size={16} className="ml-1 inline" /></>}</Btn>
            <p className="m-0 text-center text-xs font-semibold text-muted">Already registered? <Link to="/login" className="text-cyan underline">Team login</Link></p>
          </form>
        )}
      </main>
    </>
  )
}
