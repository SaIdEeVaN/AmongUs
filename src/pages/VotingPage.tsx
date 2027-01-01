import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, Clock, MessageCircle, SkipForward, Vote } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { CrewmateSprite } from '@/assets/characters/CrewmateSprite';
import { LiveAlertsBanner } from '@/components/game/LiveAlertsBanner';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { useLiveGame } from '@/context/LiveContext';
import { useSound } from '@/context/SoundContext';
import { useToast } from '@/context/ToastContext';
import { formatMmSs, liveApi } from '@/services/liveClient';
import { SuitColor } from '@/types';

const SUIT_CYCLE: SuitColor[] = ['red', 'cyan', 'blue', 'emerald', 'violet', 'amber', 'orange', 'lime', 'pink', 'slate'];
const suitForId = (id: string): SuitColor => SUIT_CYCLE[(Number(id.replace(/\D+/g, '')) || 0) % SUIT_CYCLE.length];

const LiveVotingScreen: React.FC = () => {
  const navigate = useNavigate();
  const { teamState, rt, reloadTeamState } = useLiveGame();
  const { playSfx } = useSound();
  const { pushToast } = useToast();

  const [pick, setPick] = useState<string | null>(null);
  const [mod, setMod] = useState('');
  const [win, setWin] = useState('');
  const [busy, setBusy] = useState(false);
  const [receipt, setReceipt] = useState<string | null>(null);
  const [whisper, setWhisper] = useState('');
  const [whisperBusy, setWhisperBusy] = useState(false);

  const voting = teamState?.voting;
  const ev = teamState?.event;
  const isGhost = Boolean(teamState?.team.ghost);
  const lockAt = ev?.voting_lock ?? 1740;
  const opensAt = ev?.voting_at ?? 1650;
  const open = Boolean(voting?.open && !isGhost && ev?.status === 'running' && rt < lockAt);
  const savedTarget = voting?.mine ? voting.mine.target ?? 'skip' : null;
  const wordsCount = whisper.trim() ? whisper.trim().split(/\s+/).length : 0;

  const submitVote = async () => {
    if (!open || !pick || busy) return;
    setBusy(true);
    try {
      await liveApi('/api/vote', {
        method: 'POST',
        body: {
          target: pick === 'skip' ? null : pick,
          module: mod || null,
          window: win ? Number(win) : null,
        },
      });
      setReceipt(pick);
      playSfx('vote');
      pushToast('VOTE SAVED', `Server recorded ballot for ${pick === 'skip' ? 'Skip' : pick}.`, 'cyan');
      reloadTeamState();
    } catch (e) {
      pushToast('VOTE REJECTED', (e as Error).message, 'danger');
    } finally {
      setBusy(false);
    }
  };

  const sendWhisper = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!whisper.trim() || wordsCount > 10 || whisperBusy) return;
    setWhisperBusy(true);
    try {
      await liveApi('/api/whisper', { method: 'POST', body: { text: whisper.trim() } });
      setWhisper('');
      pushToast('WHISPER SENT', 'Queued for moderator screening (anonymous).', 'cyan');
    } catch (e2) {
      pushToast('WHISPER FAILED', (e2 as Error).message, 'danger');
    } finally {
      setWhisperBusy(false);
    }
  };

  if (!teamState || !voting || !ev) {
    return (
      <div className="relative flex min-h-screen flex-col overflow-x-hidden">
        <SpaceshipBridgeBackground variant="meeting" scene="meeting" scrim="light" />
        <Navbar />
        <main className="relative z-10 mx-auto flex max-w-4xl flex-1 items-center justify-center p-8 text-sm text-[#94A3B8]">
          Loading zone voting ballot...
        </main>
      </div>
    );
  }

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="meeting" scene="meeting" scrim="light" />
      <Navbar />

      <main className="relative z-10 mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6">
        <LiveAlertsBanner />

        <HudPanel tone="red" className="mb-6 p-5">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-xl border-2 border-[#070A12] bg-[#FF3B3B] text-white">
                <AlertTriangle className="h-6 w-6" />
              </div>
              <div>
                <span className="font-heading text-[11px] font-bold uppercase tracking-[0.24em] text-[#FF8A8A]">
                  Emergency Meeting · Zone {teamState.team.zone ?? '—'}
                </span>
                <h1 className="font-display game-title-stroke text-3xl uppercase tracking-wider text-white sm:text-4xl">
                  Voting · Round {ev.round}
                </h1>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <StatusBadge
                label={`${voting.turnout?.cast ?? 0}/${voting.turnout?.eligible ?? 0} Voted`}
                tone="cyan"
              />
              {ev.status === 'running' && (
                <div className="flex items-center gap-2 rounded-xl border border-[#FF3B3B]/60 bg-[#0B0F1A]/90 px-3.5 py-1.5 font-mono text-sm font-bold text-[#FF6B6B]">
                  <Clock className="h-4 w-4" />
                  {open
                    ? `Locks in ${formatMmSs(Math.max(0, lockAt - rt))}`
                    : rt < opensAt
                      ? `Opens in ${formatMmSs(Math.max(0, opensAt - rt))}`
                      : 'Locked'}
                </div>
              )}
            </div>
          </div>
        </HudPanel>

        {isGhost && (
          <HudPanel tone="cyan" className="mb-6 p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="font-heading flex items-center gap-2 text-sm font-bold uppercase text-violet-300">
                  <MessageCircle className="h-4 w-4" />
                  Ghost Whisper (No Voting Access)
                </h2>
                <p className="mt-1 text-xs text-[#CBD5E1]">
                  Ejected Crewmates cannot vote, but may send one anonymous 10-word whisper per round for moderator screening.
                </p>
              </div>
              <span className={`font-mono text-xs font-bold ${wordsCount > 10 ? 'text-[#FF6B6B]' : 'text-[#22D3EE]'}`}>
                {wordsCount} / 10 words
              </span>
            </div>
            <form className="mt-3 flex flex-wrap gap-2" onSubmit={(e) => void sendWhisper(e)}>
              <input
                type="text"
                value={whisper}
                onChange={(e) => setWhisper(e.target.value)}
                placeholder="Ten words for the living..."
                className="flex-1 rounded-lg border border-[#324261] bg-[#0B0F1A] px-3 py-2 text-xs text-white outline-none focus:border-violet-400"
              />
              <TacticalButton variant="accent" size="sm" type="submit" disabled={whisperBusy || wordsCount === 0 || wordsCount > 10}>
                Send Whisper
              </TacticalButton>
            </form>
          </HudPanel>
        )}

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
          {(voting.candidates || []).map((t) => {
            const activePick = (pick ?? savedTarget) === t.id;
            return (
              <button
                key={t.id}
                type="button"
                disabled={!open || busy}
                onClick={() => {
                  playSfx('click');
                  setPick(t.id);
                }}
                className={`relative flex flex-col items-center gap-2 rounded-2xl border-2 p-4 text-center transition disabled:cursor-not-allowed ${
                  activePick
                    ? 'border-amber-400 bg-amber-500/20 shadow-[0_0_20px_rgba(251,191,36,0.3)]'
                    : 'border-[#070A12] bg-[#0B0F1A]/90 ring-1 ring-inset ring-[#243047] hover:border-[#00E5FF]'
                }`}
              >
                <CrewmateSprite variant={suitForId(t.id)} pose="idle" className="h-14 w-12" />
                <span className="font-mono text-xs font-bold text-[#22D3EE]">{t.id}</span>
                <span className="font-heading text-sm font-bold text-white">{t.name}</span>
                <span className="text-[10px] text-[#94A3B8]">{t.members.join(' & ')}</span>
                {savedTarget === t.id && (
                  <span className="rounded bg-emerald-400 px-2 py-0.5 text-[9px] font-extrabold uppercase text-[#05260f]">
                    Saved
                  </span>
                )}
              </button>
            );
          })}
          {(voting.ghosts || []).filter((g) => g.id !== teamState.team.id).map((g) => (
            <div
              key={g.id}
              className="flex flex-col items-center gap-2 rounded-2xl border-2 border-[#070A12] bg-[#0B0F1A]/55 p-4 text-center opacity-55"
            >
              <CrewmateSprite variant={suitForId(g.id)} pose="floating" className="h-14 w-12" />
              <span className="font-mono text-xs font-bold text-[#94A3B8]">{g.id}</span>
              <span className="font-heading text-sm font-bold text-[#CBD5E1]">{g.name}</span>
              <span className="text-[10px] font-bold uppercase text-[#FF6B6B]">Ejected</span>
            </div>
          ))}
        </div>

        {open && (
          <HudPanel tone="default" className="mt-5 p-5">
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div>
                <label className="font-heading mb-1.5 block text-[11px] font-bold uppercase tracking-wider text-[#94A3B8]">
                  Optional Evidence — Suspected Module (+5 pts with window)
                </label>
                <select
                  value={mod}
                  onChange={(e) => setMod(e.target.value)}
                  className="w-full rounded-lg border border-[#324261] bg-[#0B0F1A] px-3 py-2 text-xs text-white"
                >
                  <option value="">Not sure</option>
                  {(voting.modules || []).map((m) => (
                    <option key={m} value={m}>{m}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="font-heading mb-1.5 block text-[11px] font-bold uppercase tracking-wider text-[#94A3B8]">
                  Optional Evidence — Drop Window
                </label>
                <select
                  value={win}
                  onChange={(e) => setWin(e.target.value)}
                  className="w-full rounded-lg border border-[#324261] bg-[#0B0F1A] px-3 py-2 text-xs text-white"
                >
                  <option value="">Not sure</option>
                  {(voting.windows || []).map((w) => (
                    <option key={w.id} value={String(w.id)}>{w.label}</option>
                  ))}
                </select>
              </div>
            </div>

            <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
              <div className="text-xs font-semibold text-[#CBD5E1]">
                {receipt || savedTarget ? (
                  <span className="inline-flex items-center gap-1.5 text-emerald-300">
                    <CheckCircle2 className="h-4 w-4" />
                    Ballot receipt saved: <strong>{(receipt || savedTarget) === 'skip' ? 'Skip' : (receipt || savedTarget)}</strong>
                  </span>
                ) : (
                  '1/3 of valid votes ejects the leader; ties eject nobody; Skip counts as valid.'
                )}
              </div>
              <div className="flex gap-2">
                <TacticalButton
                  variant={pick === 'skip' ? 'gold' : 'ghost'}
                  size="sm"
                  disabled={busy}
                  onClick={() => setPick('skip')}
                >
                  <SkipForward className="h-3.5 w-3.5" />
                  Skip Vote
                </TacticalButton>
                <TacticalButton variant="primary" size="md" disabled={busy || !pick} onClick={() => void submitVote()}>
                  <Vote className="h-4 w-4" />
                  {busy ? 'Saving...' : 'Lock Vote'}
                </TacticalButton>
              </div>
            </div>
          </HudPanel>
        )}

        <div className="mt-6 flex justify-center gap-3">
          <TacticalButton variant="ghost" size="sm" onClick={() => navigate('/clue-reveal')}>
            Back to Clue Reveal
          </TacticalButton>
          <TacticalButton variant="accent" size="sm" onClick={() => navigate('/elimination')}>
            View Vote Result
          </TacticalButton>
        </div>
      </main>
    </div>
  );
};

export const VotingPage: React.FC = () => <LiveVotingScreen />;
