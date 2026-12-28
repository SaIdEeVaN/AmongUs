import React, { Suspense, lazy } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { GameProvider } from '@/context/GameContext';
import { SoundProvider } from '@/context/SoundContext';
import { ToastProvider } from '@/context/ToastContext';
import { AirlockTransition } from '@/components/game/AirlockTransition';
import { FanNotice } from '@/components/layout/FanNotice';
import { RequireAdmin } from '@/components/layout/RequireAdmin';
import { DEMO_MODE } from '@/config/runtimeMode';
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
const CrewmateRevealPage = lazy(() =>
  import('@/pages/CrewmateRevealPage').then((m) => ({ default: m.CrewmateRevealPage })),
);
const ImpostorRevealPage = lazy(() =>
  import('@/pages/ImpostorRevealPage').then((m) => ({ default: m.ImpostorRevealPage })),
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
const AdminDashboardPage = lazy(() =>
  import('@/pages/AdminDashboardPage').then((m) => ({ default: m.AdminDashboardPage })),
);

// A production build has no demo bar at all: the constant folds, and its chunk is never emitted.
const DemoControlBar = DEMO_MODE
  ? lazy(() =>
      import('@/components/layout/DemoControlBar').then((m) => ({ default: m.DemoControlBar })),
    )
  : null;

const MissionLoader: React.FC = () => (
  <div className="flex min-h-screen flex-col items-center justify-center bg-[#0B0F1A] text-[#00E5FF]">
    <div className="h-10 w-10 animate-spin rounded-full border-4 border-[#243047] border-t-[#00E5FF]" />
    <p className="font-heading mt-3 text-xs font-bold uppercase tracking-[0.25em] text-[#94A3B8]">
      Loading Mission Sector...
    </p>
  </div>
);

export const App: React.FC = () => {
  return (
    <SoundProvider>
      <ToastProvider>
        <GameProvider>
          <BrowserRouter>
            <AirlockTransition>
              <Suspense fallback={<MissionLoader />}>
                <Routes>
                  <Route path="/" element={<LandingPage />} />
                  <Route path="/register" element={<RegisterPage />} />
                  <Route path="/login" element={<LoginPage />} />
                  <Route path="/lobby" element={<LobbyPage />} />
                  <Route path="/role-reveal/crewmate" element={<CrewmateRevealPage />} />
                  <Route path="/role-reveal/impostor" element={<ImpostorRevealPage />} />
                  <Route path="/gameplay" element={<GameplayPage />} />
                  <Route path="/sabotage" element={<SabotagePage />} />
                  <Route path="/clue-reveal" element={<ClueRevealPage />} />
                  <Route path="/voting" element={<VotingPage />} />
                  <Route path="/elimination" element={<EliminationPage />} />
                  <Route path="/leaderboard" element={<LeaderboardPage />} />
                  <Route
                    path="/admin"
                    element={
                      <RequireAdmin>
                        <AdminDashboardPage />
                      </RequireAdmin>
                    }
                  />
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
              </Suspense>
              <FanNotice />
            </AirlockTransition>
            {DemoControlBar && (
              <Suspense fallback={null}>
                <DemoControlBar />
              </Suspense>
            )}
          </BrowserRouter>
        </GameProvider>
      </ToastProvider>
    </SoundProvider>
  );
};

export default App;
