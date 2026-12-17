import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import Site from './Site.jsx'
import Projector from './Projector.jsx'
import Mod from './Mod.jsx'
import Admin from './Admin.jsx'
import Lab from './Lab.jsx'
import ErrorBoundary from './ErrorBoundary.jsx'

// Four surfaces, one bundle, served by the game server: /, /projector, /mod, /admin
const path = window.location.pathname.replace(/\/+$/, '')
const Page = path === '/lab' ? Lab : path === '/projector' ? Projector : path === '/mod' ? Mod : path === '/admin' ? Admin : Site

createRoot(document.getElementById('root')).render(<StrictMode><ErrorBoundary><Page /></ErrorBoundary></StrictMode>)
