import assert from 'node:assert/strict'
import test from 'node:test'
import { checkDraft, readDrafts, writeDrafts } from '../src/mission/drafts.js'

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
