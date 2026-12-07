import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import Team from './Team.jsx'
import Projector from './Projector.jsx'
import Mod from './Mod.jsx'
import Admin from './Admin.jsx'

// Four surfaces, one bundle, served by the game server: /, /projector, /mod, /admin
const path = window.location.pathname.replace(/\/+$/, '')
const Page = path === '/projector' ? Projector : path === '/mod' ? Mod : path === '/admin' ? Admin : Team

createRoot(document.getElementById('root')).render(<StrictMode><Page /></StrictMode>)
