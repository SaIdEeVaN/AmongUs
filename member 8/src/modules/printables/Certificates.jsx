import { Link } from 'react-router-dom';
import React, { useState } from 'react';
import { Award } from 'lucide-react';
import { EVENT_META } from '../../data/mockData';
import { useEvent } from '../../context/EventContext';
import { StarfieldBackground } from '../../components/animations/StarfieldBackground';
import { HudPanel } from '../../components/common/HudPanel';
import { PrintablesToolbar } from './PrintablesToolbar';

export function Certificates() {
  const { zones } = useEvent();
  const [template, setTemplate] = useState('zone_top');
  const [recipientName, setRecipientName] = useState('NullPointer Nova');
  const [zoneName, setZoneName] = useState(zones[0].name);
  const [eventDate, setEventDate] = useState(EVENT_META.eventDate);
  const [sigLeft, setSigLeft] = useState('Head Game Master');
  const [sigRight, setSigRight] = useState('Chief Judge');

  const awardTitle = `Top Team — ${zoneName}`;

  const awardSubtitle = `For achieving the highest verified ranking inside ${zoneName} during orbital competition.`;

  return (
    <div className="relative min-h-screen bg-[#080D18]">
      <StarfieldBackground />
      <PrintablesToolbar title="Award Certificates" />

      <main className="relative z-10 mx-auto max-w-5xl px-5 py-6">
        {/* Editor Controls (hidden in print) */}
        <HudPanel className="no-print p-5 mb-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <div>
              <label htmlFor="cert-template" className="block font-hud text-[11px] uppercase tracking-wider text-slate-400 mb-1">
                Certificate Template
              </label>
              <select
                id="cert-template"
                value={template}
                onChange={(e) => setTemplate(e.target.value)}
                className="w-full rounded-sm border border-white/15 bg-[#080D18] px-3 py-2 text-sm text-white focus:border-[#00D9F5] focus:outline-none"
              >
                <option value="zone_top">Top Team per Zone</option>
              </select>
            </div>

            <div>
              <label htmlFor="cert-recipient" className="block font-hud text-[11px] uppercase tracking-wider text-slate-400 mb-1">
                Recipient / Team Name
              </label>
              <input
                id="cert-recipient"
                type="text"
                value={recipientName}
                onChange={(e) => setRecipientName(e.target.value)}
                className="w-full rounded-sm border border-white/15 bg-[#080D18] px-3 py-2 text-sm text-white focus:border-[#00D9F5] focus:outline-none"
              />
            </div>

            {template === 'zone_top' && (
              <div>
                <label htmlFor="cert-zone" className="block font-hud text-[11px] uppercase tracking-wider text-slate-400 mb-1">
                  Zone
                </label>
                <select
                  id="cert-zone"
                  value={zoneName}
                  onChange={(e) => setZoneName(e.target.value)}
                  className="w-full rounded-sm border border-white/15 bg-[#080D18] px-3 py-2 text-sm text-white focus:border-[#00D9F5] focus:outline-none"
                >
                  {zones.map((z) => (
                    <option key={z.id} value={z.name}>
                      {z.name}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div>
              <label htmlFor="cert-date" className="block font-hud text-[11px] uppercase tracking-wider text-slate-400 mb-1">
                Event Date
              </label>
              <input
                id="cert-date"
                type="text"
                value={eventDate}
                onChange={(e) => setEventDate(e.target.value)}
                className="w-full rounded-sm border border-white/15 bg-[#080D18] px-3 py-2 text-sm text-white focus:border-[#00D9F5] focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="cert-sig-l" className="block font-hud text-[11px] uppercase tracking-wider text-slate-400 mb-1">
                Left Signatory Title
              </label>
              <input
                id="cert-sig-l"
                type="text"
                value={sigLeft}
                onChange={(e) => setSigLeft(e.target.value)}
                className="w-full rounded-sm border border-white/15 bg-[#080D18] px-3 py-2 text-sm text-white focus:border-[#00D9F5] focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="cert-sig-r" className="block font-hud text-[11px] uppercase tracking-wider text-slate-400 mb-1">
                Right Signatory Title
              </label>
              <input
                id="cert-sig-r"
                type="text"
                value={sigRight}
                onChange={(e) => setSigRight(e.target.value)}
                className="w-full rounded-sm border border-white/15 bg-[#080D18] px-3 py-2 text-sm text-white focus:border-[#00D9F5] focus:outline-none"
              />
            </div>
          </div>
        </HudPanel>

        {/* Ink-Friendly Certificate Sheet */}
        <div className="print-surface rounded-md bg-white text-slate-900 p-8 sm:p-14 shadow-2xl border-4 border-double border-slate-800 text-center">
          <div className="border-2 border-slate-300 p-6 sm:p-10">
            <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full border-2 border-slate-900 text-slate-900">
              <Award className="h-7 w-7" />
            </div>

            <p className="text-xs font-bold uppercase tracking-[0.28em] text-slate-500 mb-1">
              Certificate of Achievement
            </p>
            <h1 className="text-3xl sm:text-4xl font-extrabold uppercase tracking-wider text-slate-950 mb-1">
              <Link to="/control">{EVENT_META.title}</Link>
            </h1>
            <p className="text-xs uppercase tracking-[0.2em] text-slate-600 mb-8">
              {EVENT_META.edition}
            </p>

            <p className="text-sm uppercase tracking-[0.18em] text-slate-500 mb-2">
              This honor is proudly presented to
            </p>
            <p className="text-4xl sm:text-5xl font-serif font-bold text-slate-950 border-b-2 border-slate-900 inline-block px-8 pb-2 mb-5">
              {recipientName || 'Recipient Name'}
            </p>

            <h2 className="text-xl sm:text-2xl font-bold uppercase tracking-wide text-slate-800 mb-2">
              {awardTitle}
            </h2>
            <p className="text-sm text-slate-600 max-w-xl mx-auto leading-relaxed mb-10">
              {awardSubtitle}
            </p>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-6 items-end pt-6">
              <div>
                <div className="border-b border-slate-800 h-8 mb-1.5" />
                <p className="text-xs font-bold uppercase text-slate-800">{sigLeft}</p>
              </div>
              <div className="text-xs text-slate-600 font-mono">
                <p className="font-bold text-slate-900 uppercase mb-1">Date Awarded</p>
                <p>{eventDate}</p>
              </div>
              <div>
                <div className="border-b border-slate-800 h-8 mb-1.5" />
                <p className="text-xs font-bold uppercase text-slate-800">{sigRight}</p>
              </div>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
