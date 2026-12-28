import { useEffect, useRef, useState } from 'react'
import { RoleScene, Scene } from './art.jsx'
import { Crew } from './crew.jsx'
import { Detective, Sabotage } from './play.jsx'
import { navigate } from './router.jsx'
import { Icon, Rich, useHold } from './ui.jsx'
import { api } from './api.js'
import { audio } from './audio.js'
import { usePreview } from './preview.js'

const ROLE = {
  crewmate: { word: 'CREWMATE', ink: '#7fe9ff', kicker: 'Crewmate mission objectives', tone: 'crew' },
  impostor: { word: 'IMPOSTOR', ink: '#ff6b6b', kicker: 'Impostor mission objectives', tone: 'impostor' },
  detective: { word: 'DETECTIVE', ink: '#cdb8ff', kicker: 'Detective mission objectives', tone: 'detective' },
}

function objectives(info, state) {
  const brief = state.mission?.brief || []
  if (info.role === 'impostor') {
    return ['Queue sabotage patches for the drop windows. Keep every one reversible.', 'Blend in: fix real bugs too, so your score and your cover both hold up.', info.ally ? `Your ally is ${info.ally.name} (${info.ally.id}). Any other Impostors in your zone are unknown to you.` : 'You do not know the other Impostors.']
  }
  if (info.role === 'detective') {
    return ['Once a round, ask the server: was a sabotage dropped in module X this round?', 'The answer is private. Share it, or lie.', ...brief.slice(0, 1)]
  }
  return brief.length ? brief : ['Fix the bugs in the Orbit Mart release before the hard stop at 22:00.', 'Read every diff that lands on your laptop before you trust it.', 'Study the clue, then vote the Impostors off the ship.']
}

function HoldButton({ open, hold }) {
  const p = Math.max(0, Math.min(1, hold.progress))
  const holding = p > 0
  const R = 92, C = 2 * Math.PI * R
  return (
    <button type="button" disabled={!open} aria-describedby="reveal-rules" onContextMenu={(e) => e.preventDefault()} {...hold.handlers}
      className="relative mx-auto grid size-64 touch-none select-none place-items-center rounded-full border border-red/60 bg-[#12060b] text-ink [-webkit-touch-callout:none] [-webkit-user-select:none]"
      style={{ boxShadow: holding ? '0 0 60px rgba(255,59,59,.5), inset 0 0 40px rgba(255,59,59,.25)' : '0 0 30px rgba(255,59,59,.22), inset 0 0 30px rgba(255,59,59,.1)', transform: holding ? 'scale(.985)' : undefined }}>
      <svg className="absolute inset-0 -rotate-90" viewBox="0 0 200 200" aria-hidden="true">
        <circle cx="100" cy="100" r={R} fill="none" stroke="rgba(255,255,255,.08)" strokeWidth="6" />
        <circle cx="100" cy="100" r={R} fill="none" stroke="#ff4a4a" strokeWidth="6" strokeLinecap="round" strokeDasharray={C} strokeDashoffset={C * (1 - p)} style={{ filter: 'drop-shadow(0 0 6px #ff4a4a)' }} />
        <circle cx="100" cy="100" r="78" fill="none" stroke="rgba(255,120,120,.25)" strokeWidth="2" strokeDasharray="4 7" />
      </svg>
      <span className="relative flex flex-col items-center gap-1">
        <Icon name={open ? 'lock' : 'lock'} size={30} className="text-red" />
        <span className="title text-5xl">{open ? 'HOLD' : 'LOCKED'}</span>
        <span className="font-display text-xs font-bold uppercase tracking-[.2em] text-muted">{!open ? 'Not open yet' : holding ? 'Keep holding' : 'to decrypt'}</span>
      </span>
    </button>
  )
}

