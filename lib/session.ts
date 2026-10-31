import 'server-only';
import { createHmac, pbkdf2, timingSafeEqual } from 'node:crypto';
import { promisify } from 'node:util';
import type { Role } from './types';

const pbkdf2Async = promisify(pbkdf2);

export const COOKIE = 'iconpicker_session';
export const YEAR = 60 * 60 * 24 * 365;
const ITER = 210000;

function env(name: string): string {
  const v = process.env[name];
  if (!v) throw new Error(`Missing environment variable ${name}`);
  return v;
}

const eq = (a: Buffer, b: Buffer) => a.length === b.length && timingSafeEqual(a, b);

async function matches(pw: string, salt: string, hash: string): Promise<boolean> {
  const got = await pbkdf2Async(pw, Buffer.from(salt, 'base64'), ITER, 32, 'sha256');
  return eq(got, Buffer.from(hash, 'base64'));
}

/** Check a password against both salted hashes. Admin wins if (oddly) both match. */
export async function roleForPassword(pw: string): Promise<Role | null> {
  const [admin, team] = await Promise.all([
    matches(pw, env('ADMIN_SALT'), env('ADMIN_HASH')),
    matches(pw, env('TEAM_SALT'), env('TEAM_HASH')),
  ]);
  return admin ? 'admin' : team ? 'team' : null;
}

/** Ties a cookie to the hash it was issued for, so changing a password logs that role out everywhere. */
function fingerprint(role: Role): string {
  const hash = env(role === 'admin' ? 'ADMIN_HASH' : 'TEAM_HASH');
  return createHmac('sha256', env('SESSION_SECRET')).update('fp:' + hash).digest('base64url').slice(0, 12);
}

const sign = (payload: string) => createHmac('sha256', env('SESSION_SECRET')).update(payload).digest('base64url');

export function makeToken(role: Role): string {
  const exp = Math.floor(Date.now() / 1000) + YEAR;
  const payload = `${role}.${exp}.${fingerprint(role)}`;
  return `${payload}.${sign(payload)}`;
}

export function roleFromToken(token: string | undefined): Role | null {
  if (!token) return null;
  const parts = token.split('.');
  if (parts.length !== 4) return null;
  const [role, exp, fp, sig] = parts;
  if (role !== 'team' && role !== 'admin') return null;
  const payload = `${role}.${exp}.${fp}`;
  if (!eq(Buffer.from(sig), Buffer.from(sign(payload)))) return null;
  if (!(Number(exp) > Date.now() / 1000)) return null;
  if (!eq(Buffer.from(fp), Buffer.from(fingerprint(role)))) return null;
  return role;
}

export const cookieOptions = {
  httpOnly: true,
  secure: true,
  sameSite: 'lax' as const,
  path: '/',
  maxAge: YEAR,
};
