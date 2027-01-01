import React, { useState } from 'react';
import {
  Play,
  Pause,
  RotateCw,
  OctagonAlert,
  Scissors,
  Sparkles,
  Flame,
} from 'lucide-react';
import { useEvent } from '../../context/EventContext';
import { useAuth } from '../../context/AuthContext';
import { PageHeader } from '../../components/common/PageHeader';
import { HudPanel } from '../../components/common/HudPanel';
import { StatusBadge } from '../../components/common/StatusBadge';
import { NeonButton } from '../../components/common/NeonButton';
import { AnimatedDigits } from '../../components/animations/AnimatedDigits';
import { ConfirmModal } from '../../components/modals/ConfirmModal';
import { formatTimeMMSS } from '../../utils/formatters';

export function RoundControl() {
  const { adminSession, canAdmin } = useAuth();
  const {
    roundState,
    chaosCards,
    activeChaosCard,
    startRound,
    pauseRound,
    resumeRound,
    panicFreeze,
    toggleReactorAlert,
    trimClueReveal,
    announceChaosCard,
    setRoundNumber,
  } = useEvent();

  const [selectedChaosIdx, setSelectedChaosIdx] = useState(roundState.chaosCardIndex);
  const [modalAction, setModalAction] = useState(null);
  const [freezePhrase, setFreezePhrase] = useState('');

  const actor = adminSession?.displayName || 'Admin';
  const canFreeze = canAdmin('panic_freeze');
  const canChaos = canAdmin('announce_chaos');

  const openConfirm = (config) => {
    setFreezePhrase('');
    setModalAction(config);
  };

  return (
    <div>
      <PageHeader
        eyebrow="Synchronized Clock & Stage Pacing"
        title="Round Control"
        subtitle="Manage live round state, master countdown, panic-freeze, clue reveal trimming, and chaos card broadcasts."
        actions={
          <StatusBadge
            variant={
              roundState.status === 'frozen'
                ? 'danger'
                : roundState.status === 'running'
                  ? 'success'
                  : 'warning'
            }
            pulse={roundState.status !== 'paused'}
          >
            {roundState.phase}
          </StatusBadge>
        }
      />

      {/* Master Clock & Core Controls */}
      <HudPanel
        variant={roundState.status === 'frozen' ? 'danger' : 'default'}
        className="p-6 sm:p-8 mb-6"
      >
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div>
            <div className="flex items-center gap-2 mb-2">
              <span className="font-hud text-xs uppercase tracking-[0.22em] text-[#00D9F5]">
                Round {roundState.number} • {roundState.title}
              </span>
            </div>
            <AnimatedDigits
              value={formatTimeMMSS(roundState.secondsLeft)}
              className={`text-6xl sm:text-7xl font-bold tracking-wider ${
                roundState.status === 'frozen' ? 'text-[#FF343E]' : 'text-white'
              }`}
            />
            <div className="mt-3 flex flex-wrap gap-2">
              {[1, 2, 3].map((r) => (
                <button
                  key={r}
                  type="button"
                  onClick={() =>
                    openConfirm({
                      title: `Switch to Round ${r}?`,
                      message: `This resets the simulated master timer to Round ${r} standby duration.`,
                      variant: 'cyan',
                      confirmLabel: `Load Round ${r}`,
                      onConfirm: () => setRoundNumber(r, actor),
                    })
                  }
                  className={`font-hud rounded-sm border px-3 py-1 text-xs uppercase tracking-wider cursor-pointer ${
                    roundState.number === r
                      ? 'border-[#00D9F5] bg-[#00D9F5]/20 text-[#00D9F5]'
                      : 'border-white/15 text-slate-400 hover:text-white'
                  }`}
                >
                  Round {r}
                </button>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap gap-2.5">
            <NeonButton
              variant="emerald"
              size="lg"
              disabled={roundState.status === 'running'}
              onClick={() => startRound(actor)}
              sfx="approve"
            >
              <Play className="h-4 w-4" /> Start Round
            </NeonButton>
            <NeonButton
              variant="gold"
              size="lg"
              disabled={roundState.status !== 'running'}
              onClick={() => pauseRound(actor)}
              sfx="click"
            >
              <Pause className="h-4 w-4" /> Pause Round
            </NeonButton>
            <NeonButton
              variant="cyan"
              size="lg"
              disabled={roundState.status === 'running'}
              onClick={() => resumeRound(actor)}
              sfx="approve"
            >
              <RotateCw className="h-4 w-4" /> Resume Round
            </NeonButton>
          </div>
        </div>
      </HudPanel>

      {/* Secondary Controls Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5 mb-6">
        {/* Critical Panic Freeze */}
        <HudPanel variant="danger" className="p-6 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 text-[#FF343E] mb-2">
              <OctagonAlert className="h-5 w-5" />
              <h2 className="font-hud text-sm font-bold uppercase tracking-wider">Critical Safety Override</h2>
            </div>
            <p className="text-xs text-slate-300 leading-relaxed mb-4">
              Immediately halts the simulated event clock across all displays and raises the Reactor
              Panic-Freeze banner on the Global Projector.
            </p>
          </div>
          <div className="space-y-2">
            <NeonButton
              variant="solidDanger"
              size="lg"
              className="w-full"
              disabled={!canFreeze}
              sfx="click"
              onClick={() =>
                openConfirm({
                  title: 'Engage Panic-Freeze?',
                  message:
                    'This immediately halts all simulated event timers and flashes a critical freeze alert on the Global Projector.',
                  variant: 'danger',
                  confirmLabel: 'Engage Freeze',
                  requirePhrase: 'FREEZE',
                  onConfirm: () => panicFreeze(actor),
                })
              }
            >
              <OctagonAlert className="h-4 w-4" /> Panic-Freeze
            </NeonButton>
            <NeonButton
              variant={roundState.reactorAlert.active ? 'ghost' : 'danger'}
              size="sm"
              className="w-full"
              disabled={!canFreeze}
              sfx={roundState.reactorAlert.active ? 'approve' : 'alarm'}
              onClick={() => toggleReactorAlert(!roundState.reactorAlert.active, actor)}
            >
              <Flame className="h-3.5 w-3.5" />
              {roundState.reactorAlert.active ? 'Clear Reactor Alert' : 'Test Reactor Alert'}
            </NeonButton>
            {!canFreeze && (
              <p className="text-[11px] text-slate-400">Restricted to Head Game Master profile.</p>
            )}
          </div>
        </HudPanel>

        {/* Trim Clue Reveal */}
        <HudPanel className="p-6 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 text-[#00D9F5] mb-2">
              <Scissors className="h-5 w-5" />
              <h2 className="font-hud text-sm font-bold uppercase tracking-wider">Clue Reveal Window</h2>
            </div>
            <p className="text-xs text-slate-300 leading-relaxed mb-4">
              Shorten the displayed clue reveal duration when running behind stage schedule.
            </p>
            <div className="rounded-sm border border-white/10 bg-[#080D18]/85 p-3 mb-4 flex items-center justify-between text-xs">
              <span className="text-slate-400">Current Mode</span>
              <StatusBadge variant={roundState.clueRevealTrimmed ? 'warning' : 'cyan'}>
                {roundState.clueRevealTrimmed ? 'Trimmed' : 'Standard'}
              </StatusBadge>
            </div>
          </div>
          <NeonButton
            variant="cyan"
            size="md"
            className="w-full"
            onClick={() =>
              openConfirm({
                title: roundState.clueRevealTrimmed ? 'Restore Full Clue Window?' : 'Trim Clue Reveal?',
                message:
                  'Toggles the simulated clue reveal window between standard and trimmed timing.',
                variant: 'warning',
                confirmLabel: 'Confirm Toggle',
                onConfirm: () => trimClueReveal(actor),
              })
            }
          >
            <Scissors className="h-4 w-4" />
            {roundState.clueRevealTrimmed ? 'Restore Full Reveal' : 'Trim Clue Reveal'}
          </NeonButton>
        </HudPanel>

        {/* Chaos Card Broadcaster */}
        <HudPanel variant="gold" className="p-6 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 text-[#F5C928] mb-2">
              <Sparkles className="h-5 w-5" />
              <h2 className="font-hud text-sm font-bold uppercase tracking-wider">Chaos Card Dispatch</h2>
            </div>
            <label
              htmlFor="chaos-select"
              className="block font-hud text-[11px] uppercase tracking-wider text-slate-400 mb-1.5"
            >
              Active Card ({activeChaosCard.code})
            </label>
            <select
              id="chaos-select"
              value={selectedChaosIdx}
              onChange={(e) => setSelectedChaosIdx(Number(e.target.value))}
              className="w-full rounded-sm border border-[#F5C928]/35 bg-[#080D18] px-3 py-2 text-xs text-white focus:border-[#F5C928] focus:outline-none mb-3"
            >
              {chaosCards.map((c, idx) => (
                <option key={c.id} value={idx}>
                  {c.code}: {c.title} ({c.severity})
                </option>
              ))}
            </select>
            <p className="text-xs text-slate-300 leading-relaxed mb-4">
              {chaosCards[selectedChaosIdx]?.description}
            </p>
          </div>
          <NeonButton
            variant="solidGold"
            size="md"
            className="w-full"
            disabled={!canChaos}
            sfx="notify"
            onClick={() =>
              openConfirm({
                title: 'Announce Chaos Card?',
                message: `Broadcast "${chaosCards[selectedChaosIdx]?.title}" to the Global Projector screen.`,
                variant: 'warning',
                confirmLabel: 'Broadcast Card',
                onConfirm: () => announceChaosCard(selectedChaosIdx, actor),
              })
            }
          >
            <Sparkles className="h-4 w-4" /> Announce Chaos Card
          </NeonButton>
        </HudPanel>
      </div>

      <ConfirmModal
        open={Boolean(modalAction)}
        onClose={() => setModalAction(null)}
        title={modalAction?.title || ''}
        message={modalAction?.message || ''}
        confirmLabel={modalAction?.confirmLabel || 'Confirm'}
        variant={modalAction?.variant || 'danger'}
        requirePhrase={modalAction?.requirePhrase || null}
        phraseValue={freezePhrase}
        onPhraseChange={setFreezePhrase}
        onConfirm={() => modalAction?.onConfirm && modalAction.onConfirm()}
      />
    </div>
  );
}
