import 'server-only';
import { cookies } from 'next/headers';
import { COOKIE, roleFromToken } from './session';
import type { Role } from './types';

export async function currentRole(): Promise<Role | null> {
  const jar = await cookies();
  return roleFromToken(jar.get(COOKIE)?.value);
}

const NO_STORE = { 'Cache-Control': 'private, no-store' };

export const unauthorized = () => Response.json({ error: 'unauthorized' }, { status: 401, headers: NO_STORE });

/** Returns null when the caller is allowed in, else the 401 to send back. */
export async function deny(need: Role = 'team'): Promise<Response | null> {
  const role = await currentRole();
  if (!role) return unauthorized();
  if (need === 'admin' && role !== 'admin') return unauthorized();
  return null;
}
