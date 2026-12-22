import { useEffect } from 'react'
import { SpaceScene } from './art.jsx'
import { crewColor } from './crew.jsx'
import { Link } from './router.jsx'
import { Chip, Icon, Mono } from './ui.jsx'
import { mmss } from './api.js'
import { audio } from './audio.js'

const REASON = {
  ejected: 'The most votes, and at least a third of the valid votes.',
  tie: 'A tie for the most votes: nobody is ejected.',
  floor: 'The leader held under a third of the valid votes: nobody is ejected.',
  pending: 'One team has the most votes, and at least a third of the valid votes.',
  cancelled: 'The moderator cancelled the ejection.',
  skip: 'Skip won: nobody is ejected.',
  no_votes: 'Nobody voted.',
}
const ROLE_WORD = { impostor: ['an IMPOSTOR', 'text-coral'], detective: ['the DETECTIVE', 'text-violet'], crewmate: ['a CREWMATE', 'text-mint'] }

export default function Result({ state, rt }) {
  const r = state.resolution
  const ev = state.event
  const out = r?.ejected
  const pending = r?.status === 'pending'
  // The tally keeps the reason 'ejected' while it waits for the moderator and after a cancel, when nobody is out.
  const reason = out || r?.reason !== 'ejected' ? r?.reason : pending ? 'pending' : 'cancelled'
  const me = out && out.id === state.team.id
  useEffect(() => { if (r && !pending) audio.play(out ? 'eject' : 'ok') }, [r?.status, out?.id])
  const [word, tone] = out ? ROLE_WORD[out.role] || ROLE_WORD.crewmate : []
  return (
    <>
      <SpaceScene crewColor={out ? crewColor(out.id).name : 'red'} ejected={!!out} />
      <div className="relative mx-auto flex min-h-[calc(100svh-9rem)] w-full max-w-4xl flex-col items-center justify-center gap-6 text-center">
        <div className="kicker rounded-lg bg-black/60 px-3 py-1">{ev.round ? `Round ${ev.round} vote result` : 'Vote result'} · Zone {state.team.zone}</div>
        {!r && (
          <div className="hull p-8"><h1 className="title text-5xl"><span className="skew">NO TALLY YET</span></h1><p className="m-0 mt-3 text-sm font-semibold text-muted">The tally runs when the ballot locks{ev.status === 'running' ? <>, in <Mono className="text-amber">{mmss((ev.voting_lock || 1740) - rt)}</Mono></> : ''}.</p><Link to="/voting" className="btn btn-primary mt-4 no-underline">Go to the ballot</Link></div>
        )}
        {r && (
          <>
            <h1 className="title pop max-w-3xl text-[clamp(2.8rem,8vw,5.6rem)]" style={{ color: out ? '#ff7a7a' : pending ? '#ffd873' : '#7fe9ff' }}><span className="skew">{out ? (me ? 'YOU WERE EJECTED' : `${out.name.toUpperCase()} WAS EJECTED`) : pending ? 'VOTES ARE IN' : 'NO TEAM EJECTED'}</span></h1>
            {out && <p className="m-0 font-display text-2xl font-bold">{me ? 'Your team was ' : `${out.name} (${out.id}) was `}<span className={tone}>{word}</span>.</p>}
            {!out && !pending && <span className="grid size-16 place-items-center rounded-full border-2 border-cyan text-cyan shadow-[0_0_30px_rgba(42,216,247,.4)]"><Icon name="shield" size={30} /></span>}
            <p className="m-0 max-w-xl rounded-lg bg-black/55 px-4 py-2 text-base font-semibold text-ink">{REASON[reason] || ''} {r.valid} valid votes, {r.skips} skips.</p>
            {pending && <p className="m-0 rounded-lg border border-amber/40 bg-[#3a2c08]/85 px-4 py-2 text-sm font-bold text-[#ffd873]" role="status">Waiting for your moderator to confirm the ejection.</p>}
            <div className="flex flex-wrap justify-center gap-2 rounded-xl bg-black/45 p-2" aria-label="Vote counts">{r.counts.map((c) => <Chip key={c.id} tone={out && c.id === out.id ? 'coral' : 'plain'}><Mono className="text-cyan">{c.id}</Mono> {c.name} · {c.votes}</Chip>)}</div>
            <div className="mt-2 flex flex-wrap justify-center gap-3">
              <Link to="/voting" className="btn btn-outline inline-flex items-center no-underline">Back to the ballot</Link>
              <Link to={ev.status === 'finished' ? '/leaderboard' : '/mission'} className="btn btn-primary inline-flex items-center gap-2 no-underline">{ev.status === 'finished' ? 'See the final board' : 'Back to the mission'}<Icon name="arrow" size={15} /></Link>
            </div>
          </>
        )}
      </div>
    </>
  )
}
