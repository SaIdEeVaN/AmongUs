import { useEffect, useState } from 'react'
import { Chip, Icon, Mono } from '../ui.jsx'
import { mmss, serverNow } from '../api.js'
import { sortTests } from './results.js'

// The pieces of the Mission console. Presentational: the page decides what they show.

export const MODULES = ['accounts', 'inventory', 'shipping', 'billing', 'reports']

/** test_a_nearly_sold_out_item_is_flagged -> "A nearly sold out item is flagged" */
function humanTest(name) {
  const [base, ...rest] = String(name).split('[')
  const text = base.replace(/^test_/, '').replace(/_/g, ' ').trim()
  return (text.charAt(0).toUpperCase() + text.slice(1)) + (rest.length ? ' [' + rest.join('[') : '')
}

export function ago(ts) {
  if (!ts) return ''
  const s = Math.max(0, Math.round(serverNow() - ts))
  return s < 10 ? 'just now' : s < 90 ? `${s}s ago` : `${Math.round(s / 60)} min ago`
}

function Dot({ tone = 'muted', className = '' }) {
  const colors = { mint: 'bg-mint', coral: 'bg-coral', amber: 'bg-amber', muted: 'bg-muted/50', cyan: 'bg-cyan' }
  return <i aria-hidden="true" className={`inline-block size-2 shrink-0 rounded-full ${colors[tone]} ${className}`} />
}

export function Spinner({ className = '' }) {
  return <i aria-hidden="true" className={`inline-block size-3.5 shrink-0 animate-spin rounded-full border-2 border-current border-t-transparent ${className}`} />
}

/** The five modules as five segments: green when every visible test of it passes, red when one fails, grey before the first run. */
export function ModuleBar({ modules }) {
  return (
    <div className="grid grid-cols-5 gap-1" role="img" aria-label={MODULES.map((m) => `${m}: ${modules?.[m] ? (modules[m].failed ? 'failing' : 'passing') : 'not run'}`).join(', ')}>
      {MODULES.map((m) => {
        const r = modules?.[m]
        return <i key={m} title={m} className={`h-2 rounded-sm border ${!r ? 'border-white/15 bg-white/[.06]' : r.failed ? 'border-coral bg-coral' : 'border-mint bg-mint'}`} />
      })}
    </div>
  )
}

export function SaveBadge({ save }) {
  const [, tick] = useState(0)
  useEffect(() => { const id = setInterval(() => tick((n) => n + 1), 5000); return () => clearInterval(id) }, [])
  const map = {
    saved: ['mint', save.at ? `Saved ${ago(save.at / 1000)}` : 'Saved'],
    saving: ['cyan', 'Saving…'],
    dirty: ['amber', 'Unsaved changes'],
    error: ['coral', 'Offline: will retry'],
    conflict: ['coral', 'Needs your decision'],
    locked: ['coral', 'Locked'],
  }
  const [tone, text] = map[save.state] || map.saved
  return <span className="flex items-center gap-2 whitespace-nowrap font-mono text-[.72rem] font-bold text-muted" role="status"><Dot tone={tone} className={save.state === 'saving' ? 'animate-pulse' : ''} />{text}</span>
}

export function FileTabs({ files, active, onPick, status }) {
  return (
    <div role="tablist" aria-label="Orbit Mart files" className="flex min-w-0 flex-1 overflow-x-auto [scrollbar-width:none]">
      {files.map((f) => {
        const on = f.path === active
        return (
          <button key={f.path} role="tab" aria-selected={on} type="button" onClick={() => onPick(f.path)}
            className={`flex shrink-0 items-center gap-2 border-r border-cyan/15 px-4 py-3 font-mono text-[.78rem] font-bold transition-colors ${on ? 'bg-cyan/[.13] text-cyan shadow-[inset_0_2px_0_var(--color-cyan)]' : 'text-muted hover:bg-cyan/[.06] hover:text-ink'}`}>
            <Dot tone={status(f)} />
            {f.path.split('/').pop()}
            {f.dirty && <span className="text-amber" title="Not saved yet" aria-label="not saved yet">●</span>}
          </button>
        )
      })}
    </div>
  )
}

