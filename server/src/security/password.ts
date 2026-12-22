import { createHash, randomInt, timingSafeEqual } from 'node:crypto';
import bcrypt from 'bcryptjs';
import { env } from '../config/env.js';

export async function hashSecret(plain: string): Promise<string> {
  return bcrypt.hash(plain, env.BCRYPT_SALT_ROUNDS);
}

// Compared against when an account does not exist, so that answer takes as long as a wrong password. Made at startup,
// at the same cost as the real hashes: a hash made on first use would give that first request away.
const dummyHash = hashSecret('no account has this secret');

/** Checks a secret in the same time whether or not there is an account. Pass undefined when there is none. */
export async function verifySecret(plain: string, hash: string | undefined): Promise<boolean> {
  const matches = await bcrypt.compare(plain, hash ?? (await dummyHash));
  return hash !== undefined && matches;
}

/** Compares two strings in a time that depends on neither their contents nor their lengths. */
export function safeEqual(a: string, b: string): boolean {
  const digest = (value: string) => createHash('sha256').update(value).digest();
  return timingSafeEqual(digest(a), digest(b));
}

// 32 symbols without 0, O, 1 and I, which are easy to confuse on a printed card: 5 random bits each.
const CODE_ALPHABET = '23456789ABCDEFGHJKLMNPQRSTUVWXYZ';

/** A team's access code, such as AMONG-7KQ2M-XW9RB: 50 random bits after a fixed prefix. */
export function generateAccessCode(): string {
  const block = () =>
    Array.from({ length: 5 }, () => CODE_ALPHABET[randomInt(CODE_ALPHABET.length)]).join('');
  return `AMONG-${block()}-${block()}`;
}
