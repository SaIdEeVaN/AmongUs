# Member 7 — Future UI Enhancement Plan (`UI_ENHANCEMENT_PLAN.md`)

**Design Direction:** *Premium 3D + Cinematic Minimalism + Among Us atmosphere + Easy gameplay.*  
*(Audit only — no assets generated or UI modified in Phase 01.)*

---

## 1. Current UI & Performance Audit

### Visual Clutter & Panel Density
- **`AdminDashboardPage.tsx` (851 lines)** and **`GameplayPage.tsx` (474 lines)** use deeply nested `.hud-panel` cards with multiple borders, rings, and drop shadows (`0 6px 0 #070A12`), which increases visual noise on 1366×768 laptops.
- **Repeated Information:** Team ID, round number, and countdown timer appear simultaneously in `Navbar.tsx`, page headers, `GameTaskBar.tsx`, and `DemoControlBar.tsx`. Consolidating live HUD telemetry into a single slim top bar will free vertical space.
- **Neon Borders & Glows:** `CrewmateRevealPage.tsx` and `ImpostorRevealPage.tsx` use `blur-[150px]` 420px glow blobs plus `textShadow` + border glows. On low-end venue laptops, large CSS blurs can cause GPU frame drops.

### Typography & Readability
- **Fonts:** `Bangers` (display), `Fredoka` (heading), `Nunito` (body), `JetBrains Mono` (code) are consistent across `tokens.css` and `index.html`, **but** loaded via Google Fonts CDN (`fonts.googleapis.com`), which fails offline on the venue LAN.
- **Readability on Detailed Backgrounds:** `SpaceshipBridgeBackground.tsx` uses `scrim="light"` (`bg-[#070B14]/15`) on `RegisterPage`, `LoginPage`, `LobbyPage`, `ClueRevealPage`, `VotingPage`, `EliminationPage`, and `LeaderboardPage`. Some text-muted (`#94A3B8`) labels over brighter background regions need slightly stronger local panel backing rather than darkening the whole background.

### Spacing, Responsiveness & Scrolling
- **Landing Page (`595 lines`):** Clean responsive hero (`aspect-[16/9]` mobile, full-screen `sm+`), but long vertical scroll.
- **Voting & Gameplay:** On 375px–414px phone widths and 1280×720 laptops, `GameplayPage` stacks 3 columns vertically; in Live Mode, removing the Monaco editor will make the Mission Console far cleaner and eliminate unnecessary scrolling.

### Asset Sizes & Animation Performance
- **Background PNGs:** All 8 files in `public/assets/backgrounds/` are **1.8 MB – 2.4 MB each** (~16.7 MB total PNGs, duplicated in `src/assets/backgrounds/`). Converting/serving optimized `.webp` (~80–120 KB each, as seen in `portal/public/art/`) while keeping originals in `src/assets/` or backup will cut initial page load by **~95%** on venue Wi-Fi/LAN.
- **Accessibility & Reduced Motion:** `index.css` includes `@media (prefers-reduced-motion: reduce)` and `CrewmateRevealPage`, `ImpostorRevealPage`, `VotingPage`, `EliminationPage` use `useReducedMotion()`. Keep all new 3D/motion effects gated by `useReducedMotion()`.

---

## 2. High-Impact Locations for Lightweight Original 3D Elements

Use lightweight CSS 3D transforms, `<canvas>` / low-poly Three.js or pre-rendered WebM/WebP sprite sequences (no heavy multi-MB GLTF models that lag 120-player laptops):

1. **Spaceship Environments:** Subtle parallax depth layers on `hero-background.png` and `lobby.png` (2.5D pointer/scroll tilt).
2. **Original Crewmate Characters:** Upgrade `CrewmateSprite.tsx` with 3D-shaded visor reflections and idle/walk/vent keyframes.
3. **Interactive Ship Map (New for Ship Scan):** 2.5D/3D isometric Orbit Mart / spaceship module map showing live module health (`0–100%`) and sabotage hotspots.
4. **Role Reveal (Hold-to-Reveal):** 3D metallic security shutter / visor-scan reveal that opens only while pressed and snaps shut on release.
5. **Emergency Alerts (Reactor Meltdown & Chaos Cards):** 3D rotating crimson warning beacon + minimal full-width HUD bar.
6. **Ghost Mode:** Translucent hovering 3D-lit Crewmate ghost with subtle cyan rim-light and 50%-fix-points badge.
7. **Elimination Sequences:** Smooth 3D airlock door separation + tumbling ejected character against `StarfieldLayer.tsx`.
8. **Victory Podium:** 3D-elevated golden/silver/bronze pedestals on `podium.png` with lightweight canvas confetti.
