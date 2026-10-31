import { cookies } from 'next/headers';
import { COOKIE, cookieOptions, makeToken, roleForPassword } from '@/lib/session';

export const runtime = 'nodejs';

const NO_STORE = { 'Cache-Control': 'private, no-store' };

export async function POST(req: Request) {
  let password: unknown;
  try {
    if (!(req.headers.get('content-type') ?? '').includes('application/json')) throw new Error('type');
    ({ password } = await req.json());
  } catch {
    return Response.json({ error: 'bad request' }, { status: 400, headers: NO_STORE });
  }
  if (typeof password !== 'string' || !password || password.length > 256) {
    return Response.json({ error: 'wrong' }, { status: 401, headers: NO_STORE });
  }
  const role = await roleForPassword(password);
  if (!role) return Response.json({ error: 'wrong' }, { status: 401, headers: NO_STORE });
  (await cookies()).set(COOKIE, makeToken(role), cookieOptions);
  return Response.json({ role }, { headers: NO_STORE });
}
