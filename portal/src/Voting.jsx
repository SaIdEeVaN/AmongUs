import { useEffect, useState } from 'react'
import { Scene } from './art.jsx'
import { Crew } from './crew.jsx'
import { Whisper } from './play.jsx'
import { Link } from './router.jsx'
import { Chip, Icon, Mono } from './ui.jsx'
import { api, mmss } from './api.js'
import { audio } from './audio.js'

const fromMine = (mine) => ({ pick: mine ? mine.target ?? 'skip' : null, mod: mine?.module ?? '', win: mine?.window != null ? String(mine.window) : '' })

function Sticker() {
  return <span aria-hidden="true" className="pop absolute -right-2 -top-3 z-10 rotate-[8deg] rounded-md border border-[#ffe9a8]/70 bg-amber px-2 py-0.5 font-title text-sm tracking-wider text-[#2b1d00] shadow-[0_0_14px_rgba(255,200,61,.5)]">VOTED</span>
}

function Card({ team, picked, onPick, locked }) {
  const body = (
    <>
      {picked && <Sticker />}
      <Crew id={team.id} size={76} className={picked ? 'scale-110 transition-transform' : ''} title="" />
      <span className="mt-1 font-mono text-xs font-bold text-cyan">{team.id}</span>
      <span className="font-display text-[1.02rem] font-bold leading-tight">{team.name}</span>
      <span className="text-xs font-bold text-muted">{team.members?.join(' & ') || ''}</span>
    </>
  )
  const cls = `relative flex min-h-[10.5rem] flex-col items-center justify-center gap-0.5 rounded-2xl border p-3 text-center transition-all ${picked ? 'border-red/80 bg-[#2a0a10]/90 shadow-[0_0_30px_rgba(255,59,59,.4)] -translate-y-0.5' : 'border-white/10 bg-[#07101f]/90 hover:border-cyan/60'}`
  if (locked) return <div className={`${cls} ${picked ? '' : 'opacity-90'}`}>{body}</div>
  return <button type="button" aria-pressed={picked} onClick={() => onPick(team.id)} className={cls}>{body}</button>
}

function Pick({ legend, name, options, value, onChange }) {
  return (
    <fieldset className="m-0 flex min-w-0 flex-col border-0 p-0">
      <legend className="mb-2 p-0 text-[.66rem] font-extrabold uppercase tracking-[.16em] text-muted">{legend}</legend>
      <div className="flex flex-wrap gap-2">
        {options.map((o) => (
          <label key={o.value} className="cursor-pointer">
            <input type="radio" name={name} value={o.value} checked={value === o.value} onChange={() => onChange(o.value)} className="peer sr-only" />
            <span className="inline-flex min-h-10 items-center rounded-lg border border-white/15 bg-black/30 px-3 font-display text-sm font-semibold peer-checked:border-amber peer-checked:bg-amber/15 peer-checked:text-amber peer-focus-visible:outline-3 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-cyan">{o.label}</span>
          </label>
        ))}
      </div>
    </fieldset>
  )
}

