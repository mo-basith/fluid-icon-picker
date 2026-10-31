import { currentRole, unauthorized } from '@/lib/auth';

export const runtime = 'nodejs';

export async function GET() {
  const role = await currentRole();
  if (!role) return unauthorized();
  return Response.json({ role }, { headers: { 'Cache-Control': 'private, no-store' } });
}
