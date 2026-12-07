import { useEffect, useState } from 'react'
import { Crew } from './crew.jsx'
import { ClueBoard } from './ClueBoard.jsx'

const LIFT = 'shadow-[0_4px_0_var(--color-outline)]'
const PICKED = 'bg-gold shadow-[0_4px_0_var(--color-outline),inset_0_0_0_3px_var(--color-amber)] -translate-y-0.5'
const PRESS = 'transition-transform duration-75 active:translate-y-[3px] motion-reduce:transition-none'

export default function EmergencyMeeting({ zone, round, teamId, clue, clueAt = '22:00', voting, ghost, locksAt = '29:00', onSubmit }) {
  return (
    <div className="flex flex-col gap-6">
      <header className="hull hull-alarm flex items-end justify-between gap-3 overflow-hidden px-4 pb-4 pt-7">
        <div aria-hidden="true" className="hazard-red absolute inset-x-0 top-0 h-3 border-b-[3px] border-outline" />
        <div className="flex flex-col gap-1.5">
          <p className="m-0 text-xs font-extrabold uppercase tracking-wider text-coral">Zone {zone} · Round {round}</p>
          <h1 className="outlined m-0 text-3xl leading-none text-balance">Emergency meeting</h1>
        </div>
        <p className="screen m-0 flex shrink-0 flex-col items-center px-3 py-1.5">
          <span className="text-[11px] font-extrabold uppercase tracking-wider text-muted">Vote locks</span>
          <time className="font-mono text-2xl leading-tight text-amber">{locksAt}</time>
        </p>
      </header>

      <ClueBoard zone={zone} round={round} clue={clue} clueAt={clueAt} />

      {ghost ? <Ejected teamId={teamId} /> : voting.open ? <Ballot voting={voting} locksAt={locksAt} onSubmit={onSubmit} /> : <Closed voting={voting} />}
    </div>
  )
}

function Sticker() {
  return (
    <span aria-hidden="true" className={`pop absolute -right-1.5 -top-3 z-10 rotate-[8deg] rounded-[14px] border-[3px] border-outline bg-amber px-2 font-display text-sm font-bold tracking-wider text-gold ${LIFT}`}>
      VOTED
    </span>
  )
}

function Seat({ team, picked, onPick }) {
  return (
    <button type="button" aria-pressed={picked} onClick={() => onPick(team.id)}
      className={`relative flex min-h-[76px] items-center gap-2.5 rounded-[16px] border-[3px] border-outline p-2 text-left text-ink ${PRESS} ${picked ? PICKED : `bg-hull2 ${LIFT}`}`}>
      {picked && <Sticker />}
      <span className={`shrink-0 transition-transform motion-reduce:transition-none ${picked ? 'scale-[1.18] -rotate-6' : ''}`}>
        <Crew id={team.id} size={44} ring={picked ? '#ffd23f' : null} title="" />
      </span>
      <span className="flex min-w-0 flex-col">
        <span className="font-display text-[15px] font-semibold leading-tight">{team.name}</span>
        <span className="font-mono text-xs text-muted">{team.id}</span>
      </span>
    </button>
  )
}

function SkipSeat({ picked, onPick }) {
  return (
    <button type="button" aria-pressed={picked} onClick={() => onPick('skip')}
      className={`relative col-span-2 flex min-h-16 items-center gap-3 rounded-[16px] border-[3px] px-3 text-left text-ink ${PRESS} ${picked ? `border-solid border-outline ${PICKED}` : 'border-dashed border-rim bg-ground'}`}>
      {picked && <Sticker />}
      <span aria-hidden="true" className="relative grid size-11 shrink-0 place-items-center rounded-full border-[3px] border-dashed border-rim">
        <span className="h-[3px] w-7 -rotate-45 rounded-full bg-rim" />
      </span>
      <span className="flex flex-col">
        <span className="font-display text-xl font-semibold leading-none tracking-wide">Skip</span>
        <span className="text-sm text-muted">Counts as a vote. Cannot eject anyone.</span>
      </span>
    </button>
  )
}