export function FileList({ files, active, onPick, status }) {
  const label = { coral: 'failing tests', mint: 'passing', amber: 'changed by a patch', muted: 'not run yet' }
  return (
    <div className="flex flex-col gap-1">
      {files.map((f) => {
        const tone = status(f)
        return (
          <button key={f.path} type="button" onClick={() => onPick(f.path)} aria-current={f.path === active}
            className={`flex items-center gap-2.5 rounded-lg border px-3 py-2 text-left font-mono text-[.8rem] font-bold transition-colors ${f.path === active ? 'border-cyan/40 bg-cyan/[.12] text-cyan' : 'border-transparent text-muted hover:bg-cyan/[.06] hover:text-ink'}`}>
            <Icon name="code" size={14} className="opacity-70" />
            <span className="min-w-0 flex-1 truncate">{f.path.split('/').pop()}</span>
            {(tone === 'amber' || f.changed) && <span className={`rounded px-1.5 py-px font-sans text-[.6rem] font-extrabold uppercase tracking-wider ${tone === 'amber' ? 'bg-amber/15 text-amber' : 'bg-white/10 text-ink/70'}`}>{tone === 'amber' ? 'patched' : 'edited'}</span>}
            <Dot tone={tone} className="mx-0.5" />
            <span className="sr-only">{label[tone]}</span>
          </button>
        )
      })}
      <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 border-t border-white/10 pt-2 text-[.68rem] font-bold text-muted">
        <span className="flex items-center gap-1.5"><Dot tone="coral" />failing</span>
        <span className="flex items-center gap-1.5"><Dot tone="mint" />passing</span>
        <span className="flex items-center gap-1.5"><Dot tone="amber" />patched</span>
      </div>
    </div>
  )
}

export function TestList({ tests, onJump }) {
  const rows = sortTests(tests)
  return (
    <ul className="m-0 flex max-h-[24rem] list-none flex-col overflow-y-auto p-0 [scrollbar-width:thin]">
      {rows.map((t) => {
        const ok = t.outcome === 'passed'
        return (
          <li key={t.id} className="border-b border-white/[.07] last:border-0">
            <button type="button" disabled={ok} onClick={() => onJump(t)} aria-label={`${humanTest(t.name)}: ${ok ? 'passing' : 'failing'}${ok ? '' : '. Go to the code.'}`}
              className={`grid w-full grid-cols-[1.1rem_1fr] items-start gap-2 px-1 py-2 text-left ${ok ? 'cursor-default' : 'hover:bg-coral/[.07]'}`}>
              <Icon name={ok ? 'check' : 'x'} size={15} className={`mt-0.5 ${ok ? 'text-mint' : 'text-coral'}`} strokeWidth={2.6} />
              <span className="min-w-0">
                <span className="line-clamp-2 text-[.8rem] font-bold leading-snug text-ink">{humanTest(t.name)}</span>
                <span className="mt-0.5 block font-mono text-[.68rem] leading-snug [overflow-wrap:anywhere]">
                  <span className="text-muted">{t.module || 'smoke'}</span>
                  {!ok && <span className="line-clamp-2 text-coral">{t.message || 'failed'}</span>}
                </span>
              </span>
            </button>
          </li>
        )
      })}
    </ul>
  )
}

export function OutputPanel({ run, phase, total, limitSeconds = 25, onServer = false, command = '$ pytest tests' }) {
  const body = (() => {
    if (run.state === 'running') {
      if (onServer) return <div className="flex items-center gap-2.5 text-amber"><Spinner />Compiling and running {total} tests on the game server…</div>
      return <div className="flex items-center gap-2.5 text-amber"><Spinner />{phase === 'ready' ? `Running ${total} tests…` : 'Starting Python in your browser (first run only, a few seconds)…'}</div>
    }
    if (run.state === 'timeout') return <div className="text-coral">Stopped after {limitSeconds} s: your code never finished. Look for a loop that cannot end.</div>
    if (run.state === 'error') return <div className="text-coral">The test runner could not start: {run.message}. Reload the page and try again.</div>
    if (run.state === 'done') {
      const bad = run.tests.filter((t) => t.outcome !== 'passed')
      return (
        <>
          <div className={run.failed ? 'text-coral' : 'text-mint'}>{run.failed ? `${run.failed} failed, ${run.passed} passed` : `All ${run.passed} visible tests pass`} in {run.seconds}s</div>
          {(run.compile || []).slice(0, 2).map((e, index) => (
            <div key={`c${index}`} className="mt-1 truncate text-amber" title={e.message}>does not compile · {String(e.file).split('/').pop()}:{e.line} {e.message}</div>
          ))}
          {bad.slice(0, 4).map((t) => (
            <div key={t.id} className="mt-1 truncate text-muted" title={`${t.where} ${t.message}`}><span className="text-coral">✗</span> {t.module || 'smoke'} · {humanTest(t.name)}{t.where ? <span className="text-ink/60"> → {t.where}</span> : null}</div>
          ))}
          {bad.length > 4 && <div className="mt-1 text-muted">… and {bad.length - 4} more in the list on the left.</div>}
        </>
      )
    }
    return <div className="text-muted">Press <strong className="text-ink">Run code</strong> to run the {total} visible tests {onServer ? 'on the game server' : 'here in your browser'}. They are a hint, not the score.</div>
  })()
  return (
    <section className="screen flex flex-col overflow-hidden" aria-label="Test output" aria-live="polite">
      <div className="flex items-center justify-between gap-3 border-b border-cyan/15 px-4 py-2">
        <div className="flex items-center gap-2 font-mono text-[.74rem] font-bold text-muted"><Icon name="terminal" size={14} className="text-cyan" />{command}</div>
        <span className="font-mono text-[.66rem] font-bold uppercase tracking-wider text-muted">{run.state === 'running' ? 'running' : run.state === 'done' ? `finished ${ago(run.at / 1000)}` : 'idle'}</span>
      </div>
      <div className="min-h-[5.5rem] px-4 py-3 font-mono text-[.8rem] leading-relaxed">{body}</div>
    </section>
  )
}

