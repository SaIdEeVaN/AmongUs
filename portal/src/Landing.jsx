import { useState } from 'react'
import { Scene } from './art.jsx'
import { CrewFull, byName } from './crew.jsx'
import { TopBar } from './shell.jsx'
import { Link, navigate } from './router.jsx'
import { Icon } from './ui.jsx'
import { api, session } from './api.js'
import { setPreview, usePreview } from './preview.js'

const FACTS = [
  ['users', '2', 'Players per team'],
  ['flag', '5', 'Rounds'],
  ['clock', '30 min', 'Per round'],
  ['trophy', '₹10,000', 'Prize pool'],
]

const RULES = [
  ['How do roles work?', 'Crewmates fix bugs in Orbit Mart, a small shop backend. Hidden Impostor teams can queue anonymous, reversible patches that introduce new bugs. Check the changes at each drop window.'],
  ['How do we score?', 'The server runs hidden tests on your submission to score your fixes. Your role and actions also count. Judges can review the event log if a score is disputed.'],
  ['How does voting work?', 'After each round, your zone gets a clue. Discuss it, then vote. The team with the most votes is ejected if it receives at least a third of all valid votes. A tie ejects nobody.'],
  ['What counts as fair play?', 'Use only the sabotage tools provided for your zone. Leave other teams’ laptops, the server and the ship client alone. Judges resolve disputes using the event log.'],
  ['Who wins the prize money?', 'The top Impostors and Crewmates share ₹10,000. The number of Impostors still active after round five determines which roles qualify for each place.'],
]
const TIMELINE = [
  ['00:00', 'Start coding', 'Open the release and divide the five modules between you.'],
  ['04:00 · 09:00 · 14:00', 'Patch drops', 'Queued patches land. Review each diff before you keep coding.'],
  ['22:00', 'Hands off', 'Your work is submitted automatically. Listen for the clue.'],
  ['25:00', 'Discussion', 'Each team gets 20 seconds to share what it saw.'],
  ['27:30', 'Voting', 'Cast your vote before the ballot locks at 29:00.'],
  ['30:00', 'Round ends', 'Check the result and your team’s score.'],
]

function Showcase({ health }) {
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const preview = usePreview()
  const quickLogin = async (role) => {
    if (preview) {
      setPreview({ ...preview, phase: 'live', role })
      navigate('/lobby')
      return
    }
    setBusy(role)
    setError('')
    try {
      const r = await api('/api/demo/login', { method: 'POST', body: { role } })
      session.set('team', { token: r.token, team: r.team })
      navigate('/lobby')
    } catch (e) { setError(e.message) } finally { setBusy('') }
  }
  return (
    <div>
      <div className="showcase" role="group" aria-label="Try a role">
        <div className="showcase-label">
          <strong>{preview ? 'Screen tour' : 'Try the showcase'}</strong>
          <span>{preview ? 'Sample data' : 'Play with simulated teams'}</span>
        </div>
        {['crewmate', 'impostor'].map((role) => (
          <button key={role} type="button" className={`try-role ${role}`} disabled={!!busy || (!health.ok && !preview)}
            onClick={() => quickLogin(role)} aria-label={role === 'crewmate' ? 'Try as a Crewmate' : 'Try as an Impostor'}>
            <CrewFull color={byName(role === 'crewmate' ? 'cyan' : 'red')} size={32} />
            {busy === role ? 'Signing in…' : role}
          </button>
        ))}
      </div>
      {error && <p role="alert" className="mt-3 text-sm font-bold text-coral">{error}</p>}
    </div>
  )
}

function Briefing() {
  return (
    <div className="briefing">
      <section id="event" className="event-intro">
        <div className="kicker">The event</div>
        <h2 className="title">Five rounds. Who can you trust?</h2>
        <p>Pair up to fix a shop’s code while hidden Impostors slip bugs into your work. Compare clues with the other teams in your zone and vote out the suspects.</p>
        <dl className="facts">
          {FACTS.map(([icon, value, label]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd><Icon name={icon} size={22} className="text-cyan" />{value}</dd>
            </div>
          ))}
        </dl>
      </section>
      <div className="event-guide">
        <section id="rules">
          <div>
            <div className="kicker">The rules</div>
            <h2 className="title">How to play</h2>
          </div>
          <div>
            {RULES.map(([title, text]) => (
              <details key={title}>
                <summary>{title}<Icon name="chevron" size={17} className="text-cyan" /></summary>
                <p>{text}</p>
              </details>
            ))}
          </div>
        </section>
        <section id="timeline">
          <div>
            <div className="kicker">Timeline</div>
            <h2 className="title">Inside a round</h2>
          </div>
          <ol>
            {TIMELINE.map(([time, title, text]) => (
              <li key={time}>
                <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                  <h3>{title}</h3><span className="font-mono text-xs font-bold text-cyan">{time}</span>
                </div>
                <p>{text}</p>
              </li>
            ))}
          </ol>
        </section>
      </div>
      <section id="contact" className="flex flex-wrap items-center justify-between gap-6 border-y border-white/10 py-10">
        <div>
          <div className="kicker">Contact</div>
          <h2 className="title">Need help?</h2>
          <p>On the day, ask your zone moderator or the help desk. Before the event, reply to your registration message.</p>
        </div>
        <a href="#top" className="btn btn-ghost">Back to top <Icon name="chevron" size={15} /></a>
      </section>
      <footer className="py-8 text-center text-xs leading-relaxed text-muted">
        Unofficial fan event. Among Us is a trademark of Innersloth LLC. This event is independent of Innersloth and has no official endorsement.
      </footer>
    </div>
  )
}

export default function Landing({ health, loggedIn }) {
  const open = health.registration !== false
  return (
    <>
      <Scene variant="bridge" crew />
      <TopBar mode="public" tour={!!health.demo} />
      <main id="top" className="landing">
        <section className="intro" aria-labelledby="event-title">
          <div className="intro-copy">
            <div className="intro-label">Live coding challenge</div>
            <h1 id="event-title" className="title rise"><span className="skew">AMONG <span className="text-red">US</span></span></h1>
            <p className="tagline">Code. Confuse. Detect. Dominate.</p>
            <div className="intro-actions">
              <Link to={loggedIn ? '/lobby' : open ? '/register' : '/login'} className="btn btn-primary">
                {loggedIn ? 'Enter the lobby' : open ? 'Join game' : 'Team login'}<Icon name="arrow" size={19} />
              </Link>
              {open && !loggedIn ? (
                <Link to="/login" className="btn btn-outline"><Icon name="user" size={17} />Team login</Link>
              ) : <a href="#rules" className="btn btn-outline">How to play</a>}
            </div>
            {!open && !loggedIn && <p role="status" className="mt-4 text-sm">Registration is closed. Use the code and PIN on your team card.</p>}
            {health.waking && !health.ok && <p role="status" className="mx-auto mt-4 max-w-md rounded-lg bg-[#3a2c08]/95 px-4 py-2 text-sm font-bold text-amber">Connecting to the server. This can take up to a minute.</p>}
          </div>
          {health.demo && <Showcase health={health} />}
          <a className="explore" href="#event">Event details <Icon name="chevron" size={18} className="rotate-180 text-cyan" /></a>
        </section>
        <Briefing />
      </main>
    </>
  )
}
