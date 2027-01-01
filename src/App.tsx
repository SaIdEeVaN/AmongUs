import React, { Suspense, lazy } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { LiveProvider } from '@/context/LiveContext';
import { SoundProvider } from '@/context/SoundContext';
import { ToastProvider } from '@/context/ToastContext';
import { AirlockTransition } from '@/components/game/AirlockTransition';
import { EventSecurityGuard } from '@/components/game/EventSecurityGuard';
import { FanNotice } from '@/components/layout/FanNotice';
import { RequireAdmin, RequireModerator, RequireTeam } from '@/components/layout/RequireAdmin';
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
const RoleGatePage = lazy(() =>
  import('@/pages/RoleGatePage').then((m) => ({ default: m.RoleGatePage })),
);
const ModeratorPage = lazy(() =>
  import('@/pages/ModeratorPage').then((m) => ({ default: m.ModeratorPage })),
);
const ProjectorPage = lazy(() =>
  import('@/pages/ProjectorPage').then((m) => ({ default: m.ProjectorPage })),
);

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
        <LiveProvider>
          <BrowserRouter>
            <AirlockTransition>
              <Suspense fallback={<MissionLoader />}>
                <Routes>
                  <Route path="/" element={<LandingPage />} />
                  <Route path="/register" element={<RegisterPage />} />
                  <Route path="/login" element={<LoginPage />} />
                  <Route path="/leaderboard" element={<LeaderboardPage />} />
                  <Route path="/projector" element={<ProjectorPage />} />
                  <Route
                    path="/lobby"
                    element={
                      <RequireTeam>
                        <LobbyPage />
                      </RequireTeam>
                    }
                  />
                  <Route
                    path="/role"
                    element={
                      <RequireTeam>
                        <RoleGatePage />
                      </RequireTeam>
                    }
                  />
                  <Route
                    path="/gameplay"
                    element={
                      <RequireTeam>
                        <GameplayPage />
                      </RequireTeam>
                    }
                  />
                  <Route
                    path="/sabotage"
                    element={
                      <RequireTeam>
                        <SabotagePage />
                      </RequireTeam>
                    }
                  />
                  <Route
                    path="/clue-reveal"
                    element={
                      <RequireTeam>
                        <ClueRevealPage />
                      </RequireTeam>
                    }
                  />
                  <Route
                    path="/voting"
                    element={
                      <RequireTeam>
                        <VotingPage />
                      </RequireTeam>
                    }
                  />
                  <Route
                    path="/elimination"
                    element={
                      <RequireTeam>
                        <EliminationPage />
                      </RequireTeam>
                    }
                  />
                  <Route
                    path="/mod"
                    element={
                      <RequireModerator>
                        <ModeratorPage />
                      </RequireModerator>
                    }
                  />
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
              <EventSecurityGuard />
              <FanNotice />
            </AirlockTransition>
          </BrowserRouter>
        </LiveProvider>
      </ToastProvider>
    </SoundProvider>
  );
};

export default App;
