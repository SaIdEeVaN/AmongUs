import React, { Suspense, lazy } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { LiveProvider, useLiveGame } from '@/context/LiveContext';
import { SoundProvider } from '@/context/SoundContext';
import { ToastProvider } from '@/context/ToastContext';
import { AirlockTransition } from '@/components/game/AirlockTransition';
import { LandingPage } from '@/pages/LandingPage';

const RegisterPage = lazy(() =>
  import('@/pages/RegisterPage').then((m) => ({ default: m.RegisterPage })),
);
const LoginPage = lazy(() =>
  import('@/pages/LoginPage').then((m) => ({ default: m.LoginPage })),
);
const LobbyPage = lazy(() =>
  import('@/pages/LobbyPage').then((m) => ({ default: m.LobbyPage })),
);
const RoleRevealPage = lazy(() =>
  import('@/pages/RoleRevealPage').then((m) => ({ default: m.RoleRevealPage })),
);
const GameplayPage = lazy(() =>
  import('@/pages/GameplayPage').then((m) => ({ default: m.GameplayPage })),
);
const SabotagePage = lazy(() =>
  import('@/pages/SabotagePage').then((m) => ({ default: m.SabotagePage })),
);
const ClueRevealPage = lazy(() =>
  import('@/pages/ClueRevealPage').then((m) => ({ default: m.ClueRevealPage })),
);
const VotingPage = lazy(() =>
  import('@/pages/VotingPage').then((m) => ({ default: m.VotingPage })),
);
const EliminationPage = lazy(() =>
  import('@/pages/EliminationPage').then((m) => ({ default: m.EliminationPage })),
);
const LeaderboardPage = lazy(() =>
  import('@/pages/LeaderboardPage').then((m) => ({ default: m.LeaderboardPage })),
);

// Member 8 Live Consoles (isolated from Team Portal chrome)
const AdminPage = lazy(() => import('@/pages/staff/AdminPage'));
const ModPage = lazy(() => import('@/pages/staff/ModPage'));
const ProjectorPage = lazy(() => import('@/pages/staff/ProjectorPage'));

const MissionLoader: React.FC = () => (
  <div className="flex min-h-screen flex-col items-center justify-center bg-[#0B0F1A] text-[#00E5FF]">
    <div className="h-10 w-10 animate-spin rounded-full border-4 border-[#243047] border-t-[#00E5FF]" />
    <p className="font-heading mt-3 text-xs font-bold uppercase tracking-[0.25em] text-[#94A3B8]">
      Connecting to Ship Systems...
    </p>
  </div>
);

const RequireTeam: React.FC<{ children: React.ReactElement }> = ({ children }) => {
  const { teamSession, preview } = useLiveGame();
  if (!teamSession && !preview) return <Navigate to="/login" replace />;
  return children;
};

export const App: React.FC = () => {
  return (
    <SoundProvider>
      <ToastProvider>
        <LiveProvider>
          <BrowserRouter>
            <AirlockTransition>
              <Suspense fallback={<MissionLoader />}>
                <Routes>
                  {/* Public Entry & Auth */}
                  <Route path="/" element={<LandingPage />} />
                  <Route path="/register" element={<RegisterPage />} />
                  <Route path="/login" element={<LoginPage />} />

                  {/* Authenticated Team Competition Routes */}
                  <Route path="/lobby" element={<RequireTeam><LobbyPage /></RequireTeam>} />
                  <Route path="/role" element={<RequireTeam><RoleRevealPage /></RequireTeam>} />
                  <Route path="/role-reveal/crewmate" element={<RequireTeam><RoleRevealPage /></RequireTeam>} />
                  <Route path="/role-reveal/impostor" element={<RequireTeam><RoleRevealPage /></RequireTeam>} />
                  <Route path="/gameplay" element={<RequireTeam><GameplayPage /></RequireTeam>} />
                  <Route path="/mission" element={<RequireTeam><GameplayPage /></RequireTeam>} />
                  <Route path="/sabotage" element={<RequireTeam><SabotagePage /></RequireTeam>} />
                  <Route path="/clue-reveal" element={<RequireTeam><ClueRevealPage /></RequireTeam>} />
                  <Route path="/clues" element={<RequireTeam><ClueRevealPage /></RequireTeam>} />
                  <Route path="/voting" element={<RequireTeam><VotingPage /></RequireTeam>} />
                  <Route path="/elimination" element={<RequireTeam><EliminationPage /></RequireTeam>} />
                  <Route path="/result" element={<RequireTeam><EliminationPage /></RequireTeam>} />

                  {/* Leaderboard (role-safe public/team view) */}
                  <Route path="/leaderboard" element={<LeaderboardPage />} />

                  {/* Member 8 Staff & Projector Consoles */}
                  <Route path="/admin" element={<AdminPage />} />
                  <Route path="/mod" element={<ModPage />} />
                  <Route path="/projector" element={<ProjectorPage />} />

                  <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
              </Suspense>
            </AirlockTransition>
          </BrowserRouter>
        </LiveProvider>
      </ToastProvider>
    </SoundProvider>
  );
};

export default App;
