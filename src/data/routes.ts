import { RouteMeta } from '@/types';

/**
 * Primary platform screens & Member 8 operator consoles.
 */
export const APP_ROUTES: RouteMeta[] = [
  {
    id: 'landing',
    code: '01',
    title: 'Landing Page',
    path: '/',
    description: 'Main entry with live server health, event protocol, prize pool and access.',
  },
  {
    id: 'register',
    code: '02',
    title: 'Registration Page',
    path: '/register',
    description: 'Squad enrollment with Skill Tier, participant contact, and one-time PIN.',
  },
  {
    id: 'login',
    code: '03',
    title: 'Login Page',
    path: '/login',
    description: 'Team code + PIN login and Staff Command Deck authentication.',
  },
  {
    id: 'lobby',
    code: '04',
    title: 'Lobby / Waiting Room',
    path: '/lobby',
    description: 'Live zone roster, readiness status and server-synced round countdown.',
  },
  {
    id: 'role-crewmate',
    code: '05',
    title: 'Hold-to-Reveal Role',
    path: '/role',
    description: 'Confidential memory-only hold-to-decrypt assignment with 12s auto-hide.',
  },
  {
    id: 'role-impostor',
    code: '06',
    title: 'Role & Detective',
    path: '/role-reveal/crewmate',
    description: 'Server-verified Crewmate, Detective, or Impostor brief and Detective scan.',
  },
  {
    id: 'gameplay',
    code: '07',
    title: 'Gameplay & CLI',
    path: '/gameplay',
    description: 'Offline local Monaco IDE, WebAssembly pytest, Ship Scan & Revert tools.',
  },
  {
    id: 'sabotage',
    code: '08',
    title: 'Sabotage Terminal',
    path: '/sabotage',
    description: 'Impostor-only sabotage menu, heat meter, wildcard diff, smear, and back channel.',
  },
  {
    id: 'clue-reveal',
    code: '09',
    title: 'Clue Reveal',
    path: '/clue-reveal',
    description: 'Verified round clue, screened Ghost Whispers, and unverified Smear Tips.',
  },
  {
    id: 'voting',
    code: '10',
    title: 'Voting Screen',
    path: '/voting',
    description: 'Plurality (>= 1/3 floor) ballot with evidence bonus, Skip & Ghost whisper.',
  },
  {
    id: 'elimination',
    code: '11',
    title: 'Round Result',
    path: '/elimination',
    description: 'Server vote tally, ejection airlock result, and moderator confirmation.',
  },
  {
    id: 'leaderboard',
    code: '12',
    title: 'Leaderboard',
    path: '/leaderboard',
    description: 'Role-safe live standings unlocking official ₹10,000 podium after finale.',
  },
  {
    id: 'admin',
    code: '13',
    title: 'Admin / Mod / Stage',
    path: '/admin',
    description: 'Member 8 command console (/admin, /mod, /projector) for live event ops.',
  },
];
