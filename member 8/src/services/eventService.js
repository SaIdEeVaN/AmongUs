import { buildCsvContent, triggerCsvDownload } from '../utils/csv';
import { getPublicLeaderboard } from './privacyGuard';

// Replaceable mock service layer. Swap implementations with real REST/WebSocket calls later.

export const eventService = {
  isMockMode: true,

  exportScoresCsv(teams) {
    const ranked = getPublicLeaderboard(teams);
    const headers = ['Rank', 'TeamID', 'TeamName', 'Zone', 'Score', 'TasksCompleted', 'Status'];
    const rows = ranked.map((t) => ({
      Rank: t.rank,
      TeamID: t.id,
      TeamName: t.name,
      Zone: t.zoneName,
      Score: t.score,
      TasksCompleted: t.tasksCompleted,
      Status: t.status,
    }));
    const csv = buildCsvContent(headers, rows);
    const filename = `among-us-scores-${new Date().toISOString().slice(0, 10)}.csv`;
    triggerCsvDownload(filename, csv);
    return { filename, rowCount: rows.length };
  },

  exportVotesCsv(voteRecords) {
    const headers = ['VoteID', 'Round', 'Zone', 'VoterTeam', 'Target', 'Module', 'Window', 'Status', 'Timestamp'];
    const rows = voteRecords.map((v) => ({
      VoteID: v.id,
      Round: v.round,
      Zone: v.zoneName,
      VoterTeam: v.voterTeam,
      Target: v.target,
      Module: v.module,
      Window: v.window,
      Status: v.status,
      Timestamp: v.timestamp,
    }));
    const csv = buildCsvContent(headers, rows);
    const filename = `among-us-votes-${new Date().toISOString().slice(0, 10)}.csv`;
    triggerCsvDownload(filename, csv);
    return { filename, rowCount: rows.length };
  },

  exportAuditLogCsv(activityLog) {
    const headers = ['LogID', 'Timestamp', 'Actor', 'Zone', 'Action', 'Details'];
    const rows = activityLog.map((entry) => ({
      LogID: entry.id,
      Timestamp: entry.timestamp,
      Actor: entry.actor,
      Zone: entry.zone || 'GLOBAL',
      Action: entry.action,
      Details: entry.details,
    }));
    const csv = buildCsvContent(headers, rows);
    const filename = `among-us-audit-log-${new Date().toISOString().slice(0, 10)}.csv`;
    triggerCsvDownload(filename, csv);
    return { filename, rowCount: rows.length };
  },

  getSystemHealthSample() {
    return {
      isSampleData: true,
      scoringQueueLength: 3,
      scoringQueueLimit: 50,
      backupStatus: 'Healthy',
      lastBackupAt: '2 mins ago (sample)',
      standbySyncLatencyMs: 142,
      standbyLastSyncAt: '18:59:41 IST (sample)',
      activeConnections: 27,
      uptime: '02h 14m 38s (sample)',
      nodes: [
        { name: 'Primary Event Broker', status: 'Sample — Nominal', load: 34 },
        { name: 'Scoring Worker Pool', status: 'Sample — Nominal', load: 48 },
        { name: 'Standby Failover Node', status: 'Sample — Synced', load: 12 },
        { name: 'Snapshot Backup Vault', status: 'Sample — Idle', load: 8 },
      ],
    };
  },
};
