# Member 7 — Architecture Decision (`ARCHITECTURE_DECISION.md`)

**Status:** **COMPLETED — SINGLE FRONTEND CONSOLIDATION EXECUTED**  
**Branch:** `shyam`  
**Primary Repository:** `https://github.com/SaIdEeVaN/AmongUs`

---

## 1. Final Consolidated Architecture

1. **Sole Primary Frontend (`src/`):** React `18.3.1` + Vite `6.4.6` + TypeScript `~5.6.2` + Tailwind CSS v4 + Framer Motion + Lucide React + locally bundled Monaco Editor (`monaco-editor 0.58.0` via Vite `?worker` imports, zero CDN calls).
   - Preserves the approved visual identity, 8 WebP cinematic backgrounds (`public/assets/backgrounds/*.webp`), `CrewmateSprite`, `HudPanel`, `TacticalButton`, `StatusBadge`, WebAudio sound engine (`soundEngine.ts`), and **the original root `Navbar.tsx`**.
   - Deferred metallic navbar assets from the removed `portal/` folder (`navChrome.jsx`, `navigation.css`, `shell.jsx.patch`) are archived solely for future redesign reference in [docs/member-7/deferred-navbar/](file:///c:/Users/SHYAMPRASAD%20G/OneDrive/Desktop/AMONG-US/docs/member-7/deferred-navbar/navChrome.jsx).
2. **Authoritative Backend (`server/amongus/`):** Python 3.11+ FastAPI + SQLite (WAL) + native `/ws` nudge hub + `ship/ship.py` CLI + `challenge/` / `pack/` + Docker/Local scoring sandbox.
   - Serves the root `dist/` bundle directly (`REPO / "dist"` in `server/amongus/main.py`) with pre-compressed `.wasm` / offline Pyodide runtime caching (`public/runtime/`).
3. **Member 8 Staff Consoles (`src/pages/staff/`):** Migrated cleanly into `/admin` (Admin, MC, Judges), `/mod` (Moderator zone desk), and `/projector` (`1920x1080` Stage, Finale Reveal Wall, 5-round Replay, 3-place Podium) with CSS variable collision fix (`--color-ink: #eaf3ff` preserved for crisp bright ink contrast).
4. **Deployment Compatibility:**
   - **Offline Venue LAN:** FastAPI (`python -m amongus serve`) serves `dist/`, local fonts (`@fontsource-variable/fredoka`, `@fontsource-variable/nunito`, `@fontsource/bangers`, `@fontsource/jetbrains-mono`), local `monaco-editor` workers, and local Pyodide 3.14 + pytest 9 (`public/runtime/`). Verified zero external HTTP/HTTPS requests.
   - **Vercel Static Frontend (`vercel.json`):** Branch `shyam`, root `./`, framework `Vite`, `npm run build` -> `dist/`, `/api/*` rewrite to hosted FastAPI backend paired with `VITE_API_ORIGIN` / `VITE_WS_ORIGIN`.
5. **Removed Redundancy:** Legacy `portal/` frontend directory was removed after full build, pytest, E2E (`smoke`, `mission`, `runner`, `queue`), and `sim/portal_load.py` concurrency verification passed. Legacy `server/src/` scaffold remains untouched outside the live FastAPI runtime.
