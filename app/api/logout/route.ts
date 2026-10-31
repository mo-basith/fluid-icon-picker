import { cookies } from 'next/headers';
import { COOKIE, cookieOptions } from '@/lib/session';

export const runtime = 'nodejs';

export async function POST() {
  (await cookies()).set(COOKIE, '', { ...cookieOptions, maxAge: 0 });
  return Response.json({ ok: true }, { headers: { 'Cache-Control': 'private, no-store' } });
}
