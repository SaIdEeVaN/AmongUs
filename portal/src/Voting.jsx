import { useEffect, useState } from 'react'
import { Scene } from './art.jsx'
import { Crew } from './crew.jsx'
import { Whisper } from './play.jsx'
import { Link } from './router.jsx'
import { Chip, Icon, Mono } from './ui.jsx'
import { api, mmss } from './api.js'
import { audio } from './audio.js'

const fromMine = (mine) => ({ pick: mine ? mine.target ?? 'skip' : null, mod: mine?.module ?? '', win: mine?.window != null ? String(mine.window) : '' })
const label = (pick) => pick === 'skip' ? 'Skip' : pick

function Card({ team, picked, saved, onPick, locked, busy, ejected = false }) {
  const body = (
    <>
      {(picked || saved) && (
        <span className={`absolute -top-2 right-2 z-10 rounded-md px-2 py-0.5 text-[.65rem] font-extrabold uppercase tracking-wider text-ground ${saved ? 'bg-mint' : 'bg-amber'}`}>
          {saved ? 'Saved' : 'Selected'}
        </span>
      )}
      <span aria-hidden="true"><Crew id={team.id} size={60} out={ejected} /></span>
      <span className="flex min-w-0 flex-col gap-0.5 [overflow-wrap:anywhere]">
        <Mono className="text-xs font-bold text-cyan">{team.id}</Mono>
        <span className="font-display text-base font-bold leading-tight">{team.name}</span>
        {ejected
          ? <span className="text-xs font-extrabold uppercase tracking-wider text-coral">Ejected</span>
          : <span className="text-xs font-bold text-muted">{team.members?.join(' & ')}</span>}
      </span>
    </>
  )
  const style = picked ? 'border-amber bg-[#2b1d09]/95 shadow-[0_0_20px_rgba(255,200,61,.22)]' : 'border-white/15 bg-[#07101f]/95'
  const cls = `relative flex min-w-0 scroll-mb-52 scroll-mt-20 flex-col items-center justify-center gap-1 rounded-2xl border px-2 py-3 text-center sm:flex-row sm:justify-start sm:gap-3 sm:p-4 sm:text-left ${style}`
  if (locked || ejected) return <div className={cls}>{body}</div>
  return <button type="button" aria-pressed={picked} disabled={busy} onClick={() => onPick(team.id)} className={`${cls} transition-colors hover:border-cyan`}>{body}</button>
}

function Pick({ legend, name, options, value, onChange, disabled }) {
  return (
    <fieldset disabled={disabled} className="m-0 flex min-w-0 flex-col border-0 p-0">
      <legend className="mb-2 p-0 text-[.7rem] font-extrabold uppercase tracking-[.16em] text-muted">{legend}</legend>
      <div className="flex flex-wrap gap-2">
        {options.map((o) => (
          <label key={o.value} className="relative cursor-pointer">
            <input type="radio" name={name} value={o.value} checked={value === o.value} onChange={() => onChange(o.value)} className="peer sr-only scroll-mb-60" />
            <span className="inline-flex min-h-11 items-center rounded-lg border border-white/15 bg-black/30 px-3 font-display text-sm font-semibold peer-checked:border-amber peer-checked:bg-amber/15 peer-checked:text-amber peer-focus-visible:outline-3 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-cyan">{o.label}</span>
          </label>
        ))}
      </div>
    </fieldset>
  )
}

