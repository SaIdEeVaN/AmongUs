# Member 7 — Demo Preservation Plan (`DEMO_PRESERVATION_PLAN.md`)

## 1. Current Git & Repository Baseline

- **Current Branch:** `shyam` (orphan root commit `ce477f1` tracking `origin/shyam`).
- **Working Tree:** Clean (`nothing to commit, working tree clean`).
- **Existing Remotes:** `origin` (`https://github.com/SaIdEeVaN/AmongUs.git`) and `amongus` (`https://github.com/shyamprasadg22/Among-us.git`).
- **Existing Runtime Switch:** `src/config/runtimeMode.ts` already defines `VITE_APP_MODE` (`'demo' | 'production'`) with separate storage keys (`among_us_platform_demo_v1` vs `among_us_prod_token_v1`).

---

## 2. Recommended Strategy

### A. Preserve the Current Demo Baseline in Git
Before starting Phase 02 edits, create a permanent reference tag/branch from `ce477f1` (only after user approval — do **not** run without explicit sign-off):

```bash
# Review-only commands (do NOT execute without user approval)
git branch demo-baseline ce477f1
git tag -a v1.0-demo-approved ce477f1 -m "Approved 13-screen AMONG US demo baseline"
```

### B. Separate Demo and Live Runtime Modes
1. **Build-Time & Env Separation (`VITE_APP_MODE`):**
   - `demo` mode (default for showcase): Loads `DemoProvider` (existing `GameContext.tsx`), `DemoControlBar`, `mockGameData.ts`, and the browser Monaco IDE (`GameplayPage` / `SabotagePage` simulation).
   - `production` (live competition) mode: Loads `LiveSessionProvider` + WebSocket client (`src/services/socketClient.ts`).
2. **Dead-Code Elimination for Production:**
   - Gate `DemoControlBar` and `mockGameData` behind `if (!isProductionMode())` and lazy-load `DemoGameProvider` so Vite tree-shakes mock roles, demo passcodes (`ADMIN-2026`, `AMONG-A01`), and `DemoControlBar` completely out of the live production bundle.
3. **Storage Key Isolation:**
   - Never read or write `among_us_platform_demo_v1` in `production` mode.
   - Never store secret roles in `localStorage` or `sessionStorage` in `production` mode.

### C. Reuse Approved Visual Components
Keep and share across both Demo and Live modes without altering visual identity:
- `src/assets/backgrounds/SpaceshipBridgeBackground.tsx` and all 8 PNGs in `public/assets/backgrounds/`
- `src/assets/characters/CrewmateSprite.tsx` and `src/assets/icons/AmongUsBrandMark.tsx`
- `src/components/ui/{HudPanel,TacticalButton,StatusBadge,SectionHeader,GameTaskBar}.tsx`
- `src/components/game/{AirlockTransition,ConfettiOverlay,FloatingAstronauts,StarfieldLayer}.tsx`
- `src/components/layout/{Navbar,Footer}.tsx` (conditionally hiding demo-only shortcuts in live mode)
- `src/context/{SoundContext,ToastContext}.tsx` and `src/utils/soundEngine.ts`

### D. Handling the Browser Coding Editor (`GameplayPage` & `SabotagePage`)
- **Demo Mode:** Keep `@monaco-editor/react` and simulated `checkFix` intact so reviewers can experience interactive debugging in the browser without a local Python/VS Code setup.
- **Live Competition Mode:** Coding and debugging happen in **local VS Code, Python, and the `ship` CLI**. In live mode, replace the Monaco editor pane with a **Live Mission Console** displaying:
  - Current round status, server timer, and active phase banner
  - Copyable `ship` CLI commands (`ship status`, `ship test`, `ship submit`)
  - Crewmate tools (Detective Q&A, Ship Scan, Hint Token, Revert Token) or Impostor Sabotage Deck
  - Live submission & test-result telemetry pushed from the backend

### E. Deployment Compatibility
- Keep `npm run build` (`vite build` -> `dist/`) working for the Demo showcase (e.g., Vercel static demo).
- Add a dedicated script/env profile (e.g., `VITE_APP_MODE=production npm run build`) for the venue LAN live portal so both builds remain 100% compatible from the same codebase.
