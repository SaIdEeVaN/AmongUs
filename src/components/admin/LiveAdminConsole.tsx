import React, { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  CheckCircle2,
  ClipboardCheck,
  Database,
  Download,
  ExternalLink,
  Eye,
  EyeOff,
  FlaskConical,
  Layers,
  LogOut,
  Pause,
  Play,
  RefreshCw,
  Search,
  Shield,
  ShieldCheck,
  Sparkles,
  Trash2,
  Trophy,
  Users,
  Zap,
} from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { SecurityMonitorPanel } from '@/components/admin/SecurityMonitorPanel';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { useToast } from '@/context/ToastContext';
import {
  formatMmSs,
  liveApi,
  liveSignOut,
  roundTime,
  useLive,
  useNow,
  useSession,
  type StaffSessionInfo,
} from '@/services/liveClient';

interface AdminTeamRow {
  id: string;
  name: string;
  zone: number | null;
  tier: 'beginner' | 'intermediate' | 'advanced';
  role: string;
  status: string;
  pin: string;
  total: number;
  seat: string;
  members?: string[];
  college?: string;
  college_1?: string;
  college_2?: string;
  phone?: string;
  emails?: string[];
  zone_pref?: number | null;
  verified_at?: number | null;
  verified_by?: string | null;
  checked_in_at?: number | null;
  checked_in_by?: string | null;
}

interface AdminOverview {
  now: number;
  event: {
    status: string;
    round: number;
    title: string;
    phase: string;
    paused: boolean;
    started_at: number | null;
    paused_at: number | null;
    paused_total: number;
    scale: number;
    round_seconds: number;
    reveal_open: boolean;
    notice?: string | null;
    finale?: boolean;
  };
  summary?: {
    registered_teams: number;
    participants_count: number;
    verified_count: number;
    checked_in_count: number;
    pending_checkin_count: number;
  };
  teams: AdminTeamRow[];
  roles_sealed: boolean;
  pending_clues: number;
  registration: { open: boolean; web_teams: number; demo?: boolean };
  snapshots: string[];
  runner: string;
  scoring?: { round: number; teams: number; received: number; scored: number; missing: number; late: number; errors: number };
  setup?: { recommended: { zones: number; impostors: number }; max_zones: number; max_teams: number };
  disputes: { id: number; team_id: string | null; text: string; status: string; ruling: string | null }[];
}

interface AllocationPreview {
  teams: number;
  zones: number;
  impostors: number;
  impostor_total: number;
  per_zone: { zone: number; teams: number; crewmate: number; impostor: number }[];
  warnings: string[];
}

interface SandboxStatus {
  active: boolean;
  isolated_db: string;
  teams: number;
  seed?: string | null;
  zones: { zone: number; teams: number; crewmate: number; impostor: number }[];
  rows: { id: string; name: string; zone: number | null; tier: string; role: string; status: string; seat: string }[];
}

type TeamFilter = 'all' | 'unverified' | 'verified' | 'pending_checkin' | 'checked_in';