function Ballot({ state, open, lockAt, toast }) {
  const { mine, candidates = [], ghosts = [], modules = [], windows = [] } = state.voting
  const [edits, setEdits] = useState(null)
  const [receipt, setReceipt] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  // A successful POST can arrive before the live refresh. Keep its receipt until the shared ballot changes.
  useEffect(() => { setReceipt(null) }, [mine?.target, mine?.module, mine?.window])
  const saved = receipt || fromMine(mine)
  const draft = open && edits ? edits : saved
  const unchanged = saved.pick === draft.pick && saved.mod === draft.mod && saved.win === draft.win
  const set = (key) => (value) => {
    setEdits({ ...draft, [key]: value })
    setError('')
    if (key === 'pick') audio.play('blip')
  }
  const save = async () => {
    if (!open || busy || !draft.pick || unchanged) return
    setBusy(true)
    setError('')
    try {
      await api('/api/vote', { method: 'POST', body: { target: draft.pick === 'skip' ? null : draft.pick, module: draft.mod || null, window: draft.win ? Number(draft.win) : null } })
      setReceipt(draft)
      setEdits(null)
      audio.play('vote')
      toast(`Your team voted for ${label(draft.pick)}. You can change it until ${mmss(lockAt)}.`, 'ok', 'BALLOT SAVED')
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <section aria-labelledby="ballot-title" className="flex flex-col gap-4">
      <h2 id="ballot-title" className="sr-only">{open ? 'Cast your vote' : 'Zone teams'}</h2>
      {!open && saved.pick && !state.team.ghost && (
        <div className="hull flex flex-wrap items-center gap-3 p-4 text-sm font-bold">
          <span>Your vote</span><Chip tone="mint">{label(saved.pick)}</Chip>
          <span className="text-muted">Module · {saved.mod || 'Not sure'}</span>
          <span className="text-muted">Window · {windows.find((w) => String(w.id) === saved.win)?.label ?? 'Not sure'}</span>
        </div>
      )}
      <div role="group" aria-labelledby="ballot-title" className="grid grid-cols-2 gap-x-2.5 gap-y-4 md:grid-cols-3 lg:grid-cols-4 lg:gap-4">
        {candidates.map((t) => <Card key={t.id} team={t} picked={draft.pick === t.id} saved={saved.pick === t.id} onPick={set('pick')} busy={busy} locked={!open} />)}
        {ghosts.filter((g) => g.id !== state.team.id).map((g) => <Card key={g.id} team={g} ejected />)}
      </div>

      {open && (
        <>
          <details className="hull group scroll-mb-52 p-4">
            <summary className="flex cursor-pointer min-h-11 list-none items-center gap-2 font-display font-bold text-cyan">
              <Icon name="eye" size={18} />Evidence <span className="text-sm text-muted">Optional · +5 pts</span>
              <Icon name="chevron" className="ml-auto rotate-180 group-open:rotate-0" />
            </summary>
            <div className="mt-4 flex flex-col gap-4">
              <Pick disabled={busy} legend="Module you suspect" name="module" value={draft.mod} onChange={set('mod')} options={[{ value: '', label: 'Not sure' }, ...modules.map((m) => ({ value: m, label: m }))]} />
              <Pick disabled={busy} legend="Drop window" name="window" value={draft.win} onChange={set('win')} options={[{ value: '', label: 'Not sure' }, ...windows.map((w) => ({ value: String(w.id), label: w.label }))]} />
              <p className="m-0 text-sm font-semibold text-muted">A correct suspect earns <strong className="text-ink">20 points</strong>. Get both the module and window right for <strong className="text-ink">5 more</strong>.</p>
            </div>
          </details>
          <div className="sticky bottom-[calc(4rem+env(safe-area-inset-bottom))] z-10 flex flex-col gap-2 rounded-2xl border border-red/40 bg-[#0a080e] p-3 shadow-[0_-10px_30px_rgba(0,0,0,.5)] md:bottom-3 md:flex-row md:items-center md:justify-between md:gap-4">
            <div>
              <p className="m-0 text-center text-sm font-bold text-muted md:text-left" role="status">
                {saved.pick
                  ? <><span className="text-mint">Saved · {label(saved.pick)}</span>{unchanged ? ` · Editable until ${mmss(lockAt)}` : ' · Unsaved changes'}</>
                  : draft.pick ? <span className="text-amber">Selected · {label(draft.pick)} · Unsaved</span> : 'Choose a team or Skip, then save.'}
              </p>
              {error && <p role="alert" className="m-0 text-sm font-bold text-coral">{error}</p>}
            </div>
            <div className="flex gap-2">
              <button type="button" disabled={busy} aria-pressed={draft.pick === 'skip'} onClick={() => set('pick')('skip')} className={`btn shrink-0 !px-3 ${draft.pick === 'skip' ? 'btn-yellow' : 'btn-ghost'}`}><Icon name="x" size={14} />Skip</button>
              <button type="button" onClick={save} disabled={busy || !draft.pick || unchanged} className="btn btn-primary min-w-0 flex-1 !min-h-12 !px-3 md:min-w-52">
                {busy ? 'Saving…' : unchanged && saved.pick ? 'Vote saved' : draft.pick ? `Save vote · ${label(draft.pick)}` : 'Save vote'}
              </button>
            </div>
          </div>
        </>
      )}
    </section>
  )
}

export default function Voting({ state, rt, toast }) {
  const { event: ev, team, voting, resolution } = state
  const { turnout = { cast: 0, eligible: 0 } } = voting
  const opensAt = ev.voting_at ?? 1650
  const lockAt = ev.voting_lock ?? 1740
  const open = voting.open && !team.ghost && ev.status === 'running' && rt < lockAt
  const pct = turnout.eligible ? Math.round((turnout.cast / turnout.eligible) * 100) : 0
  const next = ev.status === 'running' && rt < opensAt
  return (
    <>
      <Scene variant="meeting" dim />
      <div className="relative mx-auto flex w-full max-w-6xl flex-col gap-5">
        <header className="hull hull-alarm flex flex-col gap-3 p-4 sm:px-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex min-w-0 items-center gap-4">
              <span className="hidden size-12 shrink-0 place-items-center rounded-xl border border-red/60 text-red sm:grid"><Icon name="alert" size={26} /></span>
              <div>
                <div className="kicker !text-coral">Emergency meeting{team.zone ? ` · Zone ${team.zone}` : ''}</div>
                <h1 className="title mt-1 text-4xl sm:text-5xl"><span className="skew">Voting{ev.round ? ` · Round ${ev.round}` : ''}</span></h1>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {open && <div className="flex items-center gap-2 rounded-lg border border-white/15 bg-black/40 px-3 py-1"><Icon name="clock" size={16} className="text-coral" /><span className="text-xs font-bold">Locks in</span><span className="digits text-xl" role="timer">{mmss(Math.ceil(lockAt - rt))}</span></div>}
              {!!turnout.eligible && <Chip tone="cyan">{turnout.cast}/{turnout.eligible} voted</Chip>}
            </div>
          </div>
          {!!turnout.eligible && <div className="taskbar" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label="Turnout"><i style={{ width: `${pct}%` }} /></div>}
          <details className="group text-sm text-muted">
            <summary className="flex cursor-pointer min-h-11 list-none items-center gap-2 font-bold text-ink">
              Voting rules <Icon name="chevron" size={16} className="rotate-180 group-open:rotate-0" />
              {open && <span className="ml-auto text-xs text-muted">Edit until {mmss(lockAt)}</span>}
            </summary>
            <p className="mb-0 mt-2">Each active team has one vote. The leader needs at least a third of all valid votes for ejection. A tie or a Skip win ejects nobody. You can change your vote until it locks.</p>
          </details>
        </header>
        {team.ghost ? (
          <section className="hull hull-alarm flex items-center gap-4 p-5" aria-labelledby="ejected-title">
            <Crew id={team.id} size={64} out title="" />
            <div><h2 id="ejected-title" className="title text-4xl"><span className="skew">EJECTED</span></h2><p className="m-0 text-sm font-semibold text-muted">Your team cannot vote. You can still fix bugs for half points and post one whisper a round.</p></div>
          </section>
        ) : !open && (
          <p className="m-0 rounded-lg border border-amber/40 bg-[#3a2c08]/90 px-4 py-3 text-sm font-bold text-[#ffd873]" role="status">
            {!ev.round ? 'The first ballot opens in round 1.' : next ? `Voting opens at ${mmss(opensAt)} on the round clock.` : rt < lockAt && ev.status === 'running' ? 'Waiting for the ballot to open…' : 'Voting has closed for this round.'}
          </p>
        )}
        {resolution && <Link to="/result" className="btn btn-primary mx-auto inline-flex items-center gap-2 !min-h-12 !px-8 no-underline">See the result <Icon name="arrow" size={16} /></Link>}
        <Ballot key={`${team.id}-${ev.round}`} state={state} open={open} lockAt={lockAt} toast={toast} />
        {team.ghost && <div className="[&_input]:min-w-0"><Whisper toast={toast} /></div>}
      </div>
    </>
  )
}
