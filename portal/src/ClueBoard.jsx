const NOTE = {
  smear: { label: 'Unverified tip', tag: 'bg-crew-red text-ink', body: 'border-dashed' },
  whisper: { label: 'Ghost whisper, screened', tag: 'bg-outline text-ink', body: 'border-solid' },
}

export function ClueBoard({ zone, round, clue, clueAt }) {
  if (!clue) {
    return (
      <section aria-labelledby="clue-title" className="screen flex flex-col gap-3 px-4 py-4">
        <div className="flex items-center justify-between gap-3">
          <h2 id="clue-title" className="m-0 font-display text-lg font-semibold">Incoming clue</h2>
          <span className="text-xs font-extrabold uppercase tracking-wider text-muted">Zone {zone} · Round {round}</span>
        </div>
        <p className="m-0 flex items-baseline gap-3">
          <span className="text-sm text-muted">Arrives at</span>
          <time className="font-mono text-4xl leading-none text-amber">{clueAt}</time>
        </p>
        <p className="m-0 text-sm leading-relaxed text-muted text-pretty">
          It lands on every team screen at once. Your moderator approves it first.
        </p>
      </section>
    )
  }

  return (
    <section aria-labelledby="clue-title" className="relative px-1 pt-3">
      <span aria-hidden="true" className="absolute left-1/2 top-0 z-10 size-6 -translate-x-1/2 rounded-full border-[3px] border-outline bg-crew-red shadow-[0_2px_0_var(--color-outline)]" />
      <article className="paper -rotate-1 flex flex-col gap-3 px-4 pb-4 pt-5">
        <header className="flex items-center justify-between gap-2 text-xs font-extrabold uppercase tracking-wider">
          <h2 id="clue-title" className="m-0 text-xs font-extrabold">Clue · Zone {zone} · Round {round}</h2>
          <span>Approved by your moderator</span>
        </header>
        <p className="m-0 font-display text-xl font-medium leading-snug text-pretty">{clue.text}</p>
        {clue.notes.length > 0 && (
          <ul className="m-0 flex list-none flex-col gap-2 border-t-[3px] border-dashed border-outline/40 p-0 pt-3">
            {clue.notes.map((note, i) => {
              const n = NOTE[note.kind] ?? NOTE.whisper
              return (
                <li key={i} className={`flex flex-col items-start gap-1.5 rounded-[14px] border-2 border-outline/50 px-3 py-2 ${n.body}`}>
                  <span className={`chip ${n.tag}`}>{n.label}</span>
                  <span className="text-sm leading-relaxed">{note.text}</span>
                </li>
              )
            })}
          </ul>
        )}
      </article>
    </section>
  )
}