export const LiveAdminConsole: React.FC = () => {
  const navigate = useNavigate();
  const staff = useSession<StaffSessionInfo>('staff');
  const { pushToast } = useToast();
  const now = useNow(500);

  const isAdmin = staff?.role === 'admin';
  const isMc = staff?.role === 'mc';
  const overview = useLive<AdminOverview>('/api/admin/overview', {
    kind: 'staff',
    interval: 2500,
    safetyPoll: 2000,
    enabled: Boolean(staff?.token && isAdmin),
  });
  const disputesFeed = useLive<{ disputes: AdminOverview['disputes'] }>('/api/admin/disputes', {
    kind: 'staff',
    interval: 4000,
    enabled: Boolean(staff?.token && !isMc),
  });
  const sandboxFeed = useLive<SandboxStatus>('/api/admin/sandbox/status', {
    kind: 'staff',
    interval: 15000,
    enabled: Boolean(staff?.token && isAdmin),
  });

  const [busy, setBusy] = useState(false);
  const [noticeText, setNoticeText] = useState('');
  const [scaleVal, setScaleVal] = useState('1');
  const [adjTeam, setAdjTeam] = useState('');
  const [adjPts, setAdjPts] = useState('');
  const [adjReason, setAdjReason] = useState('');
  const [rulingDrafts, setRulingDrafts] = useState<Record<number, string>>({});

  // Team management UX state
  const [search, setSearch] = useState('');
  const [teamFilter, setTeamFilter] = useState<TeamFilter>('all');
  const [zoneFilter, setZoneFilter] = useState<string>('ALL');
  const [revealPins, setRevealPins] = useState(false);

  // Zone allocation controls
  const [zoneCount, setZoneCount] = useState('5');
  const [impostorsPerZone, setImpostorsPerZone] = useState('3');
  const [preserveZones, setPreserveZones] = useState(true);
  const [preview, setPreview] = useState<AllocationPreview | null>(null);

  // Admin-only isolated sandbox controls
  const [sandboxTeams, setSandboxTeams] = useState('24');
  const [sandboxZones, setSandboxZones] = useState('2');

  const act = async <T = unknown,>(
    path: string,
    okMsg: string,
    body?: unknown,
    onDone?: (res: T) => void,
  ) => {
    if (busy) return;
    setBusy(true);
    try {
      const res = await liveApi<T>(path, { method: 'POST', kind: 'staff', body });
      if (okMsg) pushToast('COMMAND EXECUTED', okMsg, 'success');
      onDone?.(res);
      overview.reload();
      disputesFeed.reload();
    } catch (e) {
      pushToast('COMMAND FAILED', (e as Error).message, 'danger');
    } finally {
      setBusy(false);
    }
  };

  const sandboxAct = async (path: string, okMsg: string, body?: unknown) => {
    if (busy) return;
    setBusy(true);
    try {
      await liveApi(path, { method: 'POST', kind: 'staff', body });
      pushToast('SANDBOX UPDATED', okMsg, 'cyan');
      sandboxFeed.reload();
    } catch (e) {
      pushToast('SANDBOX ERROR', (e as Error).message, 'danger');
    } finally {
      setBusy(false);
    }
  };

  const downloadCsv = async (kind: 'registrations' | 'scores' | 'roles') => {
    try {
      const blob = await liveApi<Blob>(`/api/admin/export/${kind}.csv`, {
        kind: 'staff',
        fileType: 'text/csv',
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${kind}.csv`;
      a.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch (e) {
      pushToast('EXPORT FAILED', (e as Error).message, 'danger');
    }
  };

  const openCards = async () => {
    try {
      const blob = await liveApi<Blob>('/api/admin/cards', {
        kind: 'staff',
        fileType: 'text/html',
      });
      const url = URL.createObjectURL(blob);
      window.open(url, '_blank', 'noopener,noreferrer');
      window.setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch (e) {
      pushToast('CARDS FAILED', (e as Error).message, 'danger');
    }
  };

  const handleSignOut = async () => {
    await liveSignOut('staff');
    navigate('/login', { state: { mode: 'admin' } });
  };

  const data = overview.data;
  const ev = data?.event;
  const rt = roundTime(ev as never, now);
  const disputes = disputesFeed.data?.disputes || data?.disputes || [];
  const teams = data?.teams || [];
  const maxZones = data?.setup?.max_zones || 8;
  const lockedForEdits = Boolean(data?.roles_sealed || ev?.reveal_open || (ev?.round ?? 0) > 0);

  const summary = data?.summary || {
    registered_teams: teams.length,
    participants_count: teams.reduce((sum, t) => sum + (t.members?.length || 2), 0),
    verified_count: teams.filter((t) => Boolean(t.verified_at)).length,
    checked_in_count: teams.filter((t) => Boolean(t.checked_in_at)).length,
    pending_checkin_count: teams.filter((t) => !t.checked_in_at).length,
  };

  const filteredTeams = useMemo(() => {
    const q = search.trim().toLowerCase();
    return teams.filter((t) => {
      if (teamFilter === 'verified' && !t.verified_at) return false;
      if (teamFilter === 'unverified' && t.verified_at) return false;
      if (teamFilter === 'checked_in' && !t.checked_in_at) return false;
      if (teamFilter === 'pending_checkin' && t.checked_in_at) return false;
      if (zoneFilter === 'UNASSIGNED' && t.zone != null) return false;
      if (zoneFilter !== 'ALL' && zoneFilter !== 'UNASSIGNED' && String(t.zone) !== zoneFilter) return false;
      if (!q) return true;
      const hay = [
        t.id,
        t.name,
        ...(t.members || []),
        t.college || '',
        t.college_1 || '',
        t.college_2 || '',
        t.phone || '',
        ...(t.emails || []),
      ]
        .join(' ')
        .toLowerCase();
      return hay.includes(q);
    });
  }, [teams, search, teamFilter, zoneFilter]);

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="default" scene="corridor" scrim="medium" />
      <Navbar />

      <main className="relative z-10 mx-auto w-full max-w-[1440px] flex-1 space-y-5 px-4 py-6 sm:px-6">
        <header className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="font-heading text-[10px] font-bold uppercase tracking-[0.24em] text-[#22D3EE]">
              Live Event Command Deck · Authenticated Staff
            </span>
            <h1 className="font-display game-title-stroke text-3xl uppercase tracking-wider text-white sm:text-4xl">
              {staff?.role === 'mc' ? 'MC Console' : staff?.role === 'judge' ? 'Judges Console' : 'Admin Console'}
            </h1>
            <p className="text-xs text-[#CBD5E1]">
              Signed in as <strong>{staff?.username}</strong> ({staff?.role})
              {ev && ` · ${ev.status}${ev.round ? ` · Round ${ev.round}` : ''}${ev.status === 'running' ? ` · ${formatMmSs(rt)} (${ev.phase})` : ''}`}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {isAdmin && (
              <Link to="/mod">
                <TacticalButton variant="ghost" size="sm">
                  <Shield className="h-3.5 w-3.5" />
                  Zone Mod
                </TacticalButton>
              </Link>
            )}
            <Link to="/projector" target="_blank" rel="noreferrer">
              <TacticalButton variant="accent" size="sm">
                <ExternalLink className="h-3.5 w-3.5" />
                Projector
              </TacticalButton>
            </Link>
            <TacticalButton variant="ghost" size="sm" onClick={() => void handleSignOut()}>
              <LogOut className="h-3.5 w-3.5" />
              Sign Out
            </TacticalButton>
          </div>
        </header>

        {overview.error && (
          <div role="alert" className="rounded-xl border border-[#FF4747]/60 bg-[#3B0E16]/90 px-4 py-2 text-xs font-semibold text-[#FFB3B3]">
            {overview.error.message}
          </div>
        )}

        {/* Real Summary KPIs (Admin Only) */}
        {isAdmin && data && (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
            <HudPanel tone="cyan" className="p-4">
              <div className="text-[10px] font-bold uppercase tracking-widest text-[#94A3B8]">Registered Teams</div>
              <div className="font-display mt-1 text-3xl text-[#22D3EE]">{summary.registered_teams}</div>
            </HudPanel>
            <HudPanel tone="default" className="p-4">
              <div className="text-[10px] font-bold uppercase tracking-widest text-[#94A3B8]">Participants</div>
              <div className="font-display mt-1 text-3xl text-white">{summary.participants_count}</div>
            </HudPanel>
            <HudPanel tone="default" className="p-4">
              <div className="text-[10px] font-bold uppercase tracking-widest text-[#94A3B8]">Verified</div>
              <div className="font-display mt-1 text-3xl text-emerald-300">{summary.verified_count}</div>
            </HudPanel>
            <HudPanel tone="default" className="p-4">
              <div className="text-[10px] font-bold uppercase tracking-widest text-[#94A3B8]">Checked In</div>
              <div className="font-display mt-1 text-3xl text-[#67E8F9]">{summary.checked_in_count}</div>
            </HudPanel>
            <HudPanel tone="red" className="p-4">
              <div className="text-[10px] font-bold uppercase tracking-widest text-[#94A3B8]">Pending Check-In</div>
              <div className="font-display mt-1 text-3xl text-amber-300">{summary.pending_checkin_count}</div>
            </HudPanel>
          </div>
        )}

        {/* Controls Panel (Admin + MC) */}
        {(isAdmin || isMc) && (
          <HudPanel tone="cyan" className="p-5">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-heading text-sm font-bold uppercase tracking-wider text-[#00E5FF]">
                Round & Stage Controls
              </h2>
              {data && (
                <div className="flex flex-wrap gap-2">
                  <StatusBadge label={`Registration: ${data.registration.open ? 'Open' : 'Closed'}`} tone={data.registration.open ? 'ready' : 'danger'} />
                  <StatusBadge label={`Roles: ${data.roles_sealed ? 'Sealed' : 'Unassigned'}`} tone={data.roles_sealed ? 'ready' : 'waiting'} />
                  <StatusBadge label={`Reveal: ${ev?.reveal_open ? 'Open' : 'Locked'}`} tone={ev?.reveal_open ? 'cyan' : 'waiting'} />
                </div>
              )}
            </div>

            <div className="flex flex-wrap gap-2">
              {isAdmin && (
                <TacticalButton variant="accent" size="sm" disabled={busy} onClick={() => void act('/api/admin/registration', 'Registration toggled', { open: !data?.registration.open })}>
                  {data?.registration.open ? 'Close Registration' : 'Open Registration'}
                </TacticalButton>
              )}
              <TacticalButton variant="accent" size="sm" disabled={busy} onClick={() => void act('/api/admin/reveal', 'Role reveal opened')}>
                Open Role Reveal
              </TacticalButton>
              {isAdmin && (
                <>
                  <TacticalButton variant="primary" size="sm" disabled={busy} onClick={() => void act('/api/admin/round/start', 'Next round started', {})}>
                    <Play className="h-3.5 w-3.5" />
                    Start Next Round
                  </TacticalButton>
                  <TacticalButton variant="ghost" size="sm" disabled={busy} onClick={() => void act(ev?.paused ? '/api/admin/round/resume' : '/api/admin/round/pause', ev?.paused ? 'Round resumed' : 'Round paused')}>
                    {ev?.paused ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
                    {ev?.paused ? 'Resume' : 'Pause'}
                  </TacticalButton>
                </>
              )}
              <TacticalButton variant="gold" size="sm" disabled={busy} onClick={() => void act('/api/admin/chaos', 'Chaos Card announced')}>
                <Zap className="h-3.5 w-3.5" />
                Chaos Card
              </TacticalButton>
              <TacticalButton variant="gold" size="sm" disabled={busy} onClick={() => void act('/api/admin/finale', 'Finale started', { early: false })}>
                <Trophy className="h-3.5 w-3.5" />
                Start Finale
              </TacticalButton>
            </div>

            <div className="mt-4 grid grid-cols-1 gap-3 border-t border-[#243047] pt-4 md:grid-cols-2">
              <div className="flex gap-2">
                <input
                  type="text"
                  value={noticeText}
                  onChange={(e) => setNoticeText(e.target.value)}
                  placeholder="Broadcast stage notice (leave blank to clear)..."
                  className="flex-1 rounded-lg border border-[#324261] bg-[#0B0F1A] px-3 py-1.5 text-xs text-white"
                />
                <TacticalButton variant="accent" size="sm" disabled={busy} onClick={() => void act('/api/admin/notice', 'Notice updated', { text: noticeText }, () => setNoticeText(''))}>
                  Broadcast
                </TacticalButton>
              </div>
              {isAdmin && (
                <div className="flex flex-wrap items-center gap-2">
                  <input
                    type="number"
                    min="0.5"
                    max="60"
                    step="0.5"
                    value={scaleVal}
                    onChange={(e) => setScaleVal(e.target.value)}
                    aria-label="Clock time scale"
                    className="w-24 rounded-lg border border-[#324261] bg-[#0B0F1A] px-2.5 py-1.5 font-mono text-xs text-white"
                  />
                  <TacticalButton variant="ghost" size="sm" disabled={busy} onClick={() => void act('/api/admin/round/scale', `Clock scale set to ${scaleVal}x`, { scale: Number(scaleVal) })}>
                    Set Speed
                  </TacticalButton>
                  <TacticalButton variant="ghost" size="sm" disabled={busy} onClick={() => void act('/api/admin/snapshot', 'Snapshot saved', { name: 'event' })}>
                    Save Snapshot
                  </TacticalButton>
                </div>
              )}
            </div>
          </HudPanel>
        )}

        {/* Zone Allocation & Role Sealing (Admin Only — Crewmates & Impostors Only) */}
        {isAdmin && data && (
          <HudPanel tone="default" className="p-5">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Layers className="h-4 w-4 text-[#22D3EE]" />
                <h2 className="font-heading text-sm font-bold uppercase tracking-wider text-white">
                  Zone Allocation & Role Sealing (Crewmates & Impostors Only)
                </h2>
              </div>
              <span className="text-[11px] text-[#94A3B8]">
                Proposed 12-team zone: 9 Crewmates · 3 Impostors (Detective removed)
              </span>
            </div>

            <div className="flex flex-wrap items-end gap-3">
              <label className="text-xs text-[#CBD5E1]">
                <span className="mb-1 block text-[10px] font-bold uppercase tracking-wider text-[#94A3B8]">Zones (1–{maxZones})</span>
                <input
                  type="number"
                  min={1}
                  max={maxZones}
                  value={zoneCount}
                  disabled={lockedForEdits}
                  onChange={(e) => setZoneCount(e.target.value)}
                  className="w-24 rounded-lg border border-[#324261] bg-[#0B0F1A] px-2.5 py-1.5 font-mono text-xs text-white disabled:opacity-50"
                />
              </label>
              <label className="text-xs text-[#CBD5E1]">
                <span className="mb-1 block text-[10px] font-bold uppercase tracking-wider text-[#94A3B8]">Impostors / Zone</span>
                <input
                  type="number"
                  min={1}
                  max={6}
                  value={impostorsPerZone}
                  disabled={lockedForEdits}
                  onChange={(e) => setImpostorsPerZone(e.target.value)}
                  className="w-24 rounded-lg border border-[#324261] bg-[#0B0F1A] px-2.5 py-1.5 font-mono text-xs text-white disabled:opacity-50"
                />
              </label>
              <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-[#324261] bg-[#0B0F1A] px-3 py-1.5 text-xs text-[#E2E8F0]">
                <input
                  type="checkbox"
                  checked={preserveZones}
                  disabled={lockedForEdits}
                  onChange={(e) => setPreserveZones(e.target.checked)}
                />
                Keep manual zones
              </label>
              <TacticalButton
                variant="accent"
                size="sm"
                disabled={busy || teams.length === 0}
                onClick={() =>
                  void act<AllocationPreview>(
                    '/api/admin/roles/preview',
                    'Allocation preview ready',
                    {
                      zones: Number(zoneCount),
                      impostors: Number(impostorsPerZone),
                      preserve_zones: preserveZones,
                    },
                    (res) => setPreview(res),
                  )
                }
              >
                Preview Allocation
              </TacticalButton>
              <TacticalButton
                variant="primary"
                size="sm"
                disabled={busy || lockedForEdits || teams.length === 0}
                onClick={() => {
                  if (!window.confirm(`Assign & seal roles for ${teams.length} teams across ${zoneCount} zones (${impostorsPerZone} Impostors/zone)? Manual zone edits lock once sealed.`)) return;
                  void act('/api/admin/roles/assign', 'Roles assigned & sealed', {
                    zones: Number(zoneCount),
                    impostors: Number(impostorsPerZone),
                    preserve_zones: preserveZones,
                  });
                }}
              >
                <ShieldCheck className="h-3.5 w-3.5" />
                {lockedForEdits ? 'Roles Sealed / Locked' : 'Assign & Seal Roles'}
              </TacticalButton>
            </div>

            {preview && (
              <div className="mt-4 space-y-2 border-t border-[#243047] pt-3">
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-5">
                  {preview.per_zone.map((z) => (
                    <div key={z.zone} className="rounded-lg border border-[#324261] bg-[#0B0F1A]/90 p-3 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-heading font-bold text-[#22D3EE]">Zone {z.zone}</span>
                        <span className="font-mono text-white">{z.teams}/12</span>
                      </div>
                      <div className="mt-1.5 flex justify-between text-[11px]">
                        <span className="text-emerald-300">{z.crewmate} Crew</span>
                        <span className="text-[#FF6B6B]">{z.impostor} Imp</span>
                      </div>
                    </div>
                  ))}
                </div>
                {preview.warnings.length > 0 && (
                  <p className="text-xs text-amber-300">Warnings: {preview.warnings.join(' · ')}</p>
                )}
              </div>
            )}
          </HudPanel>
        )}

        {/* Exports & Metrics */}
        {isAdmin && data && (
          <HudPanel tone="default" className="p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-3 text-xs">
                <span className="inline-flex items-center gap-1.5 font-bold text-white">
                  <Users className="h-4 w-4 text-[#22D3EE]" />
                  {teams.length} Live Teams
                </span>
                <StatusBadge label={`Pending Clues: ${data.pending_clues}`} tone={data.pending_clues > 0 ? 'waiting' : 'ready'} />
                <StatusBadge label={`Runner: ${data.runner}`} tone="cyan" />
                {data.scoring && (
                  <StatusBadge label={`Scored ${data.scoring.scored}/${data.scoring.teams}`} tone="ready" />
                )}
              </div>
              <div className="flex flex-wrap gap-2">
                <TacticalButton variant="ghost" size="sm" onClick={() => void downloadCsv('registrations')}>
                  <Download className="h-3.5 w-3.5" />
                  Registrations CSV
                </TacticalButton>
                <TacticalButton variant="ghost" size="sm" onClick={() => void downloadCsv('scores')}>
                  <Download className="h-3.5 w-3.5" />
                  Scores CSV
                </TacticalButton>
                <TacticalButton variant="ghost" size="sm" onClick={() => void downloadCsv('roles')}>
                  <Download className="h-3.5 w-3.5" />
                  Roles CSV
                </TacticalButton>
                <TacticalButton variant="accent" size="sm" onClick={() => void openCards()}>
                  <Sparkles className="h-3.5 w-3.5" />
                  Team Cards
                </TacticalButton>
              </div>
            </div>
          </HudPanel>
        )}

        {/* Live Team Management Table (Admin Only) */}
        {isAdmin && data && (
          <HudPanel tone="default" className="p-5">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
              <h2 className="font-heading text-sm font-bold uppercase text-white">
                Live Teams · Verification & Check-In ({filteredTeams.length}/{teams.length})
              </h2>
              <div className="flex flex-wrap items-center gap-2">
                <div className="relative">
                  <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#64748B]" />
                  <input
                    type="text"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Search code, team, college, phone..."
                    className="w-56 rounded-lg border border-[#324261] bg-[#0B0F1A] py-1.5 pl-8 pr-2.5 text-xs text-white"
                  />
                </div>
                <select
                  aria-label="Filter teams by status"
                  value={teamFilter}
                  onChange={(e) => setTeamFilter(e.target.value as TeamFilter)}
                  className="rounded-lg border border-[#324261] bg-[#0B0F1A] px-2.5 py-1.5 text-xs text-white"
                >
                  <option value="all">All Status</option>
                  <option value="unverified">Pending Verification</option>
                  <option value="verified">Verified</option>
                  <option value="pending_checkin">Pending Check-In</option>
                  <option value="checked_in">Checked In</option>
                </select>
                <select
                  aria-label="Filter teams by zone"
                  value={zoneFilter}
                  onChange={(e) => setZoneFilter(e.target.value)}
                  className="rounded-lg border border-[#324261] bg-[#0B0F1A] px-2.5 py-1.5 text-xs text-white"
                >
                  <option value="ALL">All Zones</option>
                  <option value="UNASSIGNED">Unassigned</option>
                  {Array.from({ length: maxZones }, (_, i) => i + 1).map((z) => (
                    <option key={z} value={String(z)}>Zone {z}</option>
                  ))}
                </select>
                <button
                  type="button"
                  onClick={() => setRevealPins((v) => !v)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-[#324261] bg-[#0B0F1A] px-2.5 py-1.5 text-xs font-semibold text-[#CBD5E1] hover:border-[#22D3EE]"
                >
                  {revealPins ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                  {revealPins ? 'Hide PINs' : 'Reveal PINs'}
                </button>
              </div>
            </div>

            <div className="max-h-[460px] overflow-auto">
              <table className="w-full min-w-[980px] border-collapse text-left text-xs">
                <thead className="sticky top-0 bg-[#08111F] text-[10px] uppercase tracking-wider text-[#94A3B8]">
                  <tr>
                    <th className="p-2">Code</th>
                    <th className="p-2">Team & Members</th>
                    <th className="p-2">Colleges & Contact</th>
                    <th className="p-2">PIN</th>
                    <th className="p-2">Tier</th>
                    <th className="p-2">Zone</th>
                    <th className="p-2">Role</th>
                    <th className="p-2">Verify</th>
                    <th className="p-2">Check-In</th>
                    <th className="p-2 text-right">Score</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredTeams.length === 0 ? (
                    <tr>
                      <td colSpan={10} className="p-8 text-center text-xs text-[#94A3B8]">
                        {teams.length === 0
                          ? 'No real teams registered yet. Open registration to accept live squads.'
                          : 'No teams match the current search/filter.'}
                      </td>
                    </tr>
                  ) : (
                    filteredTeams.map((t) => {
                      const verified = Boolean(t.verified_at);
                      const checkedIn = Boolean(t.checked_in_at);
                      return (
                        <tr key={t.id} className="border-t border-[#243047]">
                          <td className="p-2 font-mono font-bold text-[#22D3EE]">{t.id}</td>
                          <td className="p-2">
                            <div className="font-semibold text-white">{t.name}</div>
                            <div className="text-[11px] text-[#94A3B8]">
                              {(t.members || []).join(' · ') || '—'}
                            </div>
                          </td>
                          <td className="p-2">
                            <div className="text-[#CBD5E1]">
                              {t.college_1 && t.college_2 && t.college_1 !== t.college_2
                                ? `${t.college_1} / ${t.college_2}`
                                : t.college || t.college_1 || '—'}
                            </div>
                            <div className="font-mono text-[10px] text-[#94A3B8]">
                              {t.phone || '—'}{t.emails?.[0] ? ` · ${t.emails[0]}` : ''}
                            </div>
                          </td>
                          <td className="p-2 font-mono text-amber-300">
                            {revealPins ? t.pin : '••••••'}
                          </td>
                          <td className="p-2">
                            <select
                              aria-label={`Skill tier for ${t.id}`}
                              value={t.tier}
                              disabled={busy || lockedForEdits}
                              onChange={(e) =>
                                void act(`/api/admin/teams/${t.id}/tier`, `${t.id} tier set to ${e.target.value}`, {
                                  tier: e.target.value,
                                })
                              }
                              className="rounded border border-[#324261] bg-[#0B0F1A] px-2 py-1 text-[11px] capitalize text-white disabled:opacity-50"
                            >
                              <option value="beginner">beginner</option>
                              <option value="intermediate">intermediate</option>
                              <option value="advanced">advanced</option>
                            </select>
                          </td>
                          <td className="p-2">
                            <select
                              aria-label={`Zone for ${t.id}`}
                              value={t.zone ?? ''}
                              disabled={busy || lockedForEdits}
                              onChange={(e) =>
                                void act(
                                  `/api/admin/teams/${t.id}/zone`,
                                  `${t.id} zone updated`,
                                  { zone: e.target.value ? Number(e.target.value) : null },
                                )
                              }
                              className="rounded border border-[#324261] bg-[#0B0F1A] px-2 py-1 text-[11px] text-white disabled:opacity-50"
                            >
                              <option value="">Unassigned</option>
                              {Array.from({ length: maxZones }, (_, i) => i + 1).map((z) => (
                                <option key={z} value={z}>Zone {z}</option>
                              ))}
                            </select>
                          </td>
                          <td className={`p-2 font-bold capitalize ${t.role === 'impostor' ? 'text-[#FF6B6B]' : 'text-[#CBD5E1]'}`}>
                            {data.roles_sealed ? t.role : 'Unassigned'}
                          </td>
                          <td className="p-2">
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() =>
                                void act(`/api/admin/teams/${t.id}/verify`, `${t.id} ${verified ? 'unverified' : 'verified'}`, {
                                  verified: !verified,
                                })
                              }
                              className={`inline-flex items-center gap-1 rounded border px-2 py-1 text-[10px] font-bold uppercase ${
                                verified
                                  ? 'border-emerald-500/60 bg-emerald-500/15 text-emerald-300'
                                  : 'border-[#324261] bg-[#0B0F1A] text-[#94A3B8] hover:border-emerald-400'
                              }`}
                            >
                              <ShieldCheck className="h-3 w-3" />
                              {verified ? 'Verified' : 'Verify'}
                            </button>
                          </td>
                          <td className="p-2">
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() =>
                                void act(`/api/admin/teams/${t.id}/checkin`, `${t.id} ${checkedIn ? 'check-in cleared' : 'checked in'}`, {
                                  checked_in: !checkedIn,
                                })
                              }
                              className={`inline-flex items-center gap-1 rounded border px-2 py-1 text-[10px] font-bold uppercase ${
                                checkedIn
                                  ? 'border-[#22D3EE]/60 bg-[#22D3EE]/15 text-[#67E8F9]'
                                  : 'border-amber-400/50 bg-[#2B1F06]/70 text-amber-300 hover:border-[#22D3EE]'
                              }`}
                            >
                              <ClipboardCheck className="h-3 w-3" />
                              {checkedIn ? 'In' : 'Check In'}
                            </button>
                          </td>
                          <td className="p-2 text-right font-mono font-bold text-white">{t.total}</td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </HudPanel>
        )}

        {/* Score Adjustment & Disputes (Admin + Judge) */}
        {!isMc && (
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <HudPanel tone="default" className="p-5">
              <h2 className="font-heading mb-3 text-sm font-bold uppercase text-white">Manual Score Adjustment</h2>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                <input
                  type="text"
                  value={adjTeam}
                  onChange={(e) => setAdjTeam(e.target.value.toUpperCase())}
                  placeholder="Team code (e.g. T01)"
                  className="rounded-lg border border-[#324261] bg-[#0B0F1A] px-3 py-1.5 font-mono text-xs text-white"
                />
                <input
                  type="number"
                  value={adjPts}
                  onChange={(e) => setAdjPts(e.target.value)}
                  placeholder="Points (+/-)"
                  className="rounded-lg border border-[#324261] bg-[#0B0F1A] px-3 py-1.5 font-mono text-xs text-white"
                />
                <input
                  type="text"
                  value={adjReason}
                  onChange={(e) => setAdjReason(e.target.value)}
                  placeholder="Reason"
                  className="rounded-lg border border-[#324261] bg-[#0B0F1A] px-3 py-1.5 text-xs text-white"
                />
              </div>
              <TacticalButton
                variant="accent"
                size="sm"
                className="mt-3"
                disabled={busy || !adjTeam.trim() || !adjPts.trim()}
                onClick={() =>
                  void act(
                    '/api/admin/adjust',
                    `Adjusted ${adjTeam} by ${adjPts} pts`,
                    { team: adjTeam, points: Number(adjPts), reason: adjReason },
                    () => { setAdjTeam(''); setAdjPts(''); setAdjReason(''); },
                  )
                }
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                Apply Adjustment
              </TacticalButton>
            </HudPanel>

            <HudPanel tone="default" className="p-5">
              <h2 className="font-heading mb-3 text-sm font-bold uppercase text-white">
                Disputes ({disputes.length})
              </h2>
              <div className="max-h-56 space-y-2 overflow-y-auto text-xs">
                {disputes.length === 0 ? (
                  <p className="text-[#94A3B8]">No disputes logged.</p>
                ) : (
                  disputes.map((d) => (
                    <div key={d.id} className="rounded-lg border border-[#243047] bg-[#0B0F1A] p-3">
                      <p className="text-white">
                        <span className="font-mono text-[#22D3EE]">#{d.id} {d.team_id || 'zone'}</span>: {d.text}
                      </p>
                      {d.ruling ? (
                        <p className="mt-1 text-emerald-300">Ruling: {d.ruling}</p>
                      ) : (
                        <div className="mt-2 flex gap-2">
                          <input
                            type="text"
                            value={rulingDrafts[d.id] || ''}
                            onChange={(e) => setRulingDrafts((p) => ({ ...p, [d.id]: e.target.value }))}
                            placeholder="Final ruling..."
                            className="flex-1 rounded border border-[#324261] bg-[#070B14] px-2 py-1 text-xs text-white"
                          />
                          <TacticalButton
                            variant="accent"
                            size="sm"
                            disabled={busy || !(rulingDrafts[d.id] || '').trim()}
                            onClick={() => void act(`/api/staff/dispute/${d.id}/rule`, `Dispute #${d.id} ruled`, { ruling: rulingDrafts[d.id] })}
                          >
                            Rule
                          </TacticalButton>
                        </div>
                      )}
                    </div>
                  ))
                )}
              </div>
            </HudPanel>
          </div>
        )}

        {/* Live Security Monitor (Admin Only) */}
        {isAdmin && <SecurityMonitorPanel enabled={Boolean(staff?.token && isAdmin)} />}

        {/* Dedicated Admin-Only Isolated Demo / Testing Section */}
        {isAdmin && (
          <HudPanel tone="gold" className="p-5">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <FlaskConical className="h-4 w-4 text-[#FACC15]" />
                <h2 className="font-heading text-sm font-bold uppercase tracking-wider text-[#FACC15]">
                  Demo / Testing Sandbox (Admin Only)
                </h2>
              </div>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[#FACC15]/50 bg-[#2B1F06]/90 px-3 py-0.5 font-mono text-[10px] font-bold text-[#FDE68A]">
                <Database className="h-3 w-3" />
                Isolated DB: {sandboxFeed.data?.isolated_db || 'sandbox/event.sqlite'}
              </span>
            </div>
            <p className="mb-3 text-xs text-[#CBD5E1]">
              Sample teams created here live exclusively in a separate rehearsal SQLite file and can never appear in the live roster, zone allocation, voting, scoring, or leaderboard.
            </p>
            <div className="flex flex-wrap items-end gap-2">
              <label className="text-[10px] font-bold uppercase text-[#94A3B8]">
                Sample Teams
                <select
                  value={sandboxTeams}
                  onChange={(e) => setSandboxTeams(e.target.value)}
                  className="ml-2 rounded border border-[#324261] bg-[#0B0F1A] px-2.5 py-1.5 text-xs text-white"
                >
                  <option value="12">12 Teams</option>
                  <option value="24">24 Teams</option>
                  <option value="60">60 Teams</option>
                </select>
              </label>
              <label className="text-[10px] font-bold uppercase text-[#94A3B8]">
                Zones
                <select
                  value={sandboxZones}
                  onChange={(e) => setSandboxZones(e.target.value)}
                  className="ml-2 rounded border border-[#324261] bg-[#0B0F1A] px-2.5 py-1.5 text-xs text-white"
                >
                  <option value="1">1</option>
                  <option value="2">2</option>
                  <option value="5">5</option>
                </select>
              </label>
              <TacticalButton
                variant="gold"
                size="sm"
                disabled={busy}
                onClick={() =>
                  void sandboxAct('/api/admin/sandbox/seed', `Seeded ${sandboxTeams} isolated sample teams`, {
                    teams: Number(sandboxTeams),
                    zones: Number(sandboxZones),
                  })
                }
              >
                <FlaskConical className="h-3.5 w-3.5" />
                Seed Isolated Sandbox
              </TacticalButton>
              <TacticalButton
                variant="ghost"
                size="sm"
                disabled={busy}
                onClick={() => void sandboxAct('/api/admin/sandbox/reset', 'Sandbox database cleared')}
              >
                <Trash2 className="h-3.5 w-3.5" />
                Reset Sandbox
              </TacticalButton>
              <TacticalButton
                variant="ghost"
                size="sm"
                disabled={busy}
                onClick={() => sandboxFeed.reload()}
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Refresh
              </TacticalButton>
            </div>

            {sandboxFeed.data && sandboxFeed.data.active ? (
              <div className="mt-4 space-y-3 border-t border-[#FACC15]/25 pt-3">
                <div className="flex flex-wrap gap-2 text-xs">
                  {sandboxFeed.data.zones.map((z) => (
                    <span key={z.zone} className="rounded-lg border border-[#324261] bg-[#0B0F1A] px-3 py-1 font-mono text-[#CBD5E1]">
                      Zone {z.zone}: {z.teams} ({z.crewmate} Crew / {z.impostor} Imp)
                    </span>
                  ))}
                </div>
                <div className="max-h-48 overflow-auto rounded-lg border border-[#243047]">
                  <table className="w-full min-w-[540px] border-collapse text-left text-[11px]">
                    <thead className="sticky top-0 bg-[#08111F] text-[10px] uppercase text-[#94A3B8]">
                      <tr>
                        <th className="p-2">Code</th>
                        <th className="p-2">Sandbox Team</th>
                        <th className="p-2">Zone</th>
                        <th className="p-2">Role</th>
                        <th className="p-2">Tier</th>
                      </tr>
                    </thead>
                    <tbody>
                      {sandboxFeed.data.rows.map((r) => (
                        <tr key={r.id} className="border-t border-[#243047]/70">
                          <td className="p-2 font-mono text-[#FACC15]">{r.id}</td>
                          <td className="p-2 text-white">{r.name}</td>
                          <td className="p-2 text-[#CBD5E1]">Zone {r.zone ?? '—'}</td>
                          <td className={`p-2 font-bold capitalize ${r.role === 'impostor' ? 'text-[#FF6B6B]' : 'text-emerald-300'}`}>{r.role}</td>
                          <td className="p-2 capitalize text-[#94A3B8]">{r.tier}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ) : (
              <p className="mt-3 text-xs text-[#94A3B8]">
                Sandbox is currently empty. Seed it only when testing or rehearsing.
              </p>
            )}
          </HudPanel>
        )}
      </main>
    </div>
  );
};
