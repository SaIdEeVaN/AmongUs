import { confirmDraftDiscard } from './mission/drafts.js'
import { useEffect, useRef, useState } from 'react'
import { Scene } from './art.jsx'
import { Crew } from './crew.jsx'
import Landing from './Landing.jsx'
import Lobby from './Lobby.jsx'
import Register from './Register.jsx'
import { ReactorBanner } from './play.jsx'
import Board from './Board.jsx'
import Clues from './Clues.jsx'
import Mission from './Mission.jsx'
import Report from './Report.jsx'
import Uploads from './Uploads.jsx'
import Inbox from './Inbox.jsx'
import Evidence from './Evidence.jsx'
import Practice from './Practice.jsx'
import Result from './Result.jsx'
import Role from './Role.jsx'
import Voting from './Voting.jsx'
import { BottomNav, PreviewBanner, TopBar } from './shell.jsx'
import { navigate, useRoute } from './router.jsx'
import { Icon, Login, Mono, useToast } from './ui.jsx'
import { api, mmss, noteServerTime, roundTime, session, sessionEnded, signOut, useHealth, useLive, useNow, useSession } from './api.js'
import { audio } from './audio.js'
import { useRunnerPhase, useWarmRunner } from './mission/workspace.js'
import { previewEnabled, setPreview, usePreview } from './preview.js'

const TITLES = {
  '/': 'Home', '/login': 'Team login', '/register': 'Registration', '/lobby': 'Lobby', '/mission': 'Mission',
  '/role': 'Private role', '/clues': 'Clues', '/voting': 'Voting', '/result': 'Round result', '/leaderboard': 'Leaderboard', '/report': 'Team report', '/practice': 'Practice',
}
const PUBLIC = ['/', '/login', '/register']

export default function Site() {
  const route = useRoute()
  const inGame = Object.hasOwn(TITLES, route) && !PUBLIC.includes(route)
  const health = useHealth(inGame ? 0 : 4000)
  const preview = usePreview()
  const real = useSession('team')
  useEffect(() => { document.title = (TITLES[route] || 'Page unavailable') + ' · Among Us Live' }, [route])
  const team = preview ? { token: 'preview', team: { id: 'T05', name: 'Solar Parsers' } } : real
  useEffect(() => {
    if (inGame && !team) navigate('/login', { replace: true })
    else if ((route === '/' || route === '/login') && real && !preview) navigate('/lobby', { replace: true })  // a signed-in team skips the landing page
  }, [route, team, real, preview, inGame])
  const demo = !!health.demo || previewEnabled
  if (route === '/register') return <Register key={!!preview} health={{ ...health, demo }} />
  if (route === '/login') return <TeamLogin key={!!preview} health={{ ...health, demo }} />
  if (inGame) return team ? <GameShell key={!!preview} route={route} /> : null
  if (route !== '/') return <NotFound />
  return <Landing health={{ ...health, demo }} loggedIn={!!real && !preview} />
}

function NotFound() {
  return (
    <>
      <Scene variant="deck" blur />
      <TopBar mode="public" />
      <main className="mx-auto grid min-h-[70vh] max-w-lg place-items-center px-4 text-center">
        <div className="hull p-8"><div className="kicker">Signal lost</div><h1 className="title mt-2 text-6xl"><span className="skew">404</span></h1><p className="text-muted">There is nothing at this address.</p><a href="/" className="btn btn-primary mt-3 no-underline">Back to the bridge</a></div>
      </main>
    </>
  )
}

function TeamLogin({ health }) {
  const preview = usePreview()
  const [error, setError] = useState('')
  const open = health.registration !== false
  const back = sessionEnded('team')
  return (
    <>
      <TopBar mode="public" tour={!!health.demo} />
      <Login kicker="Team access" title="Team login" subtitle={back ? 'Your session has ended. Sign in again to carry on where you were.' : 'Use the code and PIN from your team card.'}
        hint={preview ? 'The screen tour uses sample data. Your entries stay on this device.' : health.demo && 'Try the showcase with team T05 and PIN 1005.'}
        fields={[['code', 'Team code', 'text'], ['pin', 'PIN', 'password', 'numeric']]}
        error={error}
        onSubmit={async (v) => {
          if (preview) return navigate('/lobby')
          setError('')
          try {
            const r = await api('/api/login', { method: 'POST', body: { code: v.code, pin: v.pin }, kind: 'login' })
            session.set('team', { token: r.token, team: r.team })
            navigate(back || '/lobby')
          } catch (e) { audio.play('err'); setError(e.message) }
        }}>
        <p className="m-0 text-center text-xs font-semibold text-muted">{open ? <>No team yet? <a href="/register" className="text-cyan underline" onClick={(e) => { e.preventDefault(); navigate('/register') }}>Register one</a>.</> : 'Registration is closed.'}</p>
      </Login>
    </>
  )
}

