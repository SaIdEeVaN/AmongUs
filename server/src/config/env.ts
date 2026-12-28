import dotenv from 'dotenv';
import { z } from 'zod';

dotenv.config({ quiet: true });

const PLACEHOLDER = /dev-only|replace[_-]?(with|me)|change[_-]?(me|in|this)|your[_-]|placeholder|example/i;
const DEFAULT_DB_PASSWORDS = ['postgres', 'password', 'admin', 'root', 'secret', 'test'];

function databasePassword(url: string): string | null {
  try {
    const parsed = new URL(url);
    if (!['postgresql:', 'postgres:'].includes(parsed.protocol)) return null;
    return decodeURIComponent(parsed.password);
  } catch {
    return null;
  }
}

function isOrigin(value: string): boolean {
  try {
    return new URL(value).origin === value;
  } catch {
    return false;
  }
}

const positiveInt = (fallback: number) => z.coerce.number().int().positive().default(fallback);

const envSchema = z.object({
  // Production unless it is said otherwise: development mode returns internal error messages.
  NODE_ENV: z.enum(['development', 'test', 'production']).default('production'),
  PORT: z.coerce.number().int().min(1).max(65535).default(4000),
  CORS_ORIGIN: z
    .string()
    .default('http://localhost:5173')
    .transform((value) => value.split(',').map((o) => o.trim()))
    .refine((origins) => origins.every(isOrigin), {
      message: 'must be a comma-separated list of origins such as https://portal.example.org (no path, no *)',
    }),
  DATABASE_URL: z
    .string({ error: 'is required and has no default' })
    .refine((url) => databasePassword(url) !== null, { message: 'must be a postgresql:// URL', abort: true })
    .refine(
      (url) => {
        const password = databasePassword(url) ?? '';
        return (
          password !== '' &&
          !DEFAULT_DB_PASSWORDS.includes(password.toLowerCase()) &&
          !PLACEHOLDER.test(password)
        );
      },
      { message: 'must carry a real password, not an empty, default or placeholder one' },
    ),
  JWT_SECRET: z
    .string({ error: 'is required and has no default' })
    .min(32, 'must be at least 32 characters')
    .refine((secret) => !PLACEHOLDER.test(secret), { message: 'is a placeholder; generate a random one' })
    .refine((secret) => new Set(secret).size >= 8, { message: 'is too repetitive; generate a random one' }),
  JWT_EXPIRES_IN: z
    .string()
    .regex(/^[1-9]\d*[smhd]$/, 'must be a number and a unit, such as 8h')
    .default('8h'),
  BCRYPT_SALT_ROUNDS: z.coerce.number().int().min(8).max(14).default(12),
  // Registration stays closed while this is empty.
  REGISTRATION_CODE: z
    .string()
    .trim()
    .transform((code) => code || undefined)
    .refine((code) => code === undefined || (code.length >= 8 && !PLACEHOLDER.test(code)), {
      message: 'must be at least 8 characters and not a placeholder (leave it empty to close registration)',
    })
    .optional(),
  // How many reverse proxies in front of this server append to X-Forwarded-For.
  // 0 ignores the header: otherwise any client could claim any address.
  TRUST_PROXY: z.coerce.number().int().min(0).max(10).default(0),
  RATE_LIMIT_WINDOW_MS: positiveInt(15 * 60 * 1000),
  RATE_LIMIT_MAX_REQUESTS: positiveInt(250),
  LOGIN_MAX_FAILURES_PER_ACCOUNT: positiveInt(8),
  LOGIN_MAX_FAILURES_PER_IP: positiveInt(40),
  LOGIN_WINDOW_MS: positiveInt(15 * 60 * 1000),
  LOGIN_LOCKOUT_MS: positiveInt(10 * 60 * 1000),
});

export type Env = z.output<typeof envSchema>;

/** Validates a set of variables. The error names each bad variable and never repeats its value. */
export function parseEnv(source: Record<string, string | undefined>): Env {
  const parsed = envSchema.safeParse(source);
  if (parsed.success) return parsed.data;
  const problems = parsed.error.issues.map((issue) => `  ${issue.path.join('.')} ${issue.message}`);
  throw new Error(
    `Invalid server configuration:\n${problems.join('\n')}\nSee server/.env.example for how to set each variable.`,
  );
}

function loadEnv(): Env {
  try {
    return parseEnv(process.env);
  } catch (err) {
    console.error(err instanceof Error ? err.message : err);
    process.exit(1);
  }
}

export const env = loadEnv();
