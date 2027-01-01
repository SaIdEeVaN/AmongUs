// The smallest whole-line edits that turn one text into another, for CodeMirror. Each untouched line stays where it was to the editor, so
// the cursor and the person's own undo history survive a teammate's save or a patch, even one that changes several places at once.
const LIMIT = 4_000_000  // lines x lines worth comparing; past it the whole middle is swapped

export function lineChanges(before, after) {
  const a = before.match(/[^\n]*\n|[^\n]+$/g) || []
  const b = after.match(/[^\n]*\n|[^\n]+$/g) || []
  let head = 0
  while (head < a.length && head < b.length && a[head] === b[head]) head++
  let tail = 0
  while (tail < a.length - head && tail < b.length - head && a[a.length - 1 - tail] === b[b.length - 1 - tail]) tail++
  const n = a.length - head - tail
  const m = b.length - head - tail
  // longest common run of lines, counted from the end so it can be walked from the start
  const common = n * m <= LIMIT ? Array.from({ length: n + 1 }, () => new Int32Array(m + 1)) : null
  if (common) {
    for (let i = n - 1; i >= 0; i--) {
      for (let j = m - 1; j >= 0; j--) common[i][j] = a[head + i] === b[head + j] ? common[i + 1][j + 1] + 1 : Math.max(common[i + 1][j], common[i][j + 1])
    }
  }
  const changes = []
  let at = 0
  for (let k = 0; k < head; k++) at += a[k].length
  let i = 0
  let j = 0
  let open = null
  while (i < n || j < m) {
    if (common && i < n && j < m && a[head + i] === b[head + j]) {
      open = null
      at += a[head + i].length
      i++
      j++
      continue
    }
    if (!open) changes.push(open = { from: at, to: at, insert: '' })
    if (i < n && (j >= m || !common || common[i + 1][j] >= common[i][j + 1])) {
      at += a[head + i].length
      open.to = at
      i++
    } else open.insert += b[head + j++]
  }
  return changes
}
