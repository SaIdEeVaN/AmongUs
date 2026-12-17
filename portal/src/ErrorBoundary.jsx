import { Component } from 'react'
import { setPreview } from './preview.js'

/** The last line of defence: a screen that throws must not blank the whole page. Offers a reload, and a way out of the tour. */
export default class ErrorBoundary extends Component {
  constructor(props) { super(props); this.state = { error: null } }
  static getDerivedStateFromError(error) { return { error } }
  componentDidCatch(error) { console.error('screen crashed:', error) }
  render() {
    if (!this.state.error) return this.props.children
    const inTour = (() => { try { return !!sessionStorage.getItem('amongus.preview') } catch { return false } })()
    return (
      <main className="grid min-h-screen place-items-center p-6 text-center">
        <div className="hull hull-alarm max-w-md p-8">
          <div className="kicker !text-coral">Signal lost</div>
          <h1 className="title mt-2 text-5xl"><span className="skew">SOMETHING BROKE</span></h1>
          <p className="text-sm font-semibold text-muted">This screen hit an error. Nothing was lost: reload to try again.</p>
          <div className="mt-4 flex flex-wrap justify-center gap-2">
            <button type="button" className="btn btn-primary" onClick={() => window.location.reload()}>Reload</button>
            {inTour && <button type="button" className="btn btn-outline" onClick={() => { setPreview(null); window.location.assign('/') }}>Leave the tour</button>}
          </div>
        </div>
      </main>
    )
  }
}
