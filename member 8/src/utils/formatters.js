export function formatTimeMMSS(totalSeconds) {
  const safe = Math.max(0, Math.floor(Number(totalSeconds) || 0));
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

export function formatTimeHHMMSS(totalSeconds) {
  const safe = Math.max(0, Math.floor(Number(totalSeconds) || 0));
  const hrs = Math.floor(safe / 3600);
  const mins = Math.floor((safe % 3600) / 60);
  const secs = safe % 60;
  if (hrs > 0) {
    return `${String(hrs).padStart(2, '0')}:${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
  }
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

export function formatClockTime(isoOrDate) {
  const date = isoOrDate ? new Date(isoOrDate) : new Date();
  return date.toLocaleTimeString('en-US', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  });
}

export function formatShortTime(isoOrDate) {
  const date = isoOrDate ? new Date(isoOrDate) : new Date();
  return date.toLocaleTimeString('en-US', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  });
}

export function getRoleTheme(role) {
  const normalized = String(role || '').toUpperCase();
  if (normalized === 'IMPOSTOR') {
    return {
      label: 'Impostor',
      color: '#FF343E',
      bgClass: 'bg-[#FF343E]/15 border-[#FF343E]/60 text-[#FF6B72]',
      badgeVariant: 'danger',
      tagline: 'Deceived the reactor deck and injected covert faults.',
    };
  }
  return {
    label: 'Crewmate',
    color: '#10B981',
    bgClass: 'bg-emerald-500/15 border-emerald-400/50 text-emerald-300',
    badgeVariant: 'success',
    tagline: 'Defended the codebase and cleared critical tasks.',
  };
}
