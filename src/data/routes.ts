import { RouteMeta } from '@/types';

/**
 * All 13 screens defined in design-reference.png (Website Contact Sheet).
 */
export const APP_ROUTES: RouteMeta[] = [
  {
    id: 'landing',
    code: '01',
    title: 'Landing Page',
    path: '/',
    description: 'Main entry with event details, highlights, prize pool and access buttons.',
  },
  {
    id: 'register',
    code: '02',
    title: 'Registration Page',
    path: '/register',
    description: 'Team signup with participant details and team validation.',
  },
  {
    id: 'login',
    code: '03',
    title: 'Login Page',
    path: '/login',
    description: 'Role-based login for participants and administrators.',
  },
  {
    id: 'lobby',
    code: '04',
    title: 'Lobby / Waiting Room',
    path: '/lobby',
    description: 'Zone allocation, team list and round start countdown.',
  },
  {
    id: 'role-crewmate',
    code: '05',
    title: 'Role Reveal (Crewmate)',
    path: '/role-reveal/crewmate',
    description: 'Cinematic role assignment screen (Crewmate).',
  },
  {
    id: 'role-impostor',
    code: '06',
    title: 'Role Reveal (Impostor)',
    path: '/role-reveal/impostor',
    description: 'Cinematic role assignment screen (Impostor).',
  },
  {
    id: 'gameplay',
    code: '07',
    title: 'Gameplay – Coding Interface',
    path: '/gameplay',
    description: 'Main coding screen with problem, editor, test cases, timer and round information.',
  },
  {
    id: 'sabotage',
    code: '08',
    title: 'Sabotage Panel (Impostor)',
    path: '/sabotage',
    description: 'Controlled sabotage request panel (visible only to Impostors).',
  },
  {
    id: 'clue-reveal',
    code: '09',
    title: 'Clue Reveal',
    path: '/clue-reveal',
    description: 'Round-end clue based on code changes or logs.',
  },
  {
    id: 'voting',
    code: '10',
    title: 'Voting Screen',
    path: '/voting',
    description: 'Team suspicion voting with a clean, interactive UI.',
  },
  {
    id: 'elimination',
    code: '11',
    title: 'Elimination / Round Result',
    path: '/elimination',
    description: 'Voting result, team elimination and role reveal.',
  },
  {
    id: 'leaderboard',
    code: '12',
    title: 'Leaderboard',
    path: '/leaderboard',
    description: 'Zone and overall rankings with final results and winners.',
  },
  {
    id: 'admin',
    code: '13',
    title: 'Admin Dashboard',
    path: '/admin',
    description: 'Full event control: team and zone management, round flow, clues, voting and scoring.',
  },
];
