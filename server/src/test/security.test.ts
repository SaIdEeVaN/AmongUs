import './setup.js';
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { FailureLimiter } from '../security/failureLimiter.js';
import { generateAccessCode, hashSecret, safeEqual, verifySecret } from '../security/password.js';

test('access codes are readable, random and carry no team code', () => {
  const codes = Array.from({ length: 3000 }, generateAccessCode);
  const symbols = new Set<string>();
  for (const code of codes) {
    assert.match(code, /^AMONG-[2-9A-HJ-NP-Z]{5}-[2-9A-HJ-NP-Z]{5}$/);
    for (const c of code.slice('AMONG-'.length).replace('-', '')) symbols.add(c);
  }
  assert.equal(new Set(codes).size, codes.length);
  assert.equal(symbols.size, 32); // 10 symbols of 5 bits each: 50 bits, more than the 40 required
});

test('a missing account never verifies, whatever is typed', async () => {
  const hash = await hashSecret('right');
  assert.equal(await verifySecret('right', hash), true);
  assert.equal(await verifySecret('wrong', hash), false);
  assert.equal(await verifySecret('no account has this secret', undefined), false);
});

test('safeEqual compares strings of any length', () => {
  assert.equal(safeEqual('abc', 'abc'), true);
  assert.equal(safeEqual('abc', 'abd'), false);
  assert.equal(safeEqual('abc', 'abcd'), false);
});

test('the failure limiter locks at the limit, and opens again after the lockout', () => {
  let now = 1000;
  const limiter = new FailureLimiter({ maxFailures: 3, windowMs: 10_000, lockoutMs: 5_000, now: () => now });
  assert.deepEqual([1, 2, 3].map(() => limiter.begin('a')), [0, 0, 0]);
  assert.equal(limiter.begin('a'), 5);
  assert.equal(limiter.begin('b'), 0);
  now += 5_000;
  assert.deepEqual([1, 2, 3, 4].map(() => limiter.begin('a')), [0, 0, 0, 5]);
});

test('the failure limiter forgets old failures, and a success gives its attempt back', () => {
  let now = 1000;
  const limiter = new FailureLimiter({ maxFailures: 2, windowMs: 10_000, lockoutMs: 5_000, now: () => now });
  limiter.begin('a');
  now += 10_000;
  assert.equal(limiter.begin('a'), 0);
  assert.equal(limiter.begin('a'), 0); // the second one locks...
  limiter.refund('a'); // ...unless it turns out to be right
  assert.equal(limiter.begin('a'), 0);
  assert.ok(limiter.begin('a') > 0);
  limiter.clear('a');
  assert.equal(limiter.begin('a'), 0);
});

test('a flood of names cannot grow the limiter or push out a locked key', () => {
  const limiter = new FailureLimiter({ maxFailures: 2, windowMs: 10_000, lockoutMs: 5_000, maxKeys: 10, now: () => 0 });
  limiter.begin('locked');
  limiter.begin('locked');
  for (let i = 0; i < 100; i += 1) limiter.begin(`name${i}`);
  assert.ok(limiter.begin('locked') > 0);
  assert.equal((limiter as unknown as { entries: Map<string, unknown> }).entries.size, 10);
});
