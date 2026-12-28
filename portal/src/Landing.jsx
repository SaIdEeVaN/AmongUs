import { useState } from 'react'
import { Scene } from './art.jsx'
import { CrewFull, byName } from './crew.jsx'
import { TopBar } from './shell.jsx'
import { Link, navigate } from './router.jsx'
import { Icon } from './ui.jsx'
import { api, session } from './api.js'
import { setPreview, usePreview } from './preview.js'

const FACTS = [
  ['users', '2', 'per team'],
  ['flag', '5', 'rounds'],
  ['clock', '30 min', 'each'],
  ['trophy', '₹10,000', 'prize pool'],
]

const ROLES = [
  ['crewmate', 'cyan', 'Fix bugs, inspect patches and compare clues before voting.'],
  ['detective', 'purple', 'Help the Crew and privately check one module for sabotage each round.'],
  ['impostor', 'red', 'Queue reversible patches and fix real bugs to keep your cover.'],
]

const RULES = [
  ['How do roles work?', 'Your team gets one secret role for the event. Use the role screen to read your objectives in private. Keep your code safe by reviewing every change at each drop window.'],
  ['Which languages can we use?', 'Choose from the languages available in the mission console. The sample event supports Python, Java, C++ and C. You can switch until your team saves its first edit of the round.'],
  ['How do we score?', 'The server runs hidden tests on your submission to score your fixes. Your role and actions also count. Judges can review the event log if a score is disputed.'],
  ['How does voting work?', 'At the 22-minute mark, your zone gets a clue. Discuss it, then vote. The team with the most votes is ejected if it receives at least a third of all valid votes. A tie ejects nobody.'],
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
    <div className="showcase" role="group" aria-label="Try a role">
      <p className="showcase-label">{preview ? 'Try a role in the tour' : 'Play with simulated teams'}</p>
      <div className="showcase-actions">
        {ROLES.map(([role, color]) => (
          <button key={role} type="button" className={`try-role ${role}`} disabled={!!busy || (!health.ok && !preview)}
            onClick={() => quickLogin(role)} aria-busy={busy === role} aria-label={`Try as ${role === 'impostor' ? 'an' : 'a'} ${role[0].toUpperCase() + role.slice(1)}`}>
            <CrewFull color={byName(color)} size={36} />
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
        <p>Pair up to fix bugs in Orbit Mart, a shop’s codebase, while hidden Impostors slip new bugs into your work. Compare clues with the other teams in your zone and vote out the suspects.</p>
        <dl className="role-guide">
          {ROLES.map(([role, color, objective]) => (
            <div key={role} className={role}>
              <dt><span aria-hidden="true"><CrewFull color={byName(color)} size={46} /></span>{role}</dt>
              <dd>{objective}</dd>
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
          <p>On the day, ask your zone moderator or the help desk. Before the event, contact the organiser who invited you.</p>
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
  const start = health.start_at && new Date(health.start_at * 1000)
  return (
    <>
      <TopBar mode="public" tour={!!health.demo} />
      <main id="top" className="landing">
        <section className="intro" aria-labelledby="event-title">
          <div className="intro-copy">
            <div className="intro-label">Live coding challenge</div>
            <h1 id="event-title" className="title rise"><span className="skew">AMONG <span className="text-red">US</span></span></h1>
            <p className="tagline">Code. Confuse. Detect. Dominate.</p>
            <ul className="facts" aria-label="Event format">
              {FACTS.map(([icon, value, label]) => (
                <li key={icon}><Icon name={icon} size={18} /><span><b>{value}</b> {label}</span></li>
              ))}
            </ul>
            <div className="intro-actions">
              <Link to={loggedIn ? '/lobby' : open ? '/register' : '/login'} className="btn btn-primary">
                {loggedIn ? 'Enter the lobby' : open ? 'Join game' : 'Team login'}<Icon name="arrow" size={19} />
              </Link>
              {open && !loggedIn ? (
                <Link to="/login" className="btn btn-outline"><Icon name="user" size={17} />Team login</Link>
              ) : <a href="#rules" className="btn btn-outline">How to play</a>}
            </div>
            {start > Date.now() && <p className="intro-notice">Starts <time dateTime={start.toISOString()}>{start.toLocaleString(undefined, { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', timeZoneName: 'short' })}</time></p>}
            {open && health.registration_code && !loggedIn && <p className="intro-notice">You’ll need the event code from your organizer to join.</p>}
            {!open && !loggedIn && <p role="status" className="mt-4 text-sm">Registration is closed. Use the code and PIN on your team card.</p>}
            {health.waking && !health.ok && <p role="status" className="mx-auto mt-4 max-w-md rounded-lg bg-[#3a2c08]/95 px-4 py-2 text-sm font-bold text-amber">Connecting to the server. This can take up to a minute.</p>}
          </div>
          <Scene variant="bridge" crew />
          {health.demo && <Showcase health={health} />}
          <a className="explore" href="#event">Event details <Icon name="chevron" size={18} className="rotate-180 text-cyan" /></a>
        </section>
        <Briefing />
      </main>
    </>
  )
}