function DiffView({ diff }) {
  const lines = diff.split('\n').filter((l) => !l.startsWith('diff --git') && !l.startsWith('index ') && !l.startsWith('--- ') && !l.startsWith('+++ '))
  return (
    <pre className="m-0 max-h-52 overflow-auto rounded-lg border border-coral/25 bg-black/45 p-2 font-mono text-[.72rem] leading-relaxed" aria-label="The patch, line by line">
      {lines.map((l, i) => (
        <div key={i} className={l.startsWith('-') ? 'bg-coral/[.12] text-[#ff9b9b]' : l.startsWith('+') ? 'bg-mint/[.1] text-[#7dffb0]' : 'text-muted'}>{l || ' '}</div>
      ))}
    </pre>
  )
}

export function PatchAlert({ patch, more, onShow, onAck }) {
  const landed = patch.status === 'applied'
  const where = patch.files.map((f) => f.split('/').pop()).join(', ')
  return (
    <section className="hull hull-alarm alarm flex flex-col gap-3 p-4" aria-label="Incoming patch" role="alert">
      <div className="flex items-center justify-between gap-2">
        <h2 className="m-0 flex items-center gap-2 font-title text-xl uppercase tracking-wide text-coral"><Icon name="alert" size={18} />Incoming patch</h2>
        <Chip tone="coral">{landed ? 'applied' : 'conflict'}</Chip>
      </div>
      <div className="flex items-center justify-between gap-2 font-mono text-[.74rem] text-muted"><span className="font-bold text-ink">{where}</span><span>drop window {patch.window}{more ? ` · +${more} more` : ''}</span></div>
      {landed ? <DiffView diff={patch.diff} /> : <p className="m-0 text-sm font-semibold text-[#f6d0d4]">It could not merge with your edits, so your code is untouched. A moderator will apply it by hand. The sabotage still counts.</p>}
      <p className="m-0 text-xs font-semibold text-muted">Read it before you trust it. You can fix the line yourself, or spend your one Revert Token below to put the whole file back.</p>
      <div className="grid grid-cols-2 gap-2">
        <button type="button" onClick={onShow} disabled={!landed} className="btn btn-outline-danger !min-h-10 !text-[.72rem]">Show in editor</button>
        <button type="button" onClick={onAck} className="btn btn-ghost !min-h-10 !text-[.72rem]">Understood</button>
      </div>
    </section>
  )
}

export function DropTimeline({ ev, rt }) {
  const windows = ev.windows || [240, 540, 840]
  const next = windows.find((w) => w > rt)
  return (
    <ol className="m-0 flex list-none flex-col p-0" aria-label="Patch drop windows">
      {windows.map((w, i) => {
        const done = rt >= w
        const isNext = w === next
        const tone = done ? 'mint' : isNext ? 'amber' : 'muted'
        return (
          <li key={w} className="relative grid grid-cols-[1.4rem_3.2rem_1fr_auto] items-center gap-2 py-2">
            {i < windows.length && <i aria-hidden="true" className="absolute bottom-[-.5rem] left-[.62rem] top-[1.7rem] w-px bg-white/15" />}
            <span className={`z-[1] grid size-[1.15rem] place-items-center rounded-full border ${done ? 'border-mint text-mint' : isNext ? 'border-amber bg-amber/10 text-amber' : 'border-white/25 text-muted'} bg-hull`}>{done ? <Icon name="check" size={11} strokeWidth={3} /> : <Dot tone={tone} className="!size-1.5" />}</span>
            <Mono className="text-[.82rem] font-bold">{mmss(w)}</Mono>
            <span className="truncate text-[.8rem] font-bold text-muted">Drop window {i + 1}</span>
            <span className={`font-mono text-[.66rem] font-bold uppercase tracking-wider ${done ? 'text-mint' : isNext ? 'text-amber' : 'text-muted'}`}>{done ? 'passed' : isNext ? `in ${mmss(w - rt)}` : 'later'}</span>
          </li>
        )
      })}
      <li className="mt-1 grid grid-cols-[1.4rem_3.2rem_1fr_auto] items-center gap-2 border-t border-dashed border-coral/40 pt-2">
        <span className={`grid size-[1.15rem] place-items-center rounded-full border border-coral text-coral`}><Icon name="lock" size={10} strokeWidth={2.6} /></span>
        <Mono className="text-[.82rem] font-bold text-coral">{mmss(ev.hard_stop)}</Mono>
        <span className="truncate text-[.8rem] font-bold text-muted">Hard stop</span>
        <span className="font-mono text-[.66rem] font-bold uppercase tracking-wider text-coral">{rt >= ev.hard_stop ? 'locked' : `in ${mmss(ev.hard_stop - rt)}`}</span>
      </li>
    </ol>
  )
}
