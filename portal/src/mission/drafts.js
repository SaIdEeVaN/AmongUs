// Store only unsaved source in the current tab. The scope uses the team's workspace
// identity and carries no credentials. A new workspace never loads an older copy.
const KEY = 'amongus.workspace.drafts'
const MAX_LENGTH = 2_000_000

export function readDrafts(storage, scope) {
  try {
    const raw = storage?.getItem(KEY)
    if (!raw || raw.length > MAX_LENGTH) return {}
    const saved = JSON.parse(raw)
    if (saved.scope !== scope || !Array.isArray(saved.files)) return {}
    return Object.fromEntries(saved.files.filter((entry) => {
      if (!Array.isArray(entry) || entry.length !== 2) return false
      const [path, file] = entry
      return typeof path === 'string' && file && typeof file.content === 'string'
        && Number.isInteger(file.version) && Number.isFinite(file.updated_at)
    }))
  } catch { return {} }
}

export function writeDrafts(storage, scope, files) {
  if (!storage || !scope) return false
  try {
    if (!Object.keys(files).length) {
      // A delayed acknowledgement for an older workspace must not clear a newer draft.
      if (JSON.parse(storage.getItem(KEY))?.scope === scope) storage.removeItem(KEY)
    } else {
      const encoded = JSON.stringify({ scope, files: Object.entries(files) })
      if (encoded.length > MAX_LENGTH) return false
      storage.setItem(KEY, encoded)
    }
    return true
  } catch { return false }
}

// Copies this screen has sent and not yet had an answer for: the save on the way out of a tab, or one whose reply was lost.
// Kept for the page's lifetime, so it survives moving to another screen and back.
const unanswered = new Map()
export function noteSent(scope, path, content) {
  const key = scope + '\n' + path
  unanswered.set(key, [...(unanswered.get(key) || []).slice(-3), content])
}
export function forgetSent(scope, path) { unanswered.delete(scope + '\n' + path) }
export const sentByUs = (scope, path, content) => !!unanswered.get(scope + '\n' + path)?.includes(content)

/** 'saved', 'dirty' (still to send), 'ours' (the server moved to a copy this screen sent: adopt its version) or 'conflict'. */
export function checkDraft(file, draft, ours = false) {
  if (!draft || draft.content === file.content) return 'saved'
  // A snapshot can bring back a version number. Compare its server timestamp too.
  if (draft.version === file.version && draft.updated_at === file.updated_at) return 'dirty'
  return ours ? 'ours' : 'conflict'
}

export function confirmDraftDiscard() {
  try {
    const storage = window.sessionStorage
    if (!storage.getItem(KEY)) return true
    if (!window.confirm('This tab has unsaved edits. Discard them and sign out?')) return false
    storage.removeItem(KEY)
  } catch { /* storage is unavailable */ }
  return true
}
