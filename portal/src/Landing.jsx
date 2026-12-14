import { useState } from 'react'
import { Scene } from './art.jsx'
import { DemoNav, PortalButton, TOUR_READY, TopBar } from './shell.jsx'
import { Link, navigate } from './router.jsx'
import { Icon } from './ui.jsx'
import { api, session } from './api.js'
import { SCREENS } from './preview.js'

const RULES = [
  ['Crewmates fix, Impostors sabotage', 'Crewmate teams repair a small shop backend, Orbit Mart. Hidden Impostor teams drop reversible sabotage patches into their code, anonymously, at set drop windows.'],
  ['The server keeps score', 'Every point comes from hidden tests the server runs on your uploaded work. Nothing you type in this site is trusted, and every action is written to an audit log.'],
  ['A clue, a talk, a vote', 'After each round your zone gets one clue. Discuss, then vote. A team is ejected with the most votes, if that is at least a third of the valid votes. A tie ejects nobody.'],
  ['Fair play', 'Reversible sabotage only. No tampering across zones, with another team\'s laptop, with the server or with the ship tool. The judges rule on disputes from the audit log.'],
  ['Prizes', 'A pool of ₹10,000 goes to the top Impostors and Crewmates. Who takes which place depends on how many Impostors are still active after round 5.'],
]
const TIMELINE = [
  ['00:00', 'Round starts', 'Hands on keyboards. Five modules, one release.'],
  ['04:00 · 09:00 · 14:00', 'Drop windows', 'Queued patches land on Crewmate laptops. Read every diff.'],
  ['22:00', 'Hard stop', 'Auto-submit. Hidden tests run on the server. The clue is read aloud.'],
  ['25:00', 'Discussion', 'Twenty seconds a team. Share what you saw, or lie.'],
  ['27:30', 'Vote', 'The ballot opens. It locks at 29:00 and the tally runs.'],
  ['30:00', 'Round ends', 'Five rounds, 30 minutes each.'],
]

