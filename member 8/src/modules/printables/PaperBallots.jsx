import { Link } from 'react-router-dom';
import React, { useState } from 'react';
import { EVENT_META } from '../../data/mockData';
import { useEvent } from '../../context/EventContext';
import { StarfieldBackground } from '../../components/animations/StarfieldBackground';
import { HudPanel } from '../../components/common/HudPanel';
import { PrintablesToolbar } from './PrintablesToolbar';

export function PaperBallots() {
  const { zones, teams } = useEvent();
  const [zoneId, setZoneId] = useState(zones[0].id);
  const [roundNum, setRoundNum] = useState(2);
  const [copies, setCopies] = useState(4);

  const selectedZone = zones.find((z) => z.id === zoneId) || zones[0];
  const zoneTeams = teams.filter((t) => t.zoneId === zoneId);

  return (
    <div className="relative min-h-screen bg-[#080D18]">
      <StarfieldBackground />
      <PrintablesToolbar title="Paper Ballots" />

      <main className="relative z-10 mx-auto max-w-5xl px-5 py-6">
        {/* Screen-only Configuration Bar */}
        <HudPanel className="no-print p-5 mb-6">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label htmlFor="ballot-zone" className="block font-hud text-[11px] uppercase tracking-wider text-slate-400 mb-1.5">
                Select Zone
              </label>
              <select
                id="ballot-zone"
                value={zoneId}
                onChange={(e) => setZoneId(e.target.value)}
                className="w-full rounded-sm border border-white/15 bg-[#080D18] px-3 py-2 text-sm text-white focus:border-[#00D9F5] focus:outline-none"
              >
                {zones.map((z) => (
                  <option key={z.id} value={z.id}>
                    {z.code} — {z.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="ballot-round" className="block font-hud text-[11px] uppercase tracking-wider text-slate-400 mb-1.5">
                Select Round
              </label>
              <select
                id="ballot-round"
                value={roundNum}
                onChange={(e) => setRoundNum(Number(e.target.value))}
                className="w-full rounded-sm border border-white/15 bg-[#080D18] px-3 py-2 text-sm text-white focus:border-[#00D9F5] focus:outline-none"
              >
                <option value={1}>Round 1</option>
                <option value={2}>Round 2</option>
                <option value={3}>Round 3</option>
              </select>
            </div>
            <div>
              <label htmlFor="ballot-copies" className="block font-hud text-[11px] uppercase tracking-wider text-slate-400 mb-1.5">
                Ballots Per Sheet
              </label>
              <select
                id="ballot-copies"
                value={copies}
                onChange={(e) => setCopies(Number(e.target.value))}
                className="w-full rounded-sm border border-white/15 bg-[#080D18] px-3 py-2 text-sm text-white focus:border-[#00D9F5] focus:outline-none"
              >
                <option value={2}>2 Ballots</option>
                <option value={4}>4 Ballots</option>
                <option value={6}>6 Ballots</option>
              </select>
            </div>
          </div>
          <p className="text-[11px] text-slate-400 mt-3">
            Preview below uses an ink-friendly white sheet with dark typography optimized for printing.
          </p>
        </HudPanel>

        {/* Ink-Friendly Printable Ballot Sheet */}
        <div className="print-surface rounded-md bg-white text-slate-900 p-6 sm:p-8 shadow-2xl border border-slate-300">
          <div className="border-b-2 border-slate-900 pb-3 mb-5 flex items-end justify-between">
            <div>
              <p className="text-[11px] font-bold uppercase tracking-[0.2em] text-slate-600">
                <Link to="/control">{EVENT_META.title}</Link> • Emergency Fallback Ballot
              </p>
              <h1 className="text-2xl font-extrabold uppercase tracking-wide text-slate-950">
                {selectedZone.name} ({selectedZone.code}) — Round {roundNum}
              </h1>
            </div>
            <p className="text-xs font-mono text-slate-600">Cut along dashed borders</p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {Array.from({ length: copies }).map((_, idx) => (
              <div
                key={idx}
                className="print-avoid-break rounded-sm border-2 border-dashed border-slate-500 p-4 space-y-3"
              >
                <div className="flex items-center justify-between border-b border-slate-300 pb-2">
                  <span className="font-extrabold text-sm uppercase">
                    Ballot #{idx + 1} • Round {roundNum}
                  </span>
                  <span className="text-xs font-mono text-slate-600">{selectedZone.code}</span>
                </div>

                <div className="text-xs space-y-2.5">
                  <div>
                    <p className="font-bold uppercase text-slate-700 mb-0.5">Voter Team / Callsign:</p>
                    <div className="h-6 border-b border-slate-800" />
                  </div>

                  <div>
                    <p className="font-bold uppercase text-slate-700 mb-1">Suspect (Check One):</p>
                    <div className="grid grid-cols-2 gap-1.5">
                      {zoneTeams.map((t) => (
                        <div key={t.id} className="flex items-center gap-1.5">
                          <span className="inline-block h-3.5 w-3.5 border border-slate-900 shrink-0" />
                          <span className="truncate font-medium">{t.name}</span>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <p className="font-bold uppercase text-slate-700 mb-0.5">Module:</p>
                      <div className="h-6 border-b border-slate-800" />
                    </div>
                    <div>
                      <p className="font-bold uppercase text-slate-700 mb-0.5">Window:</p>
                      <div className="h-6 border-b border-slate-800" />
                    </div>
                  </div>

                  <div className="pt-1 flex items-center justify-between border-t border-slate-200">
                    <label className="flex items-center gap-2 font-bold uppercase text-slate-900">
                      <span className="inline-block h-4 w-4 border-2 border-slate-900" />
                      Skip (No Ejection)
                    </label>
                    <span className="text-[10px] text-slate-500">Mod Initials: _____</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </main>
    </div>
  );
}
