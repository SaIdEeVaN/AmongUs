import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { AlertTriangle, CheckCircle2, Clock, SkipForward, Users, Vote } from 'lucide-react';
import { SpaceshipBridgeBackground } from '@/assets/backgrounds/SpaceshipBridgeBackground';
import { CrewmateSprite } from '@/assets/characters/CrewmateSprite';
import { Navbar } from '@/components/layout/Navbar';
import { HudPanel } from '@/components/ui/HudPanel';
import { TacticalButton } from '@/components/ui/TacticalButton';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { GameTaskBar } from '@/components/ui/GameTaskBar';
import { DEMO_MODE } from '@/config/runtimeMode';
import { useGame } from '@/context/GameContext';
import { useSound } from '@/context/SoundContext';
import { useToast } from '@/context/ToastContext';
import { SKIP, votesNeeded } from '@/rules/voting';
import { formatTimer } from '@/utils/formatters';

export const VotingPage: React.FC = () => {
  const navigate = useNavigate();
  const {
    teams,
    currentTeam,
    isAdmin,
    isSpectator,
    currentRound,
    votes,
    castZoneVote,
    simulateRemainingVotes,
    resolveZoneVoting,
  } = useGame();
  const { playSfx } = useSound();
  const { pushToast } = useToast();
  const reduceMotion = useReducedMotion();

  const [selectedSuspect, setSelectedSuspect] = useState<string | null>(null);
  const [voteTimer, setVoteTimer] = useState(5 * 60);
  const [meetingIntro, setMeetingIntro] = useState(!reduceMotion);

  useEffect(() => {
    if (!reduceMotion) {
      playSfx('emergency');
      const t = window.setTimeout(() => setMeetingIntro(false), 850);
      return () => window.clearTimeout(t);
    }
  }, [reduceMotion]);

  useEffect(() => {
    const id = window.setInterval(() => {
      setVoteTimer((t) => (t > 0 ? t - 1 : 0));
    }, 1000);
    return () => window.clearInterval(id);
  }, []);

  const zone = currentTeam.zone;
  const zoneTeams = teams.filter((t) => t.zone === zone);
  const activeTeams = zoneTeams.filter((t) => !t.eliminated);
  const zoneVotes = votes[zone] || {};
  const myLockedVote = zoneVotes[currentTeam.id];
  const votesCastCount = activeTeams.filter((t) => Boolean(zoneVotes[t.id])).length;

  const tallyByTarget: Record<string, number> = {};
  Object.values(zoneVotes).forEach((target) => {
    tallyByTarget[target] = (tallyByTarget[target] || 0) + 1;
  });

  const handleConfirmVote = () => {
    if (!selectedSuspect || isSpectator) return;
    castZoneVote(zone, currentTeam.id, selectedSuspect);
    playSfx('vote');
    pushToast('VOTE LOCKED!', `Ballot cast for ${selectedSuspect}`, 'cyan');
  };

  const handleResolveAndReveal = () => {
    resolveZoneVoting(zone);
    navigate('/elimination');
  };

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SpaceshipBridgeBackground variant="meeting" scene="meeting" scrim="light" />
      <Navbar />

      {/* Emergency Meeting Banner Intro */}
      <AnimatePresence>
        {meetingIntro && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setMeetingIntro(false)}
            className="fixed inset-0 z-50 flex cursor-pointer items-center justify-center bg-[#070A12]/85 backdrop-blur-xs"
          >
            <motion.div
              initial={{ scale: 0.78, rotate: -3 }}
              animate={{ scale: 1, rotate: 0 }}
              exit={{ scale: 1.08, opacity: 0 }}
              transition={{ type: 'spring', stiffness: 180, damping: 16 }}
              className="rounded-2xl border-4 border-[#070A12] bg-[#FF3B3B] px-10 py-6 text-center shadow-[0_8px_0_#7F1D1D,0_0_50px_rgba(255,59,59,0.65)]"
            >
              <AlertTriangle className="mx-auto h-12 w-12 text-white" />
              <div className="font-display game-title-stroke mt-2 text-4xl uppercase tracking-wider text-white sm:text-6xl">
                Emergency Meeting!
              </div>
              <p className="font-heading mt-1 text-xs font-bold uppercase tracking-widest text-white/90">
                Zone {zone} · Round {currentRound} Suspicion Vote
              </p>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      <main className="relative z-10 mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6">
        <HudPanel tone="red" className="mb-6 p-5">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <motion.div
                animate={reduceMotion ? undefined : { opacity: [0.65, 1, 0.65] }}
                transition={{ duration: 1.8, repeat: Infinity }}
                className="flex h-12 w-12 items-center justify-center rounded-xl border-2 border-[#070A12] bg-[#FF3B3B] text-white shadow-[0_3px_0_#7F1D1D]"
              >
                <AlertTriangle className="h-6 w-6" />
              </motion.div>
              <div>
                <span className="font-heading text-[11px] font-bold uppercase tracking-[0.22em] text-[#FF6B6B]">
                  Screen 10 · Emergency Zone Meeting
                </span>
                <h1 className="font-display game-title-stroke text-2xl uppercase tracking-wider text-[#E2E8F0] sm:text-3xl">
                  VOTING — Round {currentRound} (Zone {zone})
                </h1>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <div className="flex items-center gap-2 rounded-xl border-2 border-[#070A12] bg-[#0B0F1A] px-3.5 py-2">
                <Clock className="h-4 w-4 text-[#FF3B3B]" />
                <span className="font-mono text-base font-bold text-[#E2E8F0]">
                  {formatTimer(voteTimer)}
                </span>
              </div>
              <StatusBadge
                label={`${votesCastCount}/${activeTeams.length} Voted`}
                tone="cyan"
              />
            </div>
          </div>

          <div className="mt-4 grid grid-cols-1 items-center gap-3 border-t border-[#243047] pt-3 md:grid-cols-12">
            <p className="text-xs font-medium text-[#94A3B8] md:col-span-7">
              Protocol: One vote per active team. The leader is ejected with at least one third of the
              valid votes (
              <strong className="text-[#E2E8F0]">{votesNeeded(activeTeams.length)}</strong> if all{' '}
              {activeTeams.length} teams vote). A tie, or Skip in the lead, ejects nobody.
            </p>
            <div className="md:col-span-5">
              <GameTaskBar
                label="Ballots Locked"
                completed={votesCastCount}
                total={activeTeams.length}
                tone="cyan"
              />
            </div>
          </div>
        </HudPanel>

        {/* Character Voting Grid */}
        <div className="grid gap-3.5 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4">
          {zoneTeams.map((team) => {
            const isSelected = selectedSuspect === team.id;
            const isVotedTarget = myLockedVote === team.id;
            const voteCount = tallyByTarget[team.id] || 0;
            const isMe = team.id === currentTeam.id;
            const disabled = team.eliminated || isMe || isSpectator || Boolean(myLockedVote);

            return (
              <motion.button
                key={team.id}
                type="button"
                disabled={disabled}
                whileHover={disabled ? undefined : { y: -3, scale: 1.01 }}
                whileTap={disabled ? undefined : { scale: 0.98 }}
                onClick={() => {
                  playSfx('click');
                  setSelectedSuspect(team.id);
                }}
                className={`relative flex flex-col items-center rounded-2xl border-2 p-4 text-center shadow-[0_4px_0_#070A12] transition disabled:cursor-not-allowed ${
                  team.eliminated
                    ? 'border-[#243047]/60 bg-[#0B0F1A]/60 opacity-45'
                    : isVotedTarget
                      ? 'border-[#FF3B3B] bg-[#FF3B3B]/20 shadow-[0_4px_0_#7F1D1D,0_0_24px_rgba(255,59,59,0.35)]'
                      : isSelected
                        ? 'border-[#00E5FF] bg-[#00E5FF]/18 shadow-[0_4px_0_#0E7490,0_0_22px_rgba(0,229,255,0.32)]'
                        : 'border-[#070A12] bg-[#151C2B]/90 ring-1 ring-inset ring-[#324261] hover:ring-[#00E5FF]/60'
                }`}
              >
                {zoneVotes[team.id] && !team.eliminated && (
                  <span className="font-heading absolute right-2.5 top-2.5 rounded-md border border-[#070A12] bg-emerald-500 px-2 py-0.5 text-[10px] font-bold uppercase text-[#070A12]">
                    I Voted
                  </span>
                )}

                <CrewmateSprite
                  variant={team.suitColor}
                  pose={team.eliminated ? 'ghost' : isSelected ? 'walk' : 'idle'}
                  selected={isSelected}
                  className="h-20 w-16"
                />

                <span className="font-mono mt-2 text-xs font-bold text-[#00E5FF]">
                  {team.id}
                </span>
                <span className="font-heading text-sm font-bold text-[#E2E8F0]">{team.name}</span>
                <span className="mt-0.5 text-[11px] text-[#94A3B8]">
                  {team.eliminated
                    ? 'ELIMINATED'
                    : isMe
                      ? 'Your squad'
                    : `${team.members[0].name.split(' ')[0]} & ${team.members[1].name.split(' ')[0]}`}
                </span>

                {voteCount > 0 && (
                  <span className="mt-2 inline-flex items-center gap-1 rounded-full border border-[#FF3B3B]/55 bg-[#FF3B3B]/20 px-2.5 py-0.5 text-[11px] font-bold text-[#FF8A8A]">
                    <Users className="h-3 w-3" />
                    {voteCount} {voteCount === 1 ? 'Vote' : 'Votes'}
                  </span>
                )}
              </motion.button>
            );
          })}
        </div>

        {/* Voting Action Bar */}
        <HudPanel tone="default" className="mt-6 p-5">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                disabled={isSpectator || Boolean(myLockedVote)}
                onClick={() => {
                  playSfx('click');
                  setSelectedSuspect(SKIP);
                }}
                className={`font-heading inline-flex items-center gap-2 rounded-xl border-2 px-4 py-2 text-xs font-bold uppercase tracking-wider shadow-[0_3px_0_#070A12] transition disabled:opacity-50 ${
                  selectedSuspect === 'SKIP' || myLockedVote === 'SKIP'
                    ? 'border-[#070A12] bg-amber-400 text-[#070A12]'
                    : 'border-[#070A12] bg-[#0B0F1A] text-[#94A3B8] ring-1 ring-inset ring-[#324261] hover:text-[#E2E8F0]'
                }`}
              >
                <SkipForward className="h-4 w-4" />
                Skip Vote ({tallyByTarget['SKIP'] || 0})
              </button>

              {myLockedVote ? (
                <span className="inline-flex items-center gap-1.5 text-xs font-bold text-emerald-400">
                  <CheckCircle2 className="h-4 w-4" />
                  Ballot locked for {myLockedVote}
                </span>
              ) : (
                <TacticalButton
                  variant="primary"
                  size="md"
                  disabled={!selectedSuspect || isSpectator}
                  onClick={handleConfirmVote}
                >
                  <Vote className="h-4 w-4" />
                  Confirm Vote
                </TacticalButton>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              {DEMO_MODE && (
                <>
                  <TacticalButton
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      simulateRemainingVotes(zone, false);
                      pushToast('BALLOTS SIMULATED', `Zone ${zone} votes populated`, 'cyan');
                    }}
                  >
                    Simulate Zone Votes
                  </TacticalButton>
                  <TacticalButton
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      simulateRemainingVotes(zone, true);
                      pushToast('TIE SIMULATED', 'The top two suspects are level', 'gold');
                    }}
                  >
                    Simulate Tie
                  </TacticalButton>
                </>
              )}
              {DEMO_MODE || isAdmin ? (
                <TacticalButton variant="accent" size="md" onClick={handleResolveAndReveal}>
                  Tally Votes & Reveal
                </TacticalButton>
              ) : (
                <span className="text-xs text-[#94A3B8]">
                  The organizer tallies the votes when the ballot closes.
                </span>
              )}
            </div>
          </div>
        </HudPanel>
      </main>
    </div>
  );
};
