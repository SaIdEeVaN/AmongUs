import { useEffect, useState } from 'react'
import { Crew } from './crew.jsx'
import { Btn, Field, Mono, inputClass } from './ui.jsx'

/** The vote board. Props are the whole contract: the live server feeds `voting`, `clue` and `ghost`; `onSubmit` locks the vote in. */
export default function EmergencyMeeting({ zone, round, teamId, clue, clueAt = '22:00', voting, ghost, locksAt = '29:00', onSubmit }) {
  return (
    <div className="flex flex-col gap-5">
      <MeetingHeader zone={zone} round={round} locksAt={locksAt} />
      <Transmission clue={clue} clueAt={clueAt} round={round} />
      {ghost ? <GhostPanel teamId={teamId} /> : voting.open ? <Ballot voting={voting} locksAt={locksAt} onSubmit={onSubmit} /> : <Closed mine={voting.mine} />}
    </div>
  )
}

function MeetingHeader({ zone, round, locksAt }) {
  return (
    <header className="hull relative overflow-hidden px-5 pb-4 pt-6">
      <div className="hazard-red absolute inset-x-0 top-0 h-2.5" />
      <div className="flex items-center justify-between gap-3">
        <div>
          <div className="text-xs font-extrabold uppercase tracking-[.18em] text-coral">Zone {zone} · round {round}</div>
          <h2 className="outlined m-0 text-[30px] leading-none">Emergency meeting</h2>
        </div>
        <div className="screen px-3 py-1.5 text-center">
          <div className="text-[10px] font-extrabold uppercase tracking-widest text-muted">Votes lock</div>
          <Mono className="text-xl font-bold text-[#ff8a8a]">{locksAt}</Mono>
        </div>
      </div>
    </header>
  )
}