export default function Role({ state, toast }) {
  const preview = usePreview()
  const [phase, setPhase] = useState(preview?.reveal ? 'splash' : 'gate')   // gate -> decrypting -> splash
  const [info, setInfo] = useState(null)
  const touched = useRef(Date.now())
  const open = state.event.reveal_open

  const reveal = async () => {
    setPhase('decrypting'); audio.play('hush')
    try { const r = await api('/api/role/reveal', { method: 'POST' }); touched.current = Date.now(); setInfo(r) } catch (e) { setPhase('gate'); toast(e.message, 'err') }
  }
  const hold = useHold(700, reveal)
  useEffect(() => { if (preview?.reveal) { api('/api/role/reveal', { method: 'POST' }).then((r) => { setInfo(r); setPhase('splash') }) } }, [preview?.role, preview?.reveal])
  useEffect(() => {
    if (phase !== 'decrypting' || !info) return undefined
    const id = setTimeout(() => { setPhase('splash'); audio.play('reveal') }, 2300)
    return () => clearTimeout(id)
  }, [phase, info])
  useEffect(() => {
    if (phase !== 'splash' || preview) return undefined
    const id = setInterval(() => { if (Date.now() - touched.current > 12000) { setInfo(null); setPhase('gate') } }, 500)
    return () => clearInterval(id)
  }, [phase, preview])
  const bump = () => { touched.current = Date.now() }
  useEffect(() => {
    const poke = () => { touched.current = Date.now() }
    window.addEventListener('scroll', poke, true); window.addEventListener('wheel', poke, { passive: true }); window.addEventListener('touchmove', poke, { passive: true })
    return () => { window.removeEventListener('scroll', poke, true); window.removeEventListener('wheel', poke); window.removeEventListener('touchmove', poke) }
  }, [])
  useEffect(() => { if (preview?.panel && phase === 'splash') setTimeout(() => document.getElementById('role-console')?.scrollIntoView({ block: 'start' }), 400) }, [preview?.panel, phase])

  if (phase === 'decrypting') {
    return (
      <div className="fixed inset-0 z-[70] grid cursor-pointer place-items-center bg-black text-center" role="status" onClick={() => info && (setPhase('splash'), audio.play('reveal'))}>
        <div>
          <div className="title rise text-[clamp(4rem,14vw,9rem)]"><span className="skew">SHHH…</span></div>
          <div className="kicker mt-4 animate-pulse">Decrypting squad role · click to skip</div>
        </div>
      </div>
    )
  }

  if (phase === 'splash' && info) {
    const r = ROLE[info.role] || ROLE.crewmate
    const goals = objectives(info, state)
    return (
      <div onPointerDown={bump} onKeyDown={bump}>
        <RoleScene tone={r.tone} />
        <section aria-labelledby="role-word" aria-live="polite" className="relative mx-auto flex min-h-[calc(100svh-9rem)] w-full max-w-5xl flex-col items-center justify-between gap-6 pt-2 text-center">
          <div>
            <span className="chip max-w-full border-white/10 bg-black/50 !whitespace-normal !text-center !text-[.64rem] tracking-[.2em] text-ink">Role assignment · {state.team.id} ({state.team.name})</span>
            <p className="m-0 mt-5 font-display text-xl font-bold tracking-[.4em] text-ink">YOUR ROLE IS</p>
            <h1 id="role-word" className="title pop mt-1 text-[clamp(4.5rem,15vw,10rem)]" style={{ color: r.ink, textShadow: `0 4px 0 rgba(0,0,0,.55), 0 0 50px ${r.ink}88` }}><span className="skew">{r.word}</span></h1>
          </div>
          <div className="hull hull-cyan flex w-full max-w-4xl flex-col gap-4 p-5 text-left md:flex-row md:items-center" style={info.role === 'impostor' ? { borderColor: 'rgba(255,80,80,.75)' } : undefined}>
            <div className="min-w-0 flex-1">
              <div className="kicker flex items-center gap-2" style={{ color: r.ink }}><Icon name="shield" size={14} />{r.kicker}{state.event.round ? ` · Round ${state.event.round}` : ''}<span className="rounded border border-white/15 px-1.5 py-0.5 text-[.58rem] text-muted">Zone {state.team.zone}</span></div>
              <ul className="m-0 mt-3 flex list-none flex-col gap-2 p-0 text-sm font-bold text-ink">
                {goals.map((g) => <li key={g} className="flex gap-2.5"><Icon name="checkCircle" size={16} className="mt-0.5" style={{ color: r.ink }} /><span><Rich text={g} /></span></li>)}
              </ul>
              {info.role === 'impostor' && info.ally && <div className="mt-3 flex items-center gap-3 rounded-lg border border-red/40 bg-[#2a0a10]/70 p-2.5"><span className="bob"><Crew id={info.ally.id} size={52} ring="#ff6262" title={`Team ${info.ally.id}`} /></span><div><div className="text-[.62rem] font-extrabold uppercase tracking-[.16em] text-muted">Your one ally</div><div className="font-display text-lg font-bold leading-tight">{info.ally.name} <span className="font-mono text-sm text-cyan">{info.ally.id}</span></div></div></div>}
            </div>
            <div className="flex shrink-0 flex-col gap-2 md:w-60">
              <button type="button" onClick={() => navigate('/mission')} className="btn btn-outline flex items-center justify-center gap-2 !min-h-14">Continue to mission <Icon name="arrow" size={16} /></button>
              <button type="button" onClick={() => { setInfo(null); setPhase('gate') }} className="btn btn-ghost !min-h-10">Hide now</button>
              <p className="m-0 text-center text-[.7rem] font-bold text-muted">Hides itself after a few idle seconds.</p>
            </div>
          </div>
        </section>
        <div id="role-console" className="relative mx-auto mt-8 flex w-full max-w-5xl flex-col gap-5 pb-8">
          {info.role === 'impostor' && <Sabotage state={state} toast={toast} />}
          {info.role === 'detective' && <Detective toast={toast} asked={info.asked} />}
        </div>
      </div>
    )
  }

  return (
    <>
      <Scene variant="lobby" dim />
      <section aria-labelledby="role-title" className="relative mx-auto flex w-full max-w-xl flex-col items-center gap-6 pt-6 text-center">
        <div><div className="kicker">Role assignment · {state.team.id}</div><h1 id="role-title" className="title mt-2 text-6xl"><span className="skew">SECRET ROLE</span></h1><p className="m-0 mt-2 text-sm font-semibold text-muted">Eyes only. Check that nobody can see your screen.</p></div>
        <HoldButton open={open} hold={hold} />
        <ul id="reveal-rules" className="hull m-0 flex w-full list-none flex-col gap-2.5 p-5 text-left text-sm font-semibold leading-relaxed text-muted">
          {!open && <li className="font-display text-base font-bold text-amber">Waiting for the MC to open role distribution.</li>}
          <li className="flex gap-3"><Icon name="clock" size={16} className="mt-0.5 text-cyan" />Hold for under a second. It hides itself after a few idle seconds, so nobody can read it over your shoulder.</li>
          <li className="flex gap-3"><Icon name="eye" size={16} className="mt-0.5 text-cyan" /><span><strong className="text-ink">Every reveal is written to the audit log.</strong> Never say your role aloud.</span></li>
        </ul>
      </section>
    </>
  )
}
