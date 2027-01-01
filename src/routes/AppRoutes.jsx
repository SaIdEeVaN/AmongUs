import React from 'react';
import { Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import { useReducedMotionPref } from '../hooks/useReducedMotionPref';

import { ProtectedModeratorRoute, ProtectedAdminRoute } from '../components/navigation/ProtectedRoute';
import { NotFoundPage } from '../components/navigation/NotFoundPage';

import { EntryPage } from '../modules/entry/EntryPage';

import { ModeratorLogin } from '../modules/moderator/ModeratorLogin';
import { ModeratorLayout } from '../modules/moderator/ModeratorLayout';
import { ModeratorOverview } from '../modules/moderator/ModeratorOverview';
import { ClueApproval } from '../modules/moderator/ClueApproval';
import { WildcardReview } from '../modules/moderator/WildcardReview';
import { ConflictManagement } from '../modules/moderator/ConflictManagement';
import { WhisperScreening } from '../modules/moderator/WhisperScreening';
import { BackChannelReader } from '../modules/moderator/BackChannelReader';
import { MeetingVoting } from '../modules/moderator/MeetingVoting';
import { EjectionConfirmation } from '../modules/moderator/EjectionConfirmation';
import { BuzzerHuddle } from '../modules/moderator/BuzzerHuddle';
import { TeamSupport } from '../modules/moderator/TeamSupport';

import { AdminLogin } from '../modules/admin/AdminLogin';
import { AdminLayout } from '../modules/admin/AdminLayout';
import { AdminDashboard } from '../modules/admin/AdminDashboard';
import { RoundControl } from '../modules/admin/RoundControl';
import { RosterRoles } from '../modules/admin/RosterRoles';
import { ScoresWinners } from '../modules/admin/ScoresWinners';
import { DisputesSanctions } from '../modules/admin/DisputesSanctions';
import { SystemHealth } from '../modules/admin/SystemHealth';
import { ExportsPage } from '../modules/admin/ExportsPage';

import { GlobalProjector } from '../modules/projector/GlobalProjector';
import { RevealWall } from '../modules/finale/RevealWall';
import { SabotageReplay } from '../modules/finale/SabotageReplay';
import { FinalResults } from '../modules/finale/FinalResults';

import { PaperBallots } from '../modules/printables/PaperBallots';
import { ModeratorScript } from '../modules/printables/ModeratorScript';
import { Certificates } from '../modules/printables/Certificates';
import { LeanStackCountdown } from '../modules/printables/LeanStackCountdown';

function PageTransition({ children }) {
  const reduced = useReducedMotionPref();
  if (reduced) return children;
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.18 }}
    >
      {children}
    </motion.div>
  );
}

export function AppRoutes() {
  const location = useLocation();
  const routeKey = location.pathname.startsWith('/control/moderator/')
    ? 'moderator-shell'
    : location.pathname.startsWith('/control/admin/')
      ? 'admin-shell'
      : location.pathname;

  return (
    <AnimatePresence mode="wait">
      <Routes location={location} key={routeKey}>
        <Route path="/" element={<Navigate to="/control" replace />} />
        <Route path="/control" element={<PageTransition><EntryPage /></PageTransition>} />

        {/* Moderator Login & Zone-Scoped Console */}
        <Route path="/control/moderator/login" element={<PageTransition><ModeratorLogin /></PageTransition>} />
        <Route
          path="/control/moderator"
          element={
            <ProtectedModeratorRoute>
              <ModeratorLayout />
            </ProtectedModeratorRoute>
          }
        >
          <Route index element={<ModeratorOverview />} />
          <Route path="clues" element={<ClueApproval />} />
          <Route path="wildcards" element={<WildcardReview />} />
          <Route path="conflicts" element={<ConflictManagement />} />
          <Route path="whispers" element={<WhisperScreening />} />
          <Route path="back-channel" element={<BackChannelReader />} />
          <Route path="meeting" element={<MeetingVoting />} />
          <Route path="ejection" element={<EjectionConfirmation />} />
          <Route path="huddle" element={<BuzzerHuddle />} />
          <Route path="support" element={<TeamSupport />} />
        </Route>

        {/* Admin Login & Command Bridge */}
        <Route path="/control/admin/login" element={<PageTransition><AdminLogin /></PageTransition>} />
        <Route
          path="/control/admin"
          element={
            <ProtectedAdminRoute>
              <AdminLayout />
            </ProtectedAdminRoute>
          }
        >
          <Route index element={<AdminDashboard />} />
          <Route
            path="round-control"
            element={
              <ProtectedAdminRoute permission="control_rounds">
                <RoundControl />
              </ProtectedAdminRoute>
            }
          />
          <Route
            path="roster"
            element={
              <ProtectedAdminRoute permission="manage_roster">
                <RosterRoles />
              </ProtectedAdminRoute>
            }
          />
          <Route
            path="scores"
            element={
              <ProtectedAdminRoute permission="adjust_scores">
                <ScoresWinners />
              </ProtectedAdminRoute>
            }
          />
          <Route
            path="disputes"
            element={
              <ProtectedAdminRoute permission="rule_disputes">
                <DisputesSanctions />
              </ProtectedAdminRoute>
            }
          />
          <Route
            path="health"
            element={
              <ProtectedAdminRoute permission="view_health">
                <SystemHealth />
              </ProtectedAdminRoute>
            }
          />
          <Route
            path="exports"
            element={
              <ProtectedAdminRoute permission="export_data">
                <ExportsPage />
              </ProtectedAdminRoute>
            }
          />
        </Route>

        {/* Global Projector */}
        <Route path="/control/projector" element={<PageTransition><GlobalProjector /></PageTransition>} />

        {/* Finale Screens */}
        <Route path="/control/finale/reveal" element={<PageTransition><RevealWall /></PageTransition>} />
        <Route path="/control/finale/replay" element={<PageTransition><SabotageReplay /></PageTransition>} />
        <Route path="/control/finale/results" element={<PageTransition><FinalResults /></PageTransition>} />

        {/* Printables & Fallbacks */}
        <Route path="/control/print/ballots" element={<PageTransition><PaperBallots /></PageTransition>} />
        <Route path="/control/print/scripts" element={<PageTransition><ModeratorScript /></PageTransition>} />
        <Route path="/control/print/certificates" element={<PageTransition><Certificates /></PageTransition>} />
        <Route path="/control/countdown" element={<PageTransition><LeanStackCountdown /></PageTransition>} />

        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </AnimatePresence>
  );
}
