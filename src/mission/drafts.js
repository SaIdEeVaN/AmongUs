// Store only unsaved source code for the active team workspace. Zero tokens, PINs, or secret roles.
// Scoped by [teamId, round, language, opened_at] so another team or round never loads an older draft.
const KEY = 'amongus.workspace.drafts';
const ASIDE_KEY = 'amongus.workspace.aside';
const MAX_LENGTH = 2_000_000;

export function getDraftStorage() {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

export function readDrafts(storage, scope) {
  try {
    const raw = storage?.getItem(KEY);
    if (!raw || raw.length > MAX_LENGTH) return {};
    const saved = JSON.parse(raw);
    if (saved.scope !== scope || !Array.isArray(saved.files)) return {};
    return Object.fromEntries(
      saved.files.filter((entry) => {
        if (!Array.isArray(entry) || entry.length !== 2) return false;
        const [path, file] = entry;
        return (
          typeof path === 'string' &&
          file &&
          typeof file.content === 'string' &&
          Number.isInteger(file.version) &&
          Number.isFinite(file.updated_at)
        );
      }),
    );
  } catch {
    return {};
  }
}

export function writeDrafts(storage, scope, files) {
  if (!storage || !scope) return false;
  try {
    if (!Object.keys(files).length) {
      const existing = storage.getItem(KEY);
      if (existing && JSON.parse(existing)?.scope === scope) {
        storage.removeItem(KEY);
      }
    } else {
      const encoded = JSON.stringify({ scope, files: Object.entries(files) });
      if (encoded.length > MAX_LENGTH) return false;
      storage.setItem(KEY, encoded);
    }
    return true;
  } catch {
    return false;
  }
}

export function clearWorkspaceDrafts(storage = getDraftStorage()) {
  try {
    storage?.removeItem(KEY);
    storage?.removeItem(ASIDE_KEY);
  } catch {
    // ignore storage errors
  }
}

export function readAside(storage, scope) {
  try {
    const raw = storage?.getItem(ASIDE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    return parsed && parsed.scope === scope && typeof parsed.path === 'string' && typeof parsed.content === 'string'
      ? { path: parsed.path, content: parsed.content }
      : null;
  } catch {
    return null;
  }
}

export function writeAside(storage, scope, next) {
  try {
    if (!storage) return;
    if (next && scope) storage.setItem(ASIDE_KEY, JSON.stringify({ ...next, scope }));
    else storage.removeItem(ASIDE_KEY);
  } catch {
    // ignore storage errors
  }
}

// Copies this screen has sent and not yet had an answer for (e.g. keepalive save or lost reply).
const unanswered = new Map();
export function noteSent(scope, path, content) {
  if (!scope) return;
  const key = `${scope}\n${path}`;
  unanswered.set(key, [...(unanswered.get(key) || []).slice(-3), content]);
}
export function forgetSent(scope, path) {
  if (!scope) return;
  unanswered.delete(`${scope}\n${path}`);
}
export const sentByUs = (scope, path, content) =>
  Boolean(scope && unanswered.get(`${scope}\n${path}`)?.includes(content));

/** 'saved' | 'dirty' | 'ours' | 'conflict' */
export function checkDraft(file, draft, ours = false) {
  if (!draft || draft.content === file.content) return 'saved';
  if (draft.version === file.version && draft.updated_at === file.updated_at) return 'dirty';
  return ours ? 'ours' : 'conflict';
}
