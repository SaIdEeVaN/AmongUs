// Once a ticket exists, only read its status. A dropped connection must never launch another build.
function pause(ms, signal) {
  return new Promise((resolve, reject) => {
    const stop = () => { clearTimeout(timer); reject(signal.reason) }
    const timer = setTimeout(() => {
      signal.removeEventListener('abort', stop)
      resolve()
    }, ms)
    signal.addEventListener('abort', stop, { once: true })
  })
}

export async function runCompiled(request, snapshot, signal, progress, wait = pause) {
  let ticket
  let failures = 0
  while (true) {
    signal.throwIfAborted()
    let reply
    try {
      reply = ticket
        ? await request('/api/workspace/run/' + encodeURIComponent(ticket), { signal })
        : await request('/api/workspace/run?queue=true', { method: 'POST', body: snapshot, signal })
      failures = 0
    } catch (error) {
      signal.throwIfAborted()
      const seconds = Number(error.data?.retry_in)
      const refused = [429, 503].includes(error.status) && seconds > 0 && Number.isFinite(seconds)
      const disconnected = ticket && (!error.status || [502, 503, 504].includes(error.status))
      if (!refused && (!disconnected || ++failures > 5)) throw error
      // Spread retries when the whole room is given the same retry time.
      const delay = (refused ? Math.max(seconds, 1) : Math.min(2 ** failures, 12)) * 1000 + Math.random() * 500
      progress({ stage: refused ? 'retry' : 'reconnect', retryAt: Date.now() + delay })
      await wait(delay, signal)
      continue
    }
    signal.throwIfAborted()
    if (reply?.status === 'ready' && reply.result) return reply.result
    if (Array.isArray(reply?.rows)) return reply  // a server still on the synchronous API
    if (!reply?.ticket || !['queued', 'running'].includes(reply.status)) throw new Error('The compiler returned an unknown status.')
    ticket = reply.ticket
    progress({ stage: reply.status, ahead: reply.ahead })
    await wait(Math.max(500, Number(reply.poll_ms) || 1500) + Math.random() * 250, signal)
  }
}
