import React, { useState } from 'react';
import { Lightbulb, Send, AlertCircle, CheckCircle2, ClipboardList } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useEvent } from '../../context/EventContext';
import { useSound } from '../../context/SoundContext';
import { PageHeader } from '../../components/common/PageHeader';
import { HudPanel } from '../../components/common/HudPanel';
import { StatusBadge } from '../../components/common/StatusBadge';
import { NeonButton } from '../../components/common/NeonButton';

export function TeamSupport() {
  const { moderatorSession } = useAuth();
  const { teams, hintGrants, grantFreeHint, disputes, submitDispute } = useEvent();
  const { playSfx } = useSound();

  const zoneTeams = teams.filter((t) => t.zoneId === moderatorSession?.zoneId);
  const zoneDisputes = disputes.filter((d) => d.zoneId === moderatorSession?.zoneId);

  const [selectedTeamId, setSelectedTeamId] = useState(zoneTeams[0]?.id || '');
  const [category, setCategory] = useState('Patch Environment');
  const [description, setDescription] = useState('');
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  const handleGrantHint = () => {
    if (!selectedTeamId) {
      setError('Select a team first.');
      playSfx('reject');
      return;
    }
    grantFreeHint(selectedTeamId, moderatorSession.zoneName, moderatorSession.displayName);
    setSuccessMsg('Minute-10 free hint logged for selected team (local simulation).');
    setError('');
  };

  const handleDisputeSubmit = (e) => {
    e.preventDefault();
    if (!selectedTeamId) {
      setError('Select the affected team.');
      playSfx('reject');
      return;
    }
    if (description.trim().length < 12) {
      setError('Provide at least 12 characters describing the dispute.');
      playSfx('reject');
      return;
    }
    const created = submitDispute({
      zoneId: moderatorSession.zoneId,
      teamId: selectedTeamId,
      category,
      description,
      actor: moderatorSession.displayName,
    });
    if (created) {
      playSfx('approve');
      setDescription('');
      setError('');
      setSuccessMsg(`Dispute ${created.id} submitted to admin queue.`);
    }
  };

  const hintRecord = hintGrants[selectedTeamId];

  return (
    <div>
      <PageHeader
        eyebrow={`${moderatorSession?.zoneName} • Bench Assistance`}
        title="Team Support"
        subtitle="Grant minute-10 free hints and log zone disputes with validation directly into the review queue."
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 mb-6">
        {/* Minute-10 Hint Grant */}
        <HudPanel className="p-6">
          <h2 className="font-hud text-sm font-bold uppercase tracking-wider text-white inline-flex items-center gap-2 mb-4">
            <Lightbulb className="h-4 w-4 text-[#F5C928]" /> Minute-10 Free Hint Grant
          </h2>

          <label
            htmlFor="support-team"
            className="block font-hud text-[11px] uppercase tracking-wider text-slate-400 mb-1.5"
          >
            Select Team in {moderatorSession?.zoneName}
          </label>
          <select
            id="support-team"
            value={selectedTeamId}
            onChange={(e) => {
              setSelectedTeamId(e.target.value);
              setError('');
              setSuccessMsg('');
            }}
            className="w-full rounded-sm border border-white/15 bg-[#080D18] px-3 py-2.5 text-sm text-white focus:border-[#00D9F5] focus:outline-none mb-4"
          >
            {zoneTeams.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name} ({t.callsign})
              </option>
            ))}
          </select>

          <div className="rounded-sm border border-white/10 bg-[#080D18]/80 p-3.5 mb-4 text-xs">
            <p className="text-slate-400 mb-1">Hint Status</p>
            {hintRecord ? (
              <p className="text-emerald-300 font-medium">
                Granted at {hintRecord.grantedAt} by {hintRecord.actor}
              </p>
            ) : (
              <p className="text-slate-200">Eligible — no free hint recorded for this team yet.</p>
            )}
          </div>

          <NeonButton
            variant="gold"
            size="md"
            className="w-full"
            disabled={Boolean(hintRecord)}
            onClick={handleGrantHint}
            sfx="approve"
          >
            <Lightbulb className="h-4 w-4" />
            {hintRecord ? 'Free Hint Already Granted' : 'Grant Minute-10 Free Hint'}
          </NeonButton>
        </HudPanel>

        {/* Dispute Form */}
        <HudPanel className="p-6">
          <h2 className="font-hud text-sm font-bold uppercase tracking-wider text-white inline-flex items-center gap-2 mb-4">
            <ClipboardList className="h-4 w-4 text-[#00D9F5]" /> Log Dispute
          </h2>

          <form onSubmit={handleDisputeSubmit} className="space-y-3.5">
            <div>
              <label
                htmlFor="dispute-cat"
                className="block font-hud text-[11px] uppercase tracking-wider text-slate-400 mb-1.5"
              >
                Category
              </label>
              <select
                id="dispute-cat"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full rounded-sm border border-white/15 bg-[#080D18] px-3 py-2 text-sm text-white focus:border-[#00D9F5] focus:outline-none"
              >
                <option>Patch Environment</option>
                <option>Flaky Test Suite</option>
                <option>Verbal Rule Breach</option>
                <option>Clue Ambiguity</option>
                <option>Timing / Hardware</option>
              </select>
            </div>

            <div>
              <label
                htmlFor="dispute-desc"
                className="block font-hud text-[11px] uppercase tracking-wider text-slate-400 mb-1.5"
              >
                Dispute Description
              </label>
              <textarea
                id="dispute-desc"
                rows={4}
                value={description}
                onChange={(e) => {
                  setDescription(e.target.value);
                  setError('');
                }}
                placeholder="Summarize the incident, affected module, and timestamp..."
                className="w-full rounded-sm border border-white/15 bg-[#080D18] px-3 py-2 text-sm text-white focus:border-[#00D9F5] focus:outline-none resize-none"
              />
            </div>

            {error && (
              <div className="flex items-center gap-2 rounded-sm border border-[#FF343E]/50 bg-[#FF343E]/12 px-3 py-2 text-xs text-[#FF6B72]">
                <AlertCircle className="h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            {successMsg && (
              <div className="flex items-center gap-2 rounded-sm border border-emerald-400/45 bg-emerald-500/12 px-3 py-2 text-xs text-emerald-300">
                <CheckCircle2 className="h-4 w-4 shrink-0" />
                <span>{successMsg}</span>
              </div>
            )}

            <NeonButton type="submit" variant="solidCyan" size="md" className="w-full" sfx="click">
              <Send className="h-4 w-4" /> Submit Dispute
            </NeonButton>
          </form>
        </HudPanel>
      </div>

      {/* Previous Disputes */}
      <HudPanel className="p-5">
        <h3 className="font-hud text-sm font-bold uppercase tracking-wider text-white mb-4">
          Previous Disputes ({moderatorSession?.zoneName})
        </h3>
        {zoneDisputes.length === 0 ? (
          <p className="text-xs text-slate-400">No disputes filed in this zone yet.</p>
        ) : (
          <div className="space-y-3">
            {zoneDisputes.map((d) => (
              <div
                key={d.id}
                className="rounded-sm border border-white/10 bg-[#080D18]/80 p-4 text-xs space-y-1.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono-hud font-bold text-[#00D9F5]">{d.id}</span>
                    <span className="font-semibold text-white">{d.teamName}</span>
                    <StatusBadge variant={d.status === 'resolved' ? 'success' : d.status === 'open' ? 'warning' : 'cyan'}>
                      {d.status.replace('_', ' ')}
                    </StatusBadge>
                  </div>
                  <span className="font-mono-hud text-slate-400">{d.filedAt}</span>
                </div>
                <p className="text-slate-300">{d.description}</p>
                {d.rulingNote && (
                  <p className="text-emerald-300 font-mono-hud text-[11px]">Ruling: {d.rulingNote}</p>
                )}
              </div>
            ))}
          </div>
        )}
      </HudPanel>
    </div>
  );
}
