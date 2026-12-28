import { PodiumScene, RoleScene, Scene, SpaceScene } from './art.jsx'
import { CREW_COLORS, Crew, CrewFull, Logo } from './crew.jsx'

/** /lab: every scene and the crew, for checking the artwork. /lab?s=bridge, /lab?s=crew ... */
export default function Lab() {
  const s = new URLSearchParams(window.location.search).get('s') || 'index'
  if (s === 'crew') {
    return (
      <main className="min-h-screen p-8">
        <div className="flex flex-wrap items-end gap-6">{CREW_COLORS.map((c) => <CrewFull key={c.name} color={c} size={190} rim="#2ad8f7" label="T05" />)}</div>
        <div className="mt-8 flex items-center gap-4"><Logo size={56} />{CREW_COLORS.map((c, i) => <Crew key={c.name} id={`T${String(i + 1).padStart(2, '0')}`} size={44} />)}<Crew id="T03" size={64} ring="#ff4a4a" /><Crew id="T04" size={44} out /><CrewFull color={CREW_COLORS[10]} size={200} holo rim="#2ad8f7" /></div>
      </main>
    )
  }
  const scenes = {
    bridge: <Scene variant="bridge" crew />, bay: <Scene variant="bay" crew />, lobby: <Scene variant="lobby" />, deck: <Scene variant="deck" blur />,
    meeting: <Scene variant="meeting" />, crewrole: <RoleScene tone="crew" />, impostor: <RoleScene tone="impostor" />, eject: <SpaceScene />, podium: <PodiumScene />,
  }
  if (scenes[s]) return <main className="min-h-screen">{scenes[s]}</main>
  return <main className="p-8 text-ink">{Object.keys(scenes).map((k) => <a key={k} className="mr-4 text-cyan underline" href={`?s=${k}`}>{k}</a>)}<a className="text-cyan underline" href="?s=crew">crew</a></main>
}
