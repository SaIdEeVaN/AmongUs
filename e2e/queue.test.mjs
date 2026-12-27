// node --test e2e/queue.test.mjs
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { runCompiled } from '../src/mission/queue.ts'

const snapshot = { language: 'cpp', round: 2, rev: 13 }
const ready = { status: 'ready', ticket: 'abc', result: { rows: [] } }
const accepted = { status: 'queued', ticket: 'abc', ahead: 2, poll_ms: 1500 }
const busy = (status) => Object.assign(new Error('Busy'), { status, data: { retry_in: 3 } })

function example(...steps) {
  const requests = [], stages = [], delays = []
  const controller = new AbortController()
  const request = async (path, opts) => {
    requests.push([path, opts.method || 'GET', opts.body])
    const step = steps.shift()
    if (step instanceof Error) throw step
    return step
  }
  const run = () => runCompiled(request, snapshot, controller.signal, (s) => stages.push(s.stage), async (delay) => delays.push(delay))
  return { requests, stages, delays, run, controller }
}

test('retry the same revision only on explicit refusal, then poll the accepted ticket', async () => {
  const check = example(busy(429), busy(503), accepted, new TypeError('offline'), busy(503), { ...accepted, status: 'running' }, ready)
  assert.deepEqual(await check.run(), ready.result)
  assert.deepEqual(check.stages, ['retry', 'retry', 'queued', 'reconnect', 'retry', 'running'])
  assert.deepEqual(check.requests.slice(0, 3), Array(3).fill(['/api/workspace/run?queue=true', 'POST', snapshot]))
  assert.deepEqual(check.requests.slice(3), Array(4).fill(['/api/workspace/run/abc', 'GET', undefined]))
  assert.ok(check.delays[0] >= 3000 && check.delays[2] >= 1500)
})

test('stop on changed files or ambiguous start failures', async () => {
  for (const error of [new TypeError('offline'), { status: 403 }, { status: 409 }, { status: 423 }, { status: 503 }]) {
    const check = example(Object.assign(new Error(), error), ready)
    await assert.rejects(check.run)
    assert.equal(check.requests.length, 1)
  }
})

test('discard a pending request when the editor changes', async () => {
  const controller = new AbortController()
  let calls = 0
  const request = async () => { calls++; return accepted }
  const run = runCompiled(request, snapshot, controller.signal, () => {})
  await Promise.resolve()
  controller.abort()
  await assert.rejects(run, { name: 'AbortError' })
  assert.equal(calls, 1)
})
