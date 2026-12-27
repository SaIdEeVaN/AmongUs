import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, Clock, SkipForward, Vote, CheckCircle2, Eye, ArrowRight } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { CrewmateSprite } from '@/assets/characters/CrewmateSprite';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { GameTaskBar } from '@/components/ui/GameTaskBar';
import { LiveAlertsBanner } from '@/components/game/LiveAlertsBanner';
import { GhostWhisperBox } from '@/components/game/GhostWhisperBox';
import { useLiveGame } from '@/context/LiveContext';
import { useSound } from '@/context/SoundContext';
import { useToast } from '@/context/ToastContext';
import { api, mmss } from '@/services/liveApi';
import { teamSuitColor } from '@/utils/crewSuit';

type BallotDraft = {
  pick: string | null;
  mod: string;
  win: string;
};

function fromMine(mine?: { target: string | null; module: string | null; window: number | null } | null): BallotDraft {
  return {
    pick: mine ? mine.target ?? 'skip' : null,
    mod: mine?.module ?? '',
    win: mine?.window != null ? String(mine.window) : '',
  };
}

export const VotingPage: React.FC = () => {
  const { state, rt } = useLiveGame();
  const { playSfx } = useSound();
  const { pushToast } = useToast();

  const [edits, setEdits] = useState<BallotDraft | null>(null);
  const [receipt, setReceipt] = useState<BallotDraft | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const mine = state?.voting.mine;
  useEffect(() => {
    setReceipt(null);
  }, [mine?.target, mine?.module, mine?.window]);

  if (!state) return null;

  const ev = state.event;
  const team = state.team;
  const { candidates = [], ghosts = [], modules = [], windows = [], turnout = { cast: 0, eligible: 0 } } =
    state.voting;

  const opensAt = ev.voting_at ?? 1650;
  const lockAt = ev.voting_lock ?? 1740;
  const open = state.voting.open && !team.ghost && ev.status === 'running' && rt < lockAt;

  const saved = receipt || fromMine(mine);
  const draft = open && edits ? edits : saved;
  const unchanged = saved.pick === draft.pick && saved.mod === draft.mod && saved.win === draft.win;

  const updateDraft = (key: keyof BallotDraft, val: string) => {
    setEdits({ ...draft, [key]: val });
    setError('');
    if (key === 'pick') playSfx('click');
  };

  const handleSaveVote = async () => {
    if (!open || busy || !draft.pick || unchanged) return;
    setBusy(true);
    setError('');
    try {
      await api('/api/vote', {
        method: 'POST',
        body: {
          target: draft.pick === 'skip' ? null : draft.pick,
          module: draft.mod || null,
          window: draft.win ? Number(draft.win) : null,
        },
      });
      setReceipt(draft);
      setEdits(null);
      playSfx('vote');
      pushToast(
        'BALLOT SAVED',
        `Voted for ${draft.pick === 'skip' ? 'Skip' : draft.pick}. Editable until ${mmss(lockAt)}.`,
        'cyan',
      );
    } catch (e: any) {
      playSfx('err');
      setError(e?.message || 'Vote submission failed.');
    } finally {
      setBusy(false);
    }
  };

  const notify = (msg: string, tone: 'ok' | 'err' = 'ok', title?: string) => {
    pushToast(title || (tone === 'err' ? 'HOLD ON' : 'DONE'), msg, tone === 'err' ? 'danger' : 'success');
  };

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="meeting" scene="meeting" scrim="light" />
      <Navbar />
      <LiveAlertsBanner state={state} rt={rt} />

      <main className="relative z-10 mx-auto w-full max-w-6xl flex-1 space-y-6 px-4 py-8 sm:px-6">
        <HudPanel tone="red" className="p-5">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-xl border-2 border-[#070A12] bg-[#FF3B3B] text-white shadow-[0_3px_0_#7F1D1D]">
                <AlertTriangle className="h-6 w-6" />
              </div>
              <div>
                <span className="font-heading text-[11px] font-bold uppercase tracking-[0.22em] text-[#FF6B6B]">
                  Screen 10 · Emergency Meeting {team.zone ? `· Zone ${team.zone}` : ''}
                </span>
                <h1 className="font-display game-title-stroke text-2xl uppercase tracking-wider text-[#E2E8F0] sm:text-3xl">
                  VOTING {ev.round ? `· Round ${ev.round}` : ''}
                </h1>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              {open && (
                <div className="flex items-center gap-2 rounded-xl border-2 border-[#070A12] bg-[#0B0F1A] px-3.5 py-2">
                  <Clock className="h-4 w-4 text-[#FF3B3B]" />
                  <span className="text-xs font-bold text-[#94A3B8]">Locks in</span>
                  <span className="font-mono text-base font-bold text-[#E2E8F0]" role="timer">
                    {mmss(Math.ceil(lockAt - rt))}
                  </span>
                </div>
              )}
              {turnout.eligible > 0 && (
                <StatusBadge label={`${turnout.cast}/${turnout.eligible} Voted`} tone="cyan" />
              )}
            </div>
          </div>

          <div className="mt-4 grid items-center gap-3 border-t border-[#243047] pt-3 md:grid-cols-12">
            <p className="text-xs font-medium text-[#94A3B8] md:col-span-7">
              Rule: One ballot per active squad. Ejection requires the{' '}
              <strong className="text-[#E2E8F0]">highest vote total AND at least one-third (1/3)</strong> of valid
              votes; ties or Skip winners eject nobody.
            </p>
            <div className="md:col-span-5">
              <GameTaskBar
                label="Ballots Locked"
                completed={turnout.cast}
                total={Math.max(1, turnout.eligible)}
                tone="cyan"
              />
            </div>
          </div>
        </HudPanel>

        {team.ghost ? (
          <HudPanel tone="red" className="flex flex-wrap items-center gap-4 p-5">
            <CrewmateSprite variant={teamSuitColor(team.id)} pose="ghost" className="h-20 w-16 shrink-0" />
            <div>
              <h2 className="font-display text-3xl uppercase text-white">Ejected — Ghost Status</h2>
              <p className="mt-1 text-xs text-[#94A3B8]">
                Your squad cannot cast votes. You can continue solving bugs for 50% fix points and post one
                10-word Ghost Whisper per round.
              </p>
            </div>
          </HudPanel>
        ) : !open ? (
          <div
            role="status"
            className="rounded-xl border border-amber-500/50 bg-[#3A2C08]/85 px-4 py-3 text-xs font-bold text-amber-200"
          >
            {!ev.round
              ? 'The first ballot opens once Round 1 begins.'
              : ev.status === 'running' && rt < opensAt
                ? `Voting opens at ${mmss(opensAt)} on the round clock.`
                : 'Voting has closed for this round.'}
          </div>
        ) : null}

        {state.resolution && (
          <div className="flex justify-center">
            <Link to="/result">
              <TacticalButton variant="primary" size="lg">
                View Official Vote Tally & Result
                <ArrowRight className="h-4 w-4" />
              </TacticalButton>
            </Link>
          </div>
        )}

        {/* Saved Vote Summary when closed */}
        {!open && saved.pick && !team.ghost && (
          <HudPanel tone="cyan" className="flex flex-wrap items-center gap-3 p-4 text-xs font-bold">
            <span>Your Saved Vote:</span>
            <StatusBadge label={saved.pick === 'skip' ? 'Skip' : saved.pick} tone="ready" />
            <span className="text-[#94A3B8]">Module · {saved.mod || 'Not sure'}</span>
            <span className="text-[#94A3B8]">
              Window · {windows.find((w) => String(w.id) === saved.win)?.label || 'Not sure'}
            </span>
          </HudPanel>
        )}

        {/* Active Squad Cards & Ejected Ghost Cards */}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
          {candidates.map((t) => {
            const picked = draft.pick === t.id;
            const isSaved = saved.pick === t.id;
            return (
              <button
                key={t.id}
                type="button"
                disabled={!open || busy}
                aria-pressed={picked}
                onClick={() => updateDraft('pick', t.id)}
                className={`relative flex flex-col items-center gap-2 rounded-2xl border-2 p-4 text-center transition sm:flex-row sm:text-left ${
                  picked
                    ? 'border-[#FACC15] bg-[#2B1D09]/95 shadow-[0_0_24px_rgba(250,204,21,0.25)]'
                    : 'border-[#070A12] bg-[#0B0F1A]/90 ring-1 ring-inset ring-[#243047] hover:ring-[#00E5FF]'
                } disabled:cursor-default`}
              >
                {(picked || isSaved) && (
                  <span
                    className={`absolute -top-2 right-2 rounded px-2 py-0.5 text-[10px] font-extrabold uppercase text-[#070A12] ${
                      isSaved ? 'bg-emerald-400' : 'bg-[#FACC15]'
                    }`}
                  >
                    {isSaved ? 'Saved' : 'Selected'}
                  </span>
                )}
                <CrewmateSprite variant={teamSuitColor(t.id)} selected={picked} className="h-16 w-14 shrink-0" />
                <div className="min-w-0 flex-1">
                  <div className="font-mono text-xs font-bold text-[#00E5FF]">{t.id}</div>
                  <div className="font-heading truncate text-sm font-bold text-[#E2E8F0]">{t.name}</div>
                  {t.members && (
                    <div className="truncate text-[11px] text-[#94A3B8]">{t.members.join(' & ')}</div>
                  )}
                </div>
              </button>
            );
          })}

          {ghosts
            .filter((g) => g.id !== team.id)
            .map((g) => (
              <div
                key={g.id}
                className="flex flex-col items-center gap-2 rounded-2xl border border-[#243047] bg-[#0B0F1A]/60 p-4 text-center opacity-70 sm:flex-row sm:text-left"
              >
                <CrewmateSprite variant={teamSuitColor(g.id)} pose="ghost" className="h-16 w-14 shrink-0" />
                <div className="min-w-0 flex-1">
                  <div className="font-mono text-xs font-bold text-[#94A3B8]">{g.id}</div>
                  <div className="font-heading truncate text-sm font-bold text-[#E2E8F0]">{g.name}</div>
                  <div className="text-[10px] font-bold uppercase text-[#FF6B6B]">Ejected</div>
                </div>
              </div>
            ))}
        </div>

        {/* Evidence Bonus + Sticky Confirm Receipt */}
        {open && (
          <>
            <HudPanel tone="cyan" className="p-5">
              <div className="font-heading flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#00E5FF]">
                <Eye className="h-4 w-4" />
                Evidence Declaration (Optional · +5 Bonus Pts)
              </div>
              <p className="mt-1 text-xs text-[#94A3B8]">
                Earn 20 pts for identifying an Impostor, plus 5 bonus pts when both suspected module and drop window
                match.
              </p>
              <div className="mt-4 grid gap-4 md:grid-cols-2">
                <div>
                  <div className="mb-2 text-[11px] font-bold uppercase text-[#94A3B8]">Suspected Module</div>
                  <div className="flex flex-wrap gap-2">
                    {[{ value: '', label: 'Not sure' }, ...modules.map((m) => ({ value: m, label: m }))].map((opt) => (
                      <button
                        key={opt.label}
                        type="button"
                        onClick={() => updateDraft('mod', opt.value)}
                        className={`rounded-lg border px-3 py-1.5 text-xs font-semibold capitalize transition ${
                          draft.mod === opt.value
                            ? 'border-[#FACC15] bg-[#FACC15]/15 text-[#FACC15]'
                            : 'border-[#324261] bg-[#0B0F1A] text-[#94A3B8]'
                        }`}
                      >
                        {opt.label}
                      </button>
                    ))}
                  </div>
                </div>
                <div>
                  <div className="mb-2 text-[11px] font-bold uppercase text-[#94A3B8]">Suspected Drop Window</div>
                  <div className="flex flex-wrap gap-2">
                    {[{ value: '', label: 'Not sure' }, ...windows.map((w) => ({ value: String(w.id), label: w.label }))].map(
                      (opt) => (
                        <button
                          key={opt.label}
                          type="button"
                          onClick={() => updateDraft('win', opt.value)}
                          className={`rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                            draft.win === opt.value
                              ? 'border-[#FACC15] bg-[#FACC15]/15 text-[#FACC15]'
                              : 'border-[#324261] bg-[#0B0F1A] text-[#94A3B8]'
                          }`}
                        >
                          {opt.label}
                        </button>
                      ),
                    )}
                  </div>
                </div>
              </div>
            </HudPanel>

            <div className="sticky bottom-3 z-20 flex flex-wrap items-center justify-between gap-3 rounded-2xl border-2 border-[#FF3B3B]/60 bg-[#0B0F1A]/95 p-4 shadow-[0_10px_30px_rgba(0,0,0,0.8)]">
              <div className="text-xs font-bold" role="status">
                {saved.pick ? (
                  <span className="flex items-center gap-1.5 text-emerald-400">
                    <CheckCircle2 className="h-4 w-4" />
                    Ballot Receipt Saved · {saved.pick === 'skip' ? 'Skip' : saved.pick}
                    {unchanged ? ` (Editable until ${mmss(lockAt)})` : ' (Unsaved changes)'}
                  </span>
                ) : draft.pick ? (
                  <span className="text-[#FACC15]">
                    Selected: {draft.pick === 'skip' ? 'Skip' : draft.pick} · Save to lock ballot
                  </span>
                ) : (
                  <span className="text-[#94A3B8]">Choose a suspect team or Skip, then save.</span>
                )}
                {error && <p className="mt-1 text-[#FF8A8A]">{error}</p>}
              </div>

              <div className="flex items-center gap-2.5">
                <TacticalButton
                  variant={draft.pick === 'skip' ? 'gold' : 'ghost'}
                  size="sm"
                  disabled={busy}
                  onClick={() => updateDraft('pick', 'skip')}
                >
                  <SkipForward className="h-3.5 w-3.5" />
                  Skip Vote
                </TacticalButton>
                <TacticalButton
                  variant="primary"
                  size="md"
                  disabled={busy || !draft.pick || unchanged}
                  onClick={() => void handleSaveVote()}
                >
                  <Vote className="h-4 w-4" />
                  {busy
                    ? 'Saving…'
                    : unchanged && saved.pick
                      ? 'Vote Saved'
                      : draft.pick
                        ? `Save Vote · ${draft.pick === 'skip' ? 'Skip' : draft.pick}`
                        : 'Save Vote'}
                </TacticalButton>
              </div>
            </div>
          </>
        )}

        {team.ghost && <GhostWhisperBox toast={notify} />}
      </main>
    </div>
  );
};
