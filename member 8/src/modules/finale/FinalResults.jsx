import React, { useEffect } from 'react';
import { Link } from 'react-router-dom';
import { Trophy, Award, Lock, ShieldCheck, ArrowLeft, Medal } from 'lucide-react';
import { EVENT_META } from '../../data/mockData';
import { useEvent } from '../../context/EventContext';
import { useSound } from '../../context/SoundContext';
import { StarfieldBackground } from '../../components/animations/StarfieldBackground';
import { ConfettiBurst } from '../../components/animations/ConfettiBurst';
import { HudPanel } from '../../components/common/HudPanel';
import { NeonButton } from '../../components/common/NeonButton';
import { StatusBadge } from '../../components/common/StatusBadge';
import { SoundToggle } from '../../components/common/SoundToggle';
import { CrewmateGlyph } from '../../components/common/CrewmateGlyph';

export function FinalResults() {
  const {
    publicLeaderboard,
    zoneLeaderboards,
    zones,
    teams,
    finaleState,
    setFinaleAuthorization,
    addToast,
  } = useEvent();
  const { playSfx } = useSound();

  const verified = finaleState.resultsVerified;
  const top5 = publicLeaderboard.slice(0, 5);
  const podium = [top5[1], top5[0], top5[2]].filter(Boolean); // Silver, Gold, Bronze order

  useEffect(() => {
    if (verified) {
      playSfx('victory');
    }
  }, [verified, playSfx]);

  return (
    <div className="relative min-h-screen flex flex-col bg-[#060912]">
      <StarfieldBackground intensity="high" image="winners" />
      <ConfettiBurst active={verified} />

      <header className="relative z-20 border-b border-[#F5C928]/25 bg-[#080D18]/88 backdrop-blur-md px-5 py-4">
        <div className="mx-auto max-w-[1440px] flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="font-hud text-[11px] font-bold uppercase tracking-[0.26em] text-[#F5C928]">
              <Link to="/control">{EVENT_META.title}</Link> • Championship Ceremony
            </p>
            <h1 className="font-display-italic text-3xl sm:text-4xl text-white leading-none">
              Final Results
            </h1>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <StatusBadge variant={verified ? 'gold' : 'danger'}>
              {verified ? 'Judges Verified Top 5' : 'Unverified — Locked'}
            </StatusBadge>
            <SoundToggle compact />
            <Link to="/control" className="font-hud text-xs uppercase tracking-wider text-slate-300 hover:text-white inline-flex items-center gap-1 px-2">
              <ArrowLeft className="h-3.5 w-3.5" /> Exit
            </Link>
          </div>
        </div>
      </header>

      <main className="relative z-10 flex-1 mx-auto w-full max-w-[1440px] px-5 py-6">
        <div className="flex flex-wrap items-center gap-2 mb-6 text-xs font-hud uppercase tracking-wider">
          <span className="text-slate-500 mr-1">Finale Screens:</span>
          <Link to="/control/finale/reveal" className="rounded-sm border border-white/15 bg-white/[0.03] px-3 py-1 text-slate-300 hover:border-[#F5C928]/60 hover:text-white">
            Reveal Wall
          </Link>
          <Link to="/control/finale/replay" className="rounded-sm border border-white/15 bg-white/[0.03] px-3 py-1 text-slate-300 hover:border-[#FF343E]/60 hover:text-white">
            Sabotage Replay
          </Link>
          <Link to="/control/finale/results" className="rounded-sm border border-[#F5C928] bg-[#F5C928]/15 px-3 py-1 text-[#F9DC6D]">
            Final Results
          </Link>
        </div>

        {/* Strict Judge Verification Gate */}
        {!verified ? (
          <div className="flex items-center justify-center py-12">
            <HudPanel variant="danger" className="max-w-xl w-full p-8 sm:p-10 text-center">
              <div className="mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-sm border border-[#FF343E]/60 bg-[#FF343E]/15 text-[#FF343E]">
                <Lock className="h-8 w-8" />
              </div>
              <p className="font-mono-hud text-xs uppercase tracking-[0.22em] text-[#FF6B72] mb-1">
                Verification Gate Active
              </p>
              <h2 className="font-display-italic text-4xl text-white mb-3">
                Awaiting Judges’ Verification
              </h2>
              <p className="text-sm text-slate-300 leading-relaxed mb-6">
                Final standings, podium, prize winners and zone winners
                cannot be presented until judges have formally verified the top five teams.
              </p>
              <div className="flex flex-wrap items-center justify-center gap-3">
                <Link to="/control/admin/scores">
                  <NeonButton variant="cyan" size="md">
                    <ShieldCheck className="h-4 w-4" /> Open Scores & Winners
                  </NeonButton>
                </Link>
                <NeonButton
                  variant="solidGold"
                  size="md"
                  sfx="victory"
                  onClick={() => {
                    setFinaleAuthorization({ resultsVerified: true }, 'Chief Judge (Demo Gate)');
                    addToast('Top five verified — Championship results unlocked!', 'success');
                  }}
                >
                  <Trophy className="h-4 w-4" /> Simulate Judge Verification
                </NeonButton>
              </div>
            </HudPanel>
          </div>
        ) : (
          <div className="space-y-8">
            {/* Winners' Podium */}
            <section>
              <div className="text-center mb-6 rounded-xl bg-[#080D18]/80 py-3">
                <p className="font-hud text-xs uppercase tracking-[0.28em] text-[#F5C928] mb-1">
                  Verified by {finaleState.verifiedBy} • {finaleState.verifiedAt}
                </p>
                <h2 className="font-display-italic text-4xl sm:text-5xl text-white">
                  Championship <span className="text-[#F5C928]">Podium</span>
                </h2>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end max-w-4xl mx-auto">
                {podium.map((team) => {
                  const isFirst = team.rank === 1;
                  const isSecond = team.rank === 2;
                  return (
                    <HudPanel
                      key={team.id}
                      variant={isFirst ? 'gold' : 'default'}
                      className={`p-6 text-center ${
                        isFirst ? 'md:py-10 md:order-2 order-1 border-[#F5C928]' : isSecond ? 'md:order-1 order-2' : 'md:order-3 order-3'
                      }`}
                    >
                      <div className="inline-flex items-center justify-center mb-3">
                        {isFirst ? (
                          <Trophy className="h-10 w-10 text-[#F5C928]" />
                        ) : (
                          <Medal className={`h-8 w-8 ${isSecond ? 'text-slate-200' : 'text-amber-500'}`} />
                        )}
                      </div>
                      <p className="font-display-italic text-2xl text-[#F9DC6D] leading-none mb-2">
                        {isFirst ? '1st Place • Champion' : isSecond ? '2nd Place' : '3rd Place'}
                      </p>
                      <CrewmateGlyph color={team.color} size={isFirst ? 50 : 38} className="mx-auto mb-2" />
                      <h3 className="font-hud text-xl font-bold text-white">{team.name}</h3>
                      <p className="text-xs text-slate-400 mb-2">{team.zoneName}</p>
                      <p className="font-mono-hud text-3xl font-bold text-[#00D9F5]">{team.score} pts</p>
                    </HudPanel>
                  );
                })}
              </div>
            </section>

            {/* Special Awards + Top 5 */}
            <div className="grid grid-cols-1 lg:grid-cols-5 gap-5">
              <HudPanel className="p-6 lg:col-span-5">
                <h3 className="font-hud text-sm font-bold uppercase tracking-wider text-white mb-4 inline-flex items-center gap-2">
                  <Award className="h-4 w-4 text-[#F5C928]" /> Verified Top Five Finalists
                </h3>
                <div className="space-y-2.5">
                  {top5.map((team) => (
                    <div
                      key={team.id}
                      className="flex items-center justify-between rounded-sm border border-white/10 bg-[#080D18]/85 px-4 py-3"
                    >
                      <div className="flex items-center gap-3">
                        <span className="font-display-italic text-2xl text-[#F5C928] w-8">
                          #{team.rank}
                        </span>
                        <CrewmateGlyph color={team.color} size={26} />
                        <div>
                          <p className="font-hud text-base font-bold text-white">{team.name}</p>
                          <p className="text-[11px] text-slate-400">{team.zoneName}</p>
                        </div>
                      </div>
                      <span className="font-mono-hud text-xl font-bold text-[#00D9F5]">
                        {team.score} pts
                      </span>
                    </div>
                  ))}
                </div>
              </HudPanel>

            </div>

            {/* Zone Winners */}
            <section>
              <h3 className="font-display-italic text-3xl text-white mb-4">Zone Champions</h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3.5">
                {zones.map((z) => {
                  const winner = (zoneLeaderboards[z.id] || [])[0];
                  return (
                    <HudPanel key={z.id} className="p-4 text-center">
                      <p className="font-mono-hud text-[10px] uppercase tracking-widest text-[#00D9F5] mb-1">
                        {z.name}
                      </p>
                      <CrewmateGlyph color={winner?.color || z.color} size={30} className="mx-auto my-2" />
                      <p className="font-hud text-sm font-bold text-white leading-tight">
                        {winner?.name || 'TBD'}
                      </p>
                      <p className="font-mono-hud text-sm text-[#F9DC6D] mt-1">
                        {winner?.score ?? 0} pts
                      </p>
                    </HudPanel>
                  );
                })}
              </div>
            </section>
          </div>
        )}
      </main>
    </div>
  );
}
