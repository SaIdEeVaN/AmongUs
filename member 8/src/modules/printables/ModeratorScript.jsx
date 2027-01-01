import { Link } from 'react-router-dom';
import React, { useState } from 'react';
import { EVENT_META, ROUND_SCRIPTS } from '../../data/mockData';
import { StarfieldBackground } from '../../components/animations/StarfieldBackground';
import { HudPanel } from '../../components/common/HudPanel';
import { PrintablesToolbar } from './PrintablesToolbar';

export function ModeratorScript() {
  const [selectedRound, setSelectedRound] = useState('all');

  const visibleScripts =
    selectedRound === 'all'
      ? ROUND_SCRIPTS
      : ROUND_SCRIPTS.filter((s) => s.round === Number(selectedRound));

  return (
    <div className="relative min-h-screen bg-[#080D18]">
      <StarfieldBackground />
      <PrintablesToolbar title="Moderator Round Script" />

      <main className="relative z-10 mx-auto max-w-4xl px-5 py-6">
        <HudPanel className="no-print p-4 mb-6 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <label htmlFor="script-round" className="font-hud text-xs uppercase tracking-wider text-slate-300">
              Show Round:
            </label>
            <select
              id="script-round"
              value={selectedRound}
              onChange={(e) => setSelectedRound(e.target.value)}
              className="rounded-sm border border-white/15 bg-[#080D18] px-3 py-1.5 text-xs text-white focus:border-[#00D9F5] focus:outline-none"
            >
              <option value="all">All Rounds (Complete Run Sheet)</option>
              {ROUND_SCRIPTS.map((s) => (
                <option key={s.round} value={s.round}>
                  Round {s.round}: {s.title}
                </option>
              ))}
            </select>
          </div>
          <span className="text-[11px] text-slate-400">
            Ink-friendly black-on-white print formatting applied automatically.
          </span>
        </HudPanel>

        <div className="print-surface rounded-md bg-white text-slate-900 p-7 sm:p-10 shadow-2xl border border-slate-300 space-y-8">
          <div className="border-b-2 border-slate-900 pb-4 flex flex-wrap items-end justify-between gap-2">
            <div>
              <p className="text-xs font-bold uppercase tracking-[0.2em] text-slate-600">
                <Link to="/control">{EVENT_META.title}</Link> • {EVENT_META.edition}
              </p>
              <h1 className="text-3xl font-extrabold uppercase text-slate-950">
                Moderator Round Script
              </h1>
            </div>
            <div className="text-right text-xs text-slate-600">
              <p>Date: {EVENT_META.eventDate}</p>
              <p>Venue: {EVENT_META.venue}</p>
            </div>
          </div>

          {visibleScripts.map((script) => (
            <section key={script.round} className="print-avoid-break">
              <div className="flex items-baseline justify-between border-b border-slate-400 pb-2 mb-3">
                <h2 className="text-xl font-bold text-slate-900">
                  Round {script.round}: {script.title}
                </h2>
                <span className="text-xs font-mono font-semibold text-slate-600">
                  Duration: {script.totalMinutes} mins
                </span>
              </div>

              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="bg-slate-100 border-y border-slate-400">
                    <th className="py-2 px-2.5 w-20 font-bold uppercase">Time</th>
                    <th className="py-2 px-2.5 w-40 font-bold uppercase">Phase</th>
                    <th className="py-2 px-2.5 w-32 font-bold uppercase">Lead</th>
                    <th className="py-2 px-2.5 font-bold uppercase">Instructions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-300">
                  {script.cuePoints.map((cue, idx) => (
                    <tr key={idx}>
                      <td className="py-2.5 px-2.5 font-mono font-bold align-top">{cue.time}</td>
                      <td className="py-2.5 px-2.5 font-semibold align-top">{cue.phase}</td>
                      <td className="py-2.5 px-2.5 text-slate-700 align-top">{cue.speaker}</td>
                      <td className="py-2.5 px-2.5 text-slate-800 leading-relaxed align-top">
                        {cue.instruction}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          ))}

          <div className="border-t border-slate-400 pt-4 text-xs text-slate-600 flex flex-wrap justify-between gap-2">
            <span>Fallback Note: Use paper ballots &amp; lean-stack countdown if network drops.</span>
            <span>Moderator Signature: _________________________</span>
          </div>
        </div>
      </main>
    </div>
  );
}