export default function Landing({ health, loggedIn }) {
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const demo = !!health.demo
  const open = health.registration !== false  // unknown while the server wakes counts as open: /register explains if it is not
  const quickLogin = async (role) => {
    setBusy(role); setError('')
    try {
      const r = await api('/api/demo/login', { method: 'POST', body: { role } })
      session.set('team', { token: r.token, team: r.team })
      navigate('/lobby')
    } catch (e) { setError(e.message) } finally { setBusy('') }
  }
  return (
    <>
      <Scene variant="bridge" crew />
      <TopBar mode="public" tour={demo} right={<PortalButton />} />
      <main id="top">
        <section className="relative flex min-h-[calc(100svh-4rem)] flex-col items-center justify-center px-4 pb-16 pt-10 text-center">
          <span className="chip border-white/10 bg-black/40 !text-[.68rem] tracking-[.28em] text-ink"><i className="size-1.5 rounded-full bg-red" />Technical event</span>
          <h1 className="title rise mt-4 text-[clamp(4rem,13vw,9rem)] drop-shadow-[0_6px_0_rgba(0,0,0,.6)]"><span className="skew">AMONG <span className="text-red">US</span></span></h1>
          <p className="mt-3 font-display text-base font-bold tracking-[.06em] text-ink sm:text-lg"><span className="text-red">///</span> Code. Confuse. Detect. Dominate. <span className="text-red">///</span></p>
          {health.waking && !health.ok && <p role="status" className="mt-5 max-w-md rounded-lg border border-amber/40 bg-[#3a2c08]/90 px-4 py-2 text-sm font-bold text-[#ffd873]">Waking the server. A free host sleeps when nobody is around; this takes up to a minute.</p>}
          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <Link to={loggedIn ? '/lobby' : open ? '/register' : '/login'} className="btn btn-primary inline-flex items-center gap-2 !min-h-14 !px-8 !text-base no-underline">{loggedIn ? 'Enter the lobby' : 'Join game'}<Icon name="arrow" size={17} /></Link>
            <Link to="/admin" className="btn btn-outline inline-flex items-center !min-h-14 !px-8 !text-base no-underline">Admin access</Link>
          </div>
          {!loggedIn && <p className="mt-3 text-sm font-bold text-ink/90 [text-shadow:0_1px_8px_rgba(0,0,0,.95)]">{open ? <>Already registered? <Link to="/login" className="text-cyan underline">Team login</Link></> : 'Registration is closed. Sign in with the code and PIN on your team card.'}{!open && <> <Link to="/login" className="text-cyan underline">Team login</Link></>}</p>}
          {demo && (
            <div className="mt-5 flex flex-wrap items-center justify-center gap-2">
              <button type="button" disabled={!!busy || !health.ok} onClick={() => quickLogin('crewmate')} className="btn btn-ghost inline-flex items-center gap-2 !min-h-9 !text-[.68rem]"><Icon name="play" size={12} />{busy === 'crewmate' ? 'Signing in…' : 'Try as a Crewmate'}</button>
              <button type="button" disabled={!!busy || !health.ok} onClick={() => quickLogin('impostor')} className="btn btn-ghost inline-flex items-center gap-2 !min-h-9 !text-[.68rem]"><Icon name="mask" size={13} />{busy === 'impostor' ? 'Signing in…' : 'Try as an Impostor'}</button>
            </div>
          )}
          {error && <p role="alert" className="mt-3 text-sm font-bold text-coral">{error}</p>}
          {demo && <p className="mt-3 max-w-lg text-xs font-bold text-ink/80 [text-shadow:0_1px_8px_rgba(0,0,0,.95)]">A showcase event with 70 simulated teams is playing in real time: a round is 30 minutes.{TOUR_READY ? ' Use the Screen tour in the corner to see every screen at once.' : ''}</p>}
        </section>

        <div className="bg-[#050912]/[.94]">
          <section id="event" className="mx-auto grid w-full max-w-6xl gap-5 px-4 py-16 md:grid-cols-3">
            <div className="md:col-span-3"><div className="kicker">The event</div><h2 className="title mt-2 text-5xl"><span className="skew">Five rounds. One traitor in every crowd.</span></h2>
              <p className="mt-3 max-w-3xl text-base font-semibold leading-relaxed text-muted">Teams of two repair Orbit Mart, a small shop backend, in five 30-minute rounds. Hidden Impostor teams slip sabotage patches into the Crewmates' code. After every round there is a clue, a discussion and a vote.</p></div>
            {[['clock', 'Five rounds', 'Thirty minutes each: code, clue, discuss, vote.'], ['users', 'Zones of a dozen', 'Teams are split into zones, one moderator each, with a balanced mix of skill tiers.'], ['trophy', 'Real prizes', '₹10,000 in total, with Impostors and Crewmates both in the running.']].map(([icon, title, text]) => (
              <article key={title} className="hull flex flex-col gap-2 p-6"><Icon name={icon} size={26} className="text-cyan" /><h3 className="m-0 font-display text-xl font-bold">{title}</h3><p className="m-0 text-sm font-semibold leading-relaxed text-muted">{text}</p></article>
            ))}
          </section>
          <section id="rules" className="mx-auto w-full max-w-6xl px-4 pb-16">
            <div className="kicker">The rules</div><h2 className="title mt-2 text-5xl"><span className="skew">Read these once</span></h2>
            <ol className="mt-6 grid list-none gap-4 p-0 md:grid-cols-2">
              {RULES.map(([title, text], i) => (
                <li key={title} className="hull flex gap-4 p-5"><span className="font-title text-4xl leading-none text-red">{String(i + 1).padStart(2, '0')}</span><div><h3 className="m-0 font-display text-lg font-bold">{title}</h3><p className="m-0 mt-1 text-sm font-semibold leading-relaxed text-muted">{text}</p></div></li>
              ))}
            </ol>
          </section>
          <section id="timeline" className="mx-auto w-full max-w-6xl px-4 pb-16">
            <div className="kicker">The round</div><h2 className="title mt-2 text-5xl"><span className="skew">Thirty minutes, minute by minute</span></h2>
            <ol className="mt-6 grid list-none gap-3 p-0 sm:grid-cols-2 lg:grid-cols-3">
              {TIMELINE.map(([at, title, text]) => (
                <li key={title} className="hull p-5"><div className="digits text-lg">{at}</div><h3 className="m-0 mt-1 font-display text-lg font-bold">{title}</h3><p className="m-0 mt-1 text-sm font-semibold text-muted">{text}</p></li>
              ))}
            </ol>
          </section>
          <section id="contact" className="mx-auto w-full max-w-6xl px-4 pb-16">
            <div className="hull hull-cyan flex flex-col items-start gap-3 p-6 md:flex-row md:items-center md:justify-between">
              <div><div className="kicker">Contact</div><h2 className="m-0 mt-1 font-display text-2xl font-bold">Stuck on the day? Ask your zone moderator or the help desk.</h2><p className="m-0 mt-1 text-sm font-semibold text-muted">Before the event, reply to the message you registered with. Your team code and PIN are shown once when you register.</p></div>
              <Link to={open ? '/register' : '/login'} className="btn btn-primary shrink-0 no-underline">{open ? 'Register a team' : 'Team login'}</Link>
            </div>
          </section>
          <footer className="border-t border-white/[.06] px-4 py-10">
            <div className="mx-auto grid w-full max-w-6xl gap-8 md:grid-cols-[1fr_2fr]">
              <div className="text-sm font-semibold text-muted">
                <div className="title text-3xl"><span className="skew">AMONG <span className="text-red">US</span></span></div>
                <p className="mt-2">Code. Confuse. Detect. Dominate. A five-round technical event across isolated zones.</p>
                <p className="mt-2 text-xs">An unofficial fan event. Among Us is a trademark of Innersloth LLC; this site is not made by, affiliated with or endorsed by Innersloth. All artwork here is drawn for this project.</p>
              </div>
              {demo && TOUR_READY && (
                <div>
                  <div className="kicker mb-3">Platform screens · {SCREENS.length} routes</div>
                  <ul className="m-0 grid list-none grid-cols-2 gap-2 p-0 text-sm font-bold sm:grid-cols-3">
                    {SCREENS.map((s) => <li key={s.n} className="rounded-lg border border-white/10 bg-white/[.03] px-3 py-2 text-muted"><span className="mr-2 font-mono text-xs text-red">{String(s.n).padStart(2, '0')}</span>{s.title}</li>)}
                  </ul>
                </div>
              )}
            </div>
          </footer>
        </div>
      </main>
      <DemoNav enabled={demo} />
    </>
  )
}
