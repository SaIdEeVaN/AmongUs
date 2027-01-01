// Configurable staff permission matrix for Admin Console.
// Frontend simulation only — backend must enforce authoritative permissions in production.

export const ADMIN_ROLES = {
  HEAD_GM: {
    id: 'HEAD_GM',
    label: 'Head Game Master',
    badge: 'FULL COMMAND',
    description: 'Full operational command across rounds, roster, roles, scores, sanctions, and exports.',
    permissions: [
      'view_dashboard',
      'control_rounds',
      'panic_freeze',
      'announce_chaos',
      'manage_roster',
      'assign_roles',
      'print_sealed_roles',
      'adjust_scores',
      'verify_results',
      'rule_disputes',
      'apply_sanctions',
      'view_health',
      'export_data',
      'authorize_finale',
    ],
  },
  MC: {
    id: 'MC',
    label: 'MC / Stage Host',
    badge: 'STAGE CONTROL',
    description: 'Live stage timer pacing, chaos card announcements, finale playback, and system overview.',
    permissions: [
      'view_dashboard',
      'control_rounds',
      'announce_chaos',
      'view_health',
      'authorize_finale',
    ],
  },
  JUDGE: {
    id: 'JUDGE',
    label: 'Chief Judge',
    badge: 'SCORING & RULINGS',
    description: 'Score adjustments, judges’ strategy bonus, dispute rulings, sanctions, winner verification, and exports.',
    permissions: [
      'view_dashboard',
      'adjust_scores',
      'verify_results',
      'rule_disputes',
      'apply_sanctions',
      'view_health',
      'export_data',
    ],
  },
};

export function hasAdminPermission(roleId, permission) {
  const role = ADMIN_ROLES[roleId];
  if (!role) return false;
  return role.permissions.includes(permission);
}
