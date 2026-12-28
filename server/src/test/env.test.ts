import './setup.js';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { parseEnv } from '../config/env.js';

const good = {
  DATABASE_URL: 'postgresql://app:u7Gk2vQ9@db.internal:5432/event',
  JWT_SECRET: 'q8Zr1Lw5Xn3Vb7Td9Hc2Mf6Kj4Ps0Ga8',
};

test('a real secret and a real database password are enough', () => {
  const env = parseEnv(good);
  assert.equal(env.NODE_ENV, 'production');
  assert.equal(env.REGISTRATION_CODE, undefined);
  assert.equal(env.TRUST_PROXY, 0);
  assert.deepEqual(env.CORS_ORIGIN, ['http://localhost:5173']);
});

test('the signing secret has no default and must be real in every mode', () => {
  const bad = [
    undefined,
    '',
    'q8Zr1Lw5Xn3Vb7Td9Hc2Mf6Kj4Ps0Ga', // 31 characters
    'a'.repeat(64),
    'dev-only-among-us-jwt-secret-change-in-production', // the old built-in default
    'REPLACE_WITH_MIN_32_CHAR_RANDOM_JWT_SECRET_KEY', // the old .env.example value
    'please-change-me-please-change-me-0123',
  ];
  for (const NODE_ENV of ['development', 'test', 'production', undefined]) {
    for (const JWT_SECRET of bad) {
      assert.throws(() => parseEnv({ ...good, NODE_ENV, JWT_SECRET }), /JWT_SECRET/, String(JWT_SECRET));
    }
  }
});

test('the database URL has no default and must carry a real password', () => {
  const bad = [
    undefined,
    '',
    'not a url',
    'mysql://app:u7Gk2vQ9@db/event',
    'postgresql://postgres:postgres@localhost:5432/among_us_event?schema=public', // the old built-in default
    'postgresql://postgres:CHANGE_ME@localhost:5432/among_us_event',
    'postgresql://postgres@localhost:5432/among_us_event',
  ];
  for (const DATABASE_URL of bad) {
    assert.throws(() => parseEnv({ ...good, DATABASE_URL }), /DATABASE_URL/, String(DATABASE_URL));
  }
});

test('an empty registration code means closed, and a weak or placeholder one is refused', () => {
  assert.equal(parseEnv({ ...good, REGISTRATION_CODE: '  ' }).REGISTRATION_CODE, undefined);
  assert.equal(parseEnv({ ...good, REGISTRATION_CODE: 'crew-4821-go' }).REGISTRATION_CODE, 'crew-4821-go');
  for (const REGISTRATION_CODE of ['short', 'CHANGE_ME_PLEASE']) {
    assert.throws(() => parseEnv({ ...good, REGISTRATION_CODE }), /REGISTRATION_CODE/);
  }
});

test('origins must be exact', () => {
  assert.deepEqual(parseEnv({ ...good, CORS_ORIGIN: 'https://a.test, http://b.test:81' }).CORS_ORIGIN, [
    'https://a.test',
    'http://b.test:81',
  ]);
  for (const CORS_ORIGIN of ['*', '', 'https://a.test/', 'https://a.test,*']) {
    assert.throws(() => parseEnv({ ...good, CORS_ORIGIN }), /CORS_ORIGIN/);
  }
});

test('the server stops at startup with a clear message that does not repeat the value', () => {
  const serverEntry = fileURLToPath(new URL('../server.ts', import.meta.url));
  const tsx = pathToFileURL(fileURLToPath(import.meta.resolve('tsx'))).href;
  const run = spawnSync(process.execPath, ['--import', tsx, serverEntry], {
    cwd: mkdtempSync(join(tmpdir(), 'env-test-')), // away from any server/.env
    env: { PATH: process.env.PATH, DATABASE_URL: good.DATABASE_URL, JWT_SECRET: 'short-secret-value' },
    encoding: 'utf8',
    timeout: 60_000,
  });
  assert.equal(run.status, 1);
  assert.match(run.stderr, /JWT_SECRET must be at least 32 characters/);
  assert.doesNotMatch(run.stderr + run.stdout, /short-secret-value|u7Gk2vQ9/);
});
