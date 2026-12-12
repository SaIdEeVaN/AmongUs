import { Scene } from './art.jsx'
import { Link } from './router.jsx'
import { Card, Chip, Icon, Mono } from './ui.jsx'
import { mmss } from './api.js'

const NOTE = {
  smear: { label: 'Unverified tip', tone: 'coral', style: 'border-dashed border-red/50' },
  whisper: { label: 'Ghost whisper, screened', tone: 'violet', style: 'border-solid border-violet/40' },
}

export default function Clues({ state, rt }) {
  const ev = state.event
  const clue = state.clue
  const round = state.clue?.round ?? ev.round
  const toVote = ev.voting_at - rt
  const label = rt < ev.discussion_at ? 'Discussion opens' : rt < ev.voting_at ? 'Discussion' : rt < ev.voting_lock ? 'Votes lock in' : 'Round ends'
  const clock = rt < ev.discussion_at ? ev.discussion_at - rt : rt < ev.voting_at ? ev.voting_at - rt : rt < ev.voting_lock ? ev.voting_lock - rt : ev.round_seconds - rt
  return (
    <>
      <Scene variant="meeting" dim />
      <div className="relative mx-auto flex w-full max-w-5xl flex-col gap-5">
        <header className="hull hull-alarm flex flex-wrap items-center justify-between gap-4 px-5 py-4">
          <div><div className="kicker !text-coral">Screen 09 · Evidence-based telemetry</div><h1 className="title mt-1 text-5xl"><span className="skew">{round ? `ROUND ${round} — CLUE REVEAL` : 'CLUE REVEAL'}</span></h1></div>
          {ev.status === 'running' && <div className="flex items-center gap-2 rounded-lg border border-white/15 bg-black/40 px-3 py-2"><Icon name="clock" size={15} className="text-cyan" /><span className="text-[.62rem] font-extrabold uppercase tracking-wider text-muted">{label}</span><span className="digits text-lg">{mmss(clock)}</span></div>}
        </header>

        {clue ? (
          <section className="hull hull-cyan flex flex-col gap-4 p-6" aria-labelledby="clue-title">
            <div className="flex flex-wrap items-center gap-2"><Chip tone="cyan"><i className="size-1.5 rounded-full bg-current" />Zone {state.team.zone} verified clue</Chip><span className="text-xs font-bold text-muted">Approved by your moderator. It names what changed, never who.</span></div>
            <div className="flex items-start gap-4"><span className="grid size-14 shrink-0 place-items-center rounded-xl border border-cyan/60 text-cyan shadow-[0_0_20px_rgba(42,216,247,.25)]"><Icon name="code" size={26} /></span>
              <p id="clue-title" className="m-0 font-display text-[clamp(1.4rem,3.4vw,2.2rem)] font-bold leading-snug text-ink">“{clue.text}”</p></div>
            {clue.notes.length > 0 && (
              <ul className="m-0 flex list-none flex-col gap-2 border-t border-white/10 p-0 pt-4">
                {clue.notes.map((note, i) => {
                  const n = NOTE[note.kind] ?? NOTE.whisper
                  return <li key={i} className={`flex flex-col items-start gap-1.5 rounded-xl border px-4 py-3 ${n.style}`}><Chip tone={n.tone}>{n.label}</Chip><span className="text-sm font-semibold leading-relaxed">{note.text}</span></li>
                })}
              </ul>
            )}
          </section>
        ) : (
          <section className="screen flex flex-col gap-3 px-6 py-6" aria-labelledby="clue-title">
            <div className="flex items-center justify-between gap-3"><h2 id="clue-title" className="m-0 font-display text-xl font-bold">Incoming clue</h2><span className="kicker">Zone {state.team.zone}{round ? ` · Round ${round}` : ''}</span></div>
            <p className="m-0 flex items-baseline gap-3"><span className="text-sm font-semibold text-muted">Arrives at</span><time className="digits text-5xl">{mmss(ev.hard_stop || 1320)}</time></p>
            <p className="m-0 text-sm font-semibold leading-relaxed text-muted">It lands on every team screen in the zone at once, after your moderator approves it.</p>
          </section>
        )}

        <div className="grid gap-5 md:grid-cols-2">
          <Card title="How to read a clue">
            <ul className="m-0 flex list-none flex-col gap-2.5 p-0 text-sm font-semibold text-muted">
              {['A clue points at a module or a drop window, never at a team.', 'The more a sabotage matters, the sharper the clue gets.', 'A tip marked unverified may be a lie: an Impostor can post one, at a cost.', 'Compare it with the diffs that reached your laptop before you vote.'].map((t) => <li key={t} className="flex gap-2.5"><Icon name="info" size={15} className="mt-0.5 text-cyan" />{t}</li>)}
            </ul>
          </Card>
          <Card title={`Zone ${state.team.zone} clue log`}>
            {state.history.length === 0 && <p className="m-0 text-sm font-semibold text-muted">Earlier rounds' clues will be listed here.</p>}
            <ol className="m-0 flex list-none flex-col gap-2 p-0">
              {state.history.map((h) => <li key={h.round} className="rounded-lg border border-white/10 bg-black/25 px-3 py-2 text-sm"><Mono className="mr-2 text-xs text-cyan">R{h.round}</Mono>{h.text}</li>)}
            </ol>
          </Card>
        </div>

        <div className="flex flex-wrap items-center justify-center gap-3">
          <Link to="/mission" className="btn btn-outline inline-flex items-center gap-2 no-underline"><Icon name="arrow" size={15} className="rotate-180" />Back to the mission</Link>
          <Link to="/voting" className="btn btn-primary inline-flex items-center gap-2 !min-h-12 !px-7 no-underline">Proceed to zone voting <Icon name="arrow" size={16} /></Link>
        </div>
      </div>
    </>
  )
}