/** The clue: a note pinned to the board, not an info card. Whispers and smear tips hang under it. */
function Transmission({ clue, clueAt, round }) {
  if (!clue) {
    return (
      <section className="screen px-5 py-4" aria-label="Clue">
        <div className="text-xs font-extrabold uppercase tracking-widest text-muted">Incoming transmission</div>
        <div className="mt-1 font-display text-xl">Nothing on the board yet. The clue lands at <Mono className="font-bold text-cyan">{clueAt}</Mono>, after your moderator approves it.</div>
      </section>
    )
  }
  return (
    <section aria-label="Clue" className="paper relative -rotate-[0.6deg] px-5 pb-5 pt-7">
      <span className="absolute -top-3 left-1/2 h-6 w-6 -translate-x-1/2 rounded-full border-[3px] border-outline bg-[#e03232]" style={{ boxShadow: '0 3px 0 #04050c, inset 3px 3px 0 rgba(255,255,255,.35)' }} aria-hidden="true" />
      <div className="flex flex-wrap justify-between gap-x-3 text-[11px] font-extrabold uppercase tracking-widest text-[#475a85]">
        <span>Transmission · round {clue.round ?? round}</span><span>Approved by your moderator</span>
      </div>
      <p className="m-0 mt-2 font-display text-[23px] font-medium leading-snug">{clue.text}</p>
      {clue.notes.length > 0 && (
        <ul className="m-0 mt-3 flex list-none flex-col gap-2 p-0">
          {clue.notes.map((n, i) => (
            <li key={i} className={`rounded-[12px] px-3 py-2 text-sm font-bold ${n.kind === 'smear' ? 'border-[3px] border-dashed border-[#b2842a] bg-[#f4e7b8]' : 'border-[3px] border-outline bg-[#d6c8f2]'}`}>
              <span className="block text-[10px] font-extrabold uppercase tracking-widest text-[#4a3a7a]">{n.kind === 'smear' ? 'Unverified tip, treat with care' : 'Ghost whisper, screened'}</span>{n.text}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

function Sticker() {
  return <span className="pop absolute -right-2 -top-3 rotate-6 rounded-[8px] border-[3px] border-outline bg-[#ffd23f] px-2 py-0.5 font-display text-xs font-bold tracking-wider text-[#2b2204]" style={{ boxShadow: '0 2px 0 #04050c' }}>VOTED</span>
}

function Ballot({ voting, locksAt, onSubmit }) {
  const { candidates, mine, modules, windows } = voting
  const [pick, setPick] = useState(undefined) // undefined: nothing chosen yet, 'skip', or a team id
  const [mod, setMod] = useState('')
  const [win, setWin] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => { if (mine) { setPick(mine.target ?? 'skip'); setMod(mine.module || ''); setWin(mine.window ? String(mine.window) : '') } }, [mine?.target, mine?.module, mine?.window])
  const lock = async () => { setBusy(true); try { await onSubmit({ target: pick === 'skip' ? null : pick, module: mod || null, window: win ? Number(win) : null }) } finally { setBusy(false) } }
  const label = pick && pick !== 'skip' ? `Lock my vote: ${pick}` : pick === 'skip' ? 'Lock my vote: Skip' : 'Lock my vote'
  return (
    <>
      <section className="hull px-4 pb-5 pt-6" aria-label="Cast your vote">
        <h3 className="outlined m-0 text-2xl">Who is the Impostor?</h3>
        <p className="m-0 mt-1 text-sm font-bold text-muted">Most votes wins if it holds at least a third of the valid votes. A tie ejects nobody.</p>
        <div className="mt-4 grid grid-cols-2 gap-3">
          {candidates.map((c) => {
            const on = pick === c.id
            return (
              <button key={c.id} type="button" aria-pressed={on} onClick={() => setPick(c.id)} data-candidate
                className={`paper relative flex min-h-[64px] items-center gap-2.5 px-2.5 py-2 text-left transition-transform ${on ? '-translate-y-1' : ''}`}
                style={on ? { outline: '4px solid #ffd23f', outlineOffset: 2 } : undefined}>
                <span className={on ? 'pop shrink-0' : 'shrink-0'}><Crew id={c.id} size={on ? 46 : 42} /></span>
                <span className="min-w-0"><Mono className="block text-[15px] font-bold leading-tight">{c.id}</Mono><span className="block truncate text-[13px] font-extrabold leading-tight text-[#3b4a6e]">{c.name}</span></span>
                {on && <Sticker />}
              </button>
            )
          })}
        </div>
        <button type="button" aria-pressed={pick === 'skip'} onClick={() => setPick('skip')}
          className={`relative mt-3 flex min-h-[56px] w-full items-center justify-between gap-3 rounded-[14px] border-[3px] border-dashed px-4 text-left ${pick === 'skip' ? 'border-[#ffd23f] bg-[#4a3f18]' : 'border-[#6c7aa3] bg-[#1a2136]'}`}>
          <span><span className="block font-display text-lg font-semibold">Skip</span><span className="block text-xs font-bold text-muted">counts as a vote, cannot eject</span></span>
          {pick === 'skip' && <Sticker />}
        </button>
        <div className="mt-5 border-t-[3px] border-dashed border-[#0b0f1f] pt-4">
          <div className="mb-2 font-display text-lg font-semibold">Evidence <span className="text-sm font-bold text-muted">(optional)</span></div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Module"><select className={inputClass} value={mod} onChange={(e) => setMod(e.target.value)}><option value="">Not sure</option>{modules.map((m) => <option key={m}>{m}</option>)}</select></Field>
            <Field label="Drop window"><select className={inputClass} value={win} onChange={(e) => setWin(e.target.value)}><option value="">Not sure</option>{windows.map((w) => <option key={w.id} value={w.id}>{w.label}</option>)}</select></Field>
          </div>
          <p className="m-0 mt-3 text-xs font-bold text-muted">A correct suspect earns +20, plus +5 when your module and window match.</p>
        </div>
      </section>
      <div className="sticky bottom-3 z-10 flex flex-col gap-1.5 rounded-[18px] border-[3px] border-outline bg-[#171d30] p-3" style={{ boxShadow: '0 5px 0 #04050c' }}>
        <Btn disabled={pick === undefined || busy} onClick={lock} className="w-full !min-h-[52px] text-lg">{label}</Btn>
        <div className="text-center text-xs font-extrabold uppercase tracking-wider text-muted">{mine ? `Your vote is in. Change it until ${locksAt}` : `You can change it until ${locksAt}`}</div>
      </div>
    </>
  )
}

function Closed({ mine }) {
  return (
    <section className="hull flex items-center gap-4 px-5 py-5">
      {mine?.target ? <Crew id={mine.target} size={56} /> : <span className="grid h-14 w-14 shrink-0 place-items-center rounded-full border-[3px] border-dashed border-[#6c7aa3] font-display text-sm text-muted">skip</span>}
      <div>
        <div className="font-display text-xl font-semibold">{mine ? `Your vote is in: ${mine.target || 'Skip'}` : 'The ballot box is shut'}</div>
        <div className="text-sm font-bold text-muted">{mine ? 'The tally runs when the vote locks.' : 'Voting opens at 27:30 and locks at 29:00.'}</div>
      </div>
    </section>
  )
}

function GhostPanel({ teamId }) {
  return (
    <section className="hull hull-alarm flex items-center gap-4 px-5 py-5">
      <Crew id={teamId} size={56} out />
      <div>
        <div className="outlined text-xl">You were ejected</div>
        <div className="text-sm font-bold text-[#f6d0d4]">Ejected teams cannot vote. You can still fix bugs for half points and post one whisper a round.</div>
      </div>
    </section>
  )
}
