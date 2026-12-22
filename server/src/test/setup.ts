/**
 * Import this first in a test: it sets the configuration before any other module reads it. Every value is made up.
 * TRUST_PROXY is 1 so that a test can pose as many addresses through X-Forwarded-For.
 */
import { createServer } from 'node:http';
import type { AddressInfo } from 'node:net';
import type { Express } from 'express';

const TEST_ENV = {
  NODE_ENV: 'test',
  CORS_ORIGIN: 'http://portal.test',
  DATABASE_URL: 'postgresql://tester:not-a-real-pw-1@127.0.0.1:1/unused',
  JWT_SECRET: 'unit-tests-only-0123456789-abcdefghijk',
  BCRYPT_SALT_ROUNDS: '8',
  REGISTRATION_CODE: 'unit-code-2468',
  TRUST_PROXY: '1',
  RATE_LIMIT_MAX_REQUESTS: '100000',
  LOGIN_MAX_FAILURES_PER_ACCOUNT: '3',
  LOGIN_MAX_FAILURES_PER_IP: '6',
};
Object.assign(process.env, TEST_ENV);
console.log = () => {}; // one request line per call would bury the results; warnings and errors stay

/** Stands in for the database client: db/prisma.ts reuses whatever it finds here. */
export function useFakePrisma(fake: object): void {
  (globalThis as { prisma?: unknown }).prisma = fake;
}

export interface Reply {
  status: number;
  headers: Headers;
  text: string;
  body: { success: boolean; data?: any; error?: { code: string; message: string } };
}

export type Call = (
  method: string,
  path: string,
  options?: { body?: unknown; rawBody?: string; token?: string; ip?: string },
) => Promise<Reply>;

/** Serves the app on a free loopback port for one test file. */
export async function startApp(app: Express): Promise<{ call: Call; close: () => Promise<void> }> {
  const server = createServer(app);
  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}/api/v1`;
  const call: Call = async (method, path, { body, rawBody, token, ip = '10.0.0.1' } = {}) => {
    const res = await fetch(base + path, {
      method,
      headers: {
        'Content-Type': 'application/json',
        'X-Forwarded-For': ip,
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: rawBody ?? (body === undefined ? undefined : JSON.stringify(body)),
    });
    const text = await res.text();
    return { status: res.status, headers: res.headers, text, body: JSON.parse(text) };
  };
  const close = () =>
    new Promise<void>((resolve) => {
      server.close(() => resolve());
      server.closeAllConnections();
    });
  return { call, close };
}
