interface Entry {
  failures: number;
  windowEndsAt: number;
  lockedUntil: number;
}

interface Options {
  maxFailures: number;
  windowMs: number;
  lockoutMs: number;
  maxKeys?: number;
  now?: () => number;
}

/**
 * Counts failed attempts per key and locks the key once it reaches the limit. State is in memory, so it holds for
 * one server process and a restart clears it.
 *
 * An attempt is counted as a failure when it starts, and given back when it succeeds. The slow password check runs in
 * between, so counting afterwards would let a burst of parallel guesses all pass the limit.
 */
export class FailureLimiter {
  private readonly entries = new Map<string, Entry>();
  private readonly maxKeys: number;
  private readonly now: () => number;

  constructor(private readonly options: Options) {
    this.maxKeys = options.maxKeys ?? 10_000;
    this.now = options.now ?? Date.now;
  }

  /** Starts an attempt. Returns 0 when it may go ahead, or the seconds to wait when the key is locked. */
  begin(key: string): number {
    const now = this.now();
    let entry = this.entries.get(key);
    if (entry && entry.lockedUntil > now) {
      return Math.ceil((entry.lockedUntil - now) / 1000);
    }
    if (!entry || entry.lockedUntil > 0 || entry.windowEndsAt <= now) {
      this.entries.delete(key);
      this.makeRoom(now);
      entry = { failures: 0, windowEndsAt: now + this.options.windowMs, lockedUntil: 0 };
      this.entries.set(key, entry);
    }
    entry.failures += 1;
    if (entry.failures >= this.options.maxFailures) {
      entry.lockedUntil = now + this.options.lockoutMs;
    }
    return 0;
  }

  /** Gives one attempt back because it was not a failure. */
  refund(key: string): void {
    const entry = this.entries.get(key);
    if (!entry) return;
    entry.failures -= 1;
    if (entry.failures < this.options.maxFailures) entry.lockedUntil = 0;
    if (entry.failures <= 0) this.entries.delete(key);
  }

  /** Forgets a key: its owner has just proved who they are. */
  clear(key: string): void {
    this.entries.delete(key);
  }

  private makeRoom(now: number): void {
    if (this.entries.size < this.maxKeys) return;
    for (const [key, entry] of this.entries) {
      if (Math.max(entry.windowEndsAt, entry.lockedUntil) <= now) this.entries.delete(key);
    }
    // Still full: drop the oldest keys, unlocked ones first, so a flood of names cannot grow the map.
    for (const lockedToo of [false, true]) {
      for (const [key, entry] of this.entries) {
        if (this.entries.size < this.maxKeys) return;
        if (lockedToo || entry.lockedUntil <= now) this.entries.delete(key);
      }
    }
  }
}