function Pick({ legend, name, options, value, onChange }) {
  return (
    <fieldset className="m-0 flex min-w-0 flex-col border-0 p-0">
      <legend className="mb-2 p-0 text-xs font-extrabold uppercase tracking-wider text-muted">{legend}</legend>
      <div className="flex flex-wrap gap-2">
        {options.map((o) => (
          <label key={o.value} className="cursor-pointer">
            <input type="radio" name={name} value={o.value} checked={value === o.value} onChange={() => onChange(o.value)} className="peer sr-only" />
            <span className="inline-flex min-h-11 items-center rounded-[14px] border-[3px] border-outline bg-ground px-3 font-display text-sm font-medium shadow-[inset_0_3px_0_rgba(0,0,0,.35)] peer-checked:-translate-y-0.5 peer-checked:bg-amber peer-checked:text-gold peer-checked:shadow-[0_4px_0_var(--color-outline)] peer-focus-visible:outline-3 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-cyan">
              {o.label}
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  )
}

const fromMine = (mine) => ({
  pick: mine ? mine.target ?? 'skip' : null,
  mod: mine?.module ?? '',
  win: mine?.window != null ? String(mine.window) : '',
})

function Ballot({ voting, locksAt, onSubmit }) {
  const { mine, candidates, modules, windows } = voting
  const [draft, setDraft] = useState(() => fromMine(mine))
  useEffect(() => { if (mine) setDraft(fromMine(mine)) }, [mine?.target, mine?.module, mine?.window])
  const set = (key) => (value) => setDraft((d) => ({ ...d, [key]: value }))

  const saved = fromMine(mine)
  const unchanged = mine && saved.pick === draft.pick && saved.mod === draft.mod && saved.win === draft.win
  const pickLabel = draft.pick === 'skip' ? 'Skip' : draft.pick
  const lock = () => onSubmit({ target: draft.pick === 'skip' ? null : draft.pick, module: draft.mod || null, window: draft.win ? Number(draft.win) : null })

  return (
    <section aria-labelledby="ballot-title" className="flex flex-col gap-5">
      <div className="flex flex-col gap-1 px-1">
        <h2 id="ballot-title" className="m-0 font-display text-2xl font-semibold">Cast your vote</h2>
        <p className="m-0 text-sm leading-relaxed text-muted text-pretty">
          Most votes ejects, if it holds at least a third of the valid votes. A tie ejects nobody.
        </p>
      </div>

      <div role="group" aria-labelledby="ballot-title" className="grid grid-cols-2 gap-x-2.5 gap-y-3.5">
        {candidates.map((t) => <Seat key={t.id} team={t} picked={draft.pick === t.id} onPick={set('pick')} />)}
        <SkipSeat picked={draft.pick === 'skip'} onPick={set('pick')} />
      </div>

      <section aria-labelledby="evidence-title" className="hull flex flex-col gap-4 px-4 pb-5 pt-4">
        <div className="flex items-baseline justify-between gap-2 pl-4 pr-6">
          <h3 id="evidence-title" className="m-0 font-display text-lg font-semibold">Evidence</h3>
          <span className="text-xs font-extrabold uppercase tracking-wider text-muted">Optional</span>
        </div>
        <Pick legend="Module you suspect" name="module" value={draft.mod} onChange={set('mod')}
          options={[{ value: '', label: 'Not sure' }, ...modules.map((m) => ({ value: m, label: m }))]} />
        <Pick legend="Drop window" name="window" value={draft.win} onChange={set('win')}
          options={[{ value: '', label: 'Not sure' }, ...windows.map((w) => ({ value: String(w.id), label: w.label }))]} />
        <p className="m-0 text-sm leading-relaxed text-muted">
          Correct suspect <strong className="text-ink">+20</strong>. Module and window both match <strong className="text-ink">+5</strong> more.
        </p>
      </section>

      <div className="sticky bottom-0 z-10 flex flex-col gap-2 rounded-t-[18px] border-[3px] border-b-0 border-outline bg-ground px-3 pb-4 pt-3">
        <p className="m-0 text-center text-sm text-muted" aria-live="polite">
          {mine
            ? <>Your vote is in: <span className="font-mono text-ink">{mine.target ?? 'Skip'}</span>. Change it until <span className="font-mono text-amber">{locksAt}</span>.</>
            : <>Pick one seat or Skip. Locks at <span className="font-mono text-amber">{locksAt}</span>.</>}
        </p>
        <button type="button" onClick={lock} disabled={!draft.pick || unchanged}
          className="btn btn-primary min-h-16! w-full text-xl! font-bold!">
          {unchanged ? `Locked: ${pickLabel}` : draft.pick ? `Lock my vote: ${pickLabel}` : 'Lock my vote'}
        </button>
      </div>
    </section>
  )
}

function Closed({ voting }) {
  const { mine, candidates, modules, windows } = voting
  const target = mine?.target ? candidates.find((c) => c.id === mine.target) : null
  const windowLabel = windows.find((w) => w.id === mine?.window)?.label
  return (
    <section aria-labelledby="closed-title" className="hull flex flex-col gap-4 overflow-hidden px-4 pb-5 pt-8">
      <div aria-hidden="true" className="hazard absolute inset-x-0 top-0 h-3 border-b-[3px] border-outline" />
      <h2 id="closed-title" className="m-0 font-display text-xl font-semibold">
        {mine ? 'Your vote is in' : 'The vote form is not open right now'}
      </h2>
      {mine && (
        <div className="relative flex items-center gap-3 rounded-[16px] border-[3px] border-outline bg-gold p-3 shadow-[inset_0_0_0_3px_var(--color-amber)]">
          <Sticker />
          {target
            ? <Crew id={target.id} size={52} ring="#ffd23f" title="" />
            : <span aria-hidden="true" className="size-[52px] shrink-0 rounded-full border-[3px] border-dashed border-rim" />}
          <span className="flex flex-col">
            <span className="font-display text-lg font-semibold leading-tight">{target ? target.name : 'Skip'}</span>
            {target && <span className="font-mono text-xs text-muted">{target.id}</span>}
          </span>
        </div>
      )}
      {mine && (
        <dl className="m-0 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
          <dt className="text-muted">Module</dt><dd className="m-0">{modules.includes(mine.module) ? mine.module : 'Not sure'}</dd>
          <dt className="text-muted">Drop window</dt><dd className="m-0">{windowLabel ?? 'Not sure'}</dd>
        </dl>
      )}
    </section>
  )
}

function Ejected({ teamId }) {
  return (
    <section aria-labelledby="ejected-title" className="hull hull-alarm flex flex-col gap-3 overflow-hidden px-4 pb-5 pt-8">
      <div aria-hidden="true" className="hazard-red absolute inset-x-0 top-0 h-3 border-b-[3px] border-outline" />
      <div className="flex items-center gap-3"><Crew id={teamId} size={56} out title="" /><h2 id="ejected-title" className="outlined m-0 text-3xl">Ejected</h2></div>
      <p className="m-0 font-display text-lg font-medium">Your team cannot vote.</p>
      <p className="m-0 text-sm leading-relaxed text-muted text-pretty">
        You can still fix bugs for half points and post one whisper a round.
      </p>
    </section>
  )
}