export default function Voting({ state, rt, toast }) {
  const ev = state.event
  const { voting, resolution } = state
  const { mine, candidates = [], ghosts = [], modules = [], windows = [], turnout = { cast: 0, eligible: 0 } } = voting
  const [draft, setDraft] = useState(() => fromMine(mine))
  const [busy, setBusy] = useState(false)
  useEffect(() => { if (mine) setDraft(fromMine(mine)) }, [mine?.target, mine?.module, mine?.window])
  const set = (key) => (value) => { setDraft((d) => ({ ...d, [key]: value })); if (key === 'pick') audio.play('blip') }
  const saved = fromMine(mine)
  const unchanged = !!mine && saved.pick === draft.pick && saved.mod === draft.mod && saved.win === draft.win
  const pickLabel = draft.pick === 'skip' ? 'Skip' : draft.pick
  const open = voting.open
  const lockIn = (ev.voting_lock || 1740) - rt
  const pct = turnout.eligible ? Math.round((turnout.cast / turnout.eligible) * 100) : 0
  const lock = async () => {
    setBusy(true)
    try { await api('/api/vote', { method: 'POST', body: { target: draft.pick === 'skip' ? null : draft.pick, module: draft.mod || null, window: draft.win ? Number(draft.win) : null } }); audio.play('vote'); toast(`Vote locked in: ${pickLabel}. You can change it until ${mmss(ev.voting_lock || 1740)}.`, 'ok', 'BALLOT SAVED') }
    catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  const phaseNote = rt < (ev.voting_at || 1650) ? `The ballot opens at ${mmss(ev.voting_at || 1650)}.` : ''
  return (
    <>
      <Scene variant="meeting" dim />
      <div className="relative mx-auto flex w-full max-w-6xl flex-col gap-5 pb-28">
        <header className="hull hull-alarm flex flex-wrap items-center justify-between gap-4 px-5 py-4">
          <div className="flex items-center gap-4"><span className="grid size-12 place-items-center rounded-xl border border-red/60 text-red"><Icon name="alert" size={26} /></span>
            <div><div className="kicker !text-coral">Screen 10 · Emergency zone meeting</div><h1 className="title mt-1 text-4xl sm:text-5xl"><span className="skew">{ev.round ? `VOTING — ROUND ${ev.round} (ZONE ${state.team.zone})` : 'EMERGENCY MEETING'}</span></h1></div></div>
          <div className="flex items-center gap-3">
            {open && <div className="flex items-center gap-2 rounded-lg border border-white/15 bg-black/40 px-3 py-2"><span className="text-[.62rem] font-extrabold uppercase tracking-wider text-muted">Vote locks</span><span className="digits text-xl">{mmss(lockIn)}</span></div>}
            <Chip tone="cyan">{turnout.cast}/{turnout.eligible} voted</Chip>
          </div>
        </header>

        <section className="hull flex flex-col gap-3 p-4" aria-label="Protocol">
          <p className="m-0 text-sm font-semibold leading-relaxed text-muted"><strong className="text-ink">Protocol:</strong> one vote per active team. The team with the most votes is ejected if it holds at least a third of the valid votes. A tie, or a Skip win, ejects nobody. You may change your vote until it locks.</p>
          <div><div className="mb-1.5 flex justify-between text-[.64rem] font-extrabold uppercase tracking-[.14em]"><span>{open ? 'Ballots cast' : 'Ballots locked'}</span><span className="text-cyan">{turnout.cast}/{turnout.eligible} ({pct}%)</span></div><div className="taskbar" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label="Turnout"><i style={{ width: `${pct}%` }} /></div></div>
        </section>

        {state.team.ghost && (
          <section className="hull hull-alarm flex items-center gap-4 p-5" aria-labelledby="ejected-title">
            <Crew id={state.team.id} size={64} out title="" />
            <div><h2 id="ejected-title" className="title text-4xl"><span className="skew">EJECTED</span></h2><p className="m-0 text-sm font-semibold text-muted">Your team cannot vote. You can still fix bugs for half points and post one whisper a round.</p></div>
          </section>
        )}

        <section aria-labelledby="ballot-title" className="flex flex-col gap-4">
          <h2 id="ballot-title" className="sr-only">Cast your vote</h2>
          {!open && phaseNote && <p className="m-0 rounded-lg border border-amber/40 bg-[#3a2c08]/80 px-4 py-2 text-sm font-bold text-[#ffd873]" role="status">{phaseNote}</p>}
          {candidates.length === 0 && ghosts.length === 0 && <p className="hull m-0 p-6 text-sm font-semibold text-muted">There is no meeting yet. The first ballot opens in round 1.</p>}
          <div role="group" aria-labelledby="ballot-title" className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-4">
            {candidates.map((t) => <Card key={t.id} team={t} picked={draft.pick === t.id || (!open && mine?.target === t.id)} onPick={set('pick')} locked={!open || state.team.ghost} />)}
            {ghosts.filter((g) => g.id !== state.team.id).map((g) => (
              <div key={g.id} className="relative flex min-h-[10.5rem] flex-col items-center justify-center gap-0.5 rounded-2xl border border-white/10 bg-black/40 p-3 text-center opacity-60">
                <Crew id={g.id} size={76} out title="" /><span className="mt-1 font-mono text-xs font-bold text-muted">{g.id}</span><span className="font-display font-bold">{g.name}</span><span className="text-[.62rem] font-extrabold uppercase tracking-wider text-coral">Ejected</span>
              </div>
            ))}
          </div>

          {open && !state.team.ghost && (
            <>
              <details className="hull p-4" open={!!draft.mod || !!draft.win}>
                <summary className="cursor-pointer list-none font-display text-sm font-bold uppercase tracking-[.14em] text-cyan"><Icon name="eye" size={14} className="mr-2 inline" />Evidence <span className="ml-2 text-[.66rem] text-muted">optional, worth up to +25</span></summary>
                <div className="mt-4 flex flex-col gap-4">
                  <Pick legend="Module you suspect" name="module" value={draft.mod} onChange={set('mod')} options={[{ value: '', label: 'Not sure' }, ...modules.map((m) => ({ value: m, label: m }))]} />
                  <Pick legend="Drop window" name="window" value={draft.win} onChange={set('win')} options={[{ value: '', label: 'Not sure' }, ...windows.map((w) => ({ value: String(w.id), label: w.label }))]} />
                  <p className="m-0 text-sm font-semibold text-muted">Correct suspect <strong className="text-ink">+20</strong>. Module and window both right: <strong className="text-ink">+5</strong> more.</p>
                </div>
              </details>
              <div className="sticky bottom-16 z-10 flex flex-col gap-2 rounded-2xl border border-red/40 bg-[#0a0508]/95 p-3 shadow-[0_-10px_30px_rgba(0,0,0,.5)] md:bottom-3">
                <p className="m-0 text-center text-sm font-semibold text-muted" aria-live="polite">{mine ? <>Your vote is in: <Mono className="text-ink">{mine.target ?? 'Skip'}</Mono>. Change it until <Mono className="text-amber">{mmss(ev.voting_lock || 1740)}</Mono>.</> : <>Pick one team or Skip. Locks at <Mono className="text-amber">{mmss(ev.voting_lock || 1740)}</Mono>.</>}</p>
                <div className="flex flex-wrap gap-2">
                  <button type="button" aria-pressed={draft.pick === 'skip'} onClick={() => set('pick')('skip')} className={`btn shrink-0 sm:px-8 ${draft.pick === 'skip' ? 'btn-yellow' : 'btn-ghost'}`}><Icon name="x" size={14} />Skip<span className="hidden sm:inline"> vote</span></button>
                  <button type="button" onClick={lock} disabled={busy || !draft.pick || unchanged} className="btn btn-primary min-w-0 flex-1 !min-h-14 !text-base">{unchanged ? `Locked: ${pickLabel}` : draft.pick ? `Lock my vote: ${pickLabel}` : 'Lock my vote'}</button>
                </div>
              </div>
            </>
          )}

          {!open && mine && !state.team.ghost && (
            <section className="hull flex flex-col gap-2 p-4" aria-label="Your vote"><div className="kicker">Your vote</div>
              <div className="flex flex-wrap items-center gap-3 text-sm font-bold"><Chip tone="amber">{mine.target ?? 'Skip'}</Chip><span className="text-muted">Module: {modules.includes(mine.module) ? mine.module : 'Not sure'}</span><span className="text-muted">Window: {windows.find((w) => w.id === mine.window)?.label ?? 'Not sure'}</span></div></section>
          )}
        </section>

        {state.team.ghost && <Whisper toast={toast} />}
        {resolution && <Link to="/result" className="btn btn-primary mx-auto inline-flex items-center gap-2 !min-h-12 !px-8 no-underline">See the result <Icon name="arrow" size={16} /></Link>}
      </div>
    </>
  )
}
