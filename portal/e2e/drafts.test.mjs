import assert from 'node:assert/strict'
import test from 'node:test'
import { checkDraft, forgetSent, noteSent, readDrafts, sentByUs, writeDrafts } from '../src/mission/drafts.js'
import { lineChanges } from '../src/mission/diff.js'

function tab() {
  const records = new Map()
  return {
    getItem: (key) => records.get(key) ?? null,
    setItem: (key, value) => records.set(key, value),
    removeItem: (key) => records.delete(key),
  }
}

const file = { content: 'saved source', version: 3, updated_at: 202 }
const draft = { ...file, content: 'local edit' }
const scope = JSON.stringify(['T01', 1, 'python', 123])

test('an unsaved draft survives a reload in the same team workspace and tab', () => {
  const storage = tab()
  const files = { 'orbitmart/reports.py': draft }
  assert.equal(writeDrafts(storage, scope, files), true)
  assert.deepEqual(readDrafts(storage, scope), files)
  for (const other of [['T02', 1, 'python', 123], ['T01', 2, 'python', 123], ['T01', 1, 'java', 123], ['T01', 1, 'python', 456]]) {
    assert.deepEqual(readDrafts(storage, JSON.stringify(other)), {})
  }
  assert.deepEqual(readDrafts(tab(), scope), {})
  assert.equal(writeDrafts(storage, 'older workspace', {}), true)
  assert.deepEqual(readDrafts(storage, scope), files)
  assert.equal(writeDrafts(storage, scope, {}), true)
  assert.deepEqual(readDrafts(storage, scope), {})
})

test('an acknowledgement lost in transit does not rewrite a confirmed edit', () => {
  assert.equal(checkDraft({ ...draft, version: 4 }, draft), 'saved')
  assert.equal(checkDraft(file, draft), 'dirty')
})

test('a teammate change or reused version after a restore requires a choice', () => {
  assert.equal(checkDraft({ ...file, version: 4 }, draft), 'conflict')
  assert.equal(checkDraft({ ...file, updated_at: 203 }, draft), 'conflict')
})

test('blocked storage does not interrupt editing', () => {
  const blocked = { getItem() { throw new Error('storage blocked') }, setItem() { throw new Error('storage blocked') } }
  assert.deepEqual(readDrafts(blocked, scope), {})
  assert.equal(writeDrafts(blocked, scope, { 'orbitmart/reports.py': draft }), false)
})

test('a copy this screen sent without hearing back is not a conflict, a teammate\'s still is', () => {
  noteSent(scope, 'a.py', 'sent on the way out')
  const server = { content: 'sent on the way out', version: 4, updated_at: 203 }
  const newer = { ...draft, content: 'sent on the way out, and more' }
  assert.equal(checkDraft(server, newer, sentByUs(scope, 'a.py', server.content)), 'ours')
  assert.equal(checkDraft({ ...server, content: 'a teammate' }, newer, sentByUs(scope, 'a.py', 'a teammate')), 'conflict')
  assert.equal(sentByUs('another workspace', 'a.py', server.content), false)
  forgetSent(scope, 'a.py')
  assert.equal(sentByUs(scope, 'a.py', server.content), false)
})

test('an outside change is applied as whole-line edits that rebuild the new text and leave other lines alone', () => {
  const apply = (text, changes) => changes.reduceRight((out, c) => out.slice(0, c.from) + c.insert + out.slice(c.to), text)
  const before = '# mine\none\ntwo\nthree\nfour\n'
  for (const after of ['# theirs\n# mine\none\ntwo\nthree\nfour\n# end\n', '# mine\none\nTWO\nthree\nFOUR', '', before, 'one\nfour\n', 'x']) {
    assert.equal(apply(before, lineChanges(before, after)), after)
    assert.equal(apply(after, lineChanges(after, before)), before)
  }
  const changes = lineChanges(before, '# mine\nONE\ntwo\nthree\nFOUR\n')
  assert.deepEqual(changes.map((c) => before.slice(c.from, c.to)), ['one\n', 'four\n'])
})