function GameShell({ route }) {
  const { data: state, error, reload } = useLive('/api/state')
  const preview = usePreview()
  const now = useNow()
  const [toast, toastView] = useToast()
  useEffect(() => { if (state) noteServerTime(state.now) }, [state])
  const mine = state?.reactor?.some((r) => r.zone === state.team.zone)
  useWarmRunner(!!state?.workspace?.enabled && !preview && state?.event?.status !== 'finished')  // download and boot the in-browser Python while the team waits in the lobby
  const runner = useRunnerPhase()
  const told = useRef(false)
  useEffect(() => {  // the lobby's READY light: this browser can run Python, so the team is ready to code (a laptop's own ship doctor outranks this on the server)
    if (runner === 'ready' && !told.current && state?.workspace?.enabled && !preview) {
      told.current = true
      api('/api/ship/doctor', { method: 'POST', body: { ok: true, via: 'browser', checks: [{ name: 'Python runs in this browser', ok: true }] } }).catch(() => {})
    }
  }, [runner, state?.workspace?.enabled, preview])
  useEffect(() => { if (mine) audio.play('alarm') }, [mine])
  async function leave() {
    if (preview) setPreview(null)
    else {
      if (!confirmDraftDiscard()) return
      await signOut('team')
    }
    navigate('/')
  }
  if (!state) return <><Scene variant="deck" blur /><TopBar mode="game" /><main className="grid min-h-[60vh] place-items-center p-8 text-center text-muted"><div>{error ? error.message : 'Connecting…'}{error && <div className="mt-4 flex justify-center gap-2"><button type="button" className="btn btn-ghost" onClick={reload}>Try again</button><button type="button" className="btn btn-outline" onClick={leave}>Sign out</button></div>}</div></main></>
  const ev = state.event
  const rt = roundTime(ev, now)
  const timer = ev.paused ? 'PAUSED' : ev.status === 'running' ? `R${ev.round}·${mmss(rt)}` : ev.status === 'finished' ? 'FINISHED' : 'STANDBY'
  const alerts = (ev.notice || state.reactor.length > 0 || state.huddle) && (
    <>
      {ev.notice && <div role="status" className="hull hull-gold px-5 py-3 text-sm font-extrabold text-[#ffe074]">{ev.notice}</div>}
      {state.reactor.map((r) => <ReactorBanner key={r.zone} r={r} rt={rt} mine={r.zone === state.team.zone} />)}
      {state.huddle && <div className="hull hull-gold px-5 py-3 text-sm font-extrabold text-[#ffe074]">Emergency huddle called in your zone: {mmss(state.huddle.until_rt - rt)} left. The clock keeps running.</div>}
    </>
  )
  const chips = (
    <>
      <span className="hidden items-center gap-1.5 rounded-[10px] border border-cyan/25 bg-[#050b17]/80 px-2.5 py-1 text-xs font-extrabold min-[900px]:flex"><Crew id={state.team.id} size={24} out={state.team.ghost} /><Mono className="text-cyan">{state.team.id}</Mono></span>
      <span className="flex items-center gap-1.5 rounded-[10px] border border-red/40 bg-[#1a070c]/80 px-2.5 py-1.5 text-xs font-extrabold" aria-label="Round clock"><Icon name="clock" size={14} className="text-red" /><span className="digits !text-[.8rem]">{timer}</span></span>
    </>
  )
  const out = preview ? null : <button type="button" className="hidden min-h-11 text-xs font-bold text-muted underline md:block" onClick={leave}>Sign out</button>
  return (
    <>
      <PreviewBanner />
      <TopBar mode="game" chips={chips} right={out} tour={!!state.demo || previewEnabled} />
      {error && !preview && (
        <div role="status" className="flex flex-wrap items-center justify-center gap-x-3 bg-[#392b0e] px-4 py-1 text-center text-sm font-bold text-[#ffdf89]">
          <Icon name="alert" size={16} /> Updates paused. Showing the last saved state.
          <button type="button" className="min-h-11 underline" onClick={reload}>Reconnect</button>
        </div>
      )}
      {route === '/lobby' ? <>{alerts && <div className="mx-auto flex w-full max-w-[1400px] flex-col gap-3 px-4 pt-5">{alerts}</div>}<Lobby state={state} rt={rt} /></> : (
        <div className="mx-auto flex w-full max-w-[1400px] flex-col gap-5 px-4 pb-28 pt-5 md:pb-12">
          {alerts}
          {route === '/mission' && <><Mission state={state} rt={rt} toast={toast} after={!preview && <div className="grid items-start gap-5 empty:hidden lg:grid-cols-2"><Inbox /><Uploads /></div>} /></>}
          {route === '/role' && <Role state={state} toast={toast} />}
          {route === '/clues' && <Clues state={state} rt={rt} />}
          {route === '/voting' && <><Voting state={state} rt={rt} toast={toast} />{!preview && <Evidence />}</>}
          {route === '/result' && <Result state={state} rt={rt} />}
          {route === '/leaderboard' && <Board state={state} />}
          {route === '/report' && <Report />}
          {route === '/practice' && <Practice state={state} />}
        </div>
      )}
      {!preview && <footer className="-mt-20 pb-24 text-center text-xs font-bold text-muted md:hidden">Signed in as {state.team.id} · <button type="button" className="min-h-11 px-2 underline" onClick={leave}>Sign out</button></footer>}
      <BottomNav />
      {toastView}
    </>
  )
}
