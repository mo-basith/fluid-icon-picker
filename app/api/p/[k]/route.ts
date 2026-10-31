import { deny } from '@/lib/auth';
import { files, jsonFile } from '@/lib/data';

export const runtime = 'nodejs';

export async function GET(req: Request, ctx: { params: Promise<{ k: string }> }) {
  const denied = await deny();
  if (denied) return denied;
  const { k } = await ctx.params;
  if (!/^\d{1,4}$/.test(k)) return Response.json({ error: 'not found' }, { status: 404 });
  return jsonFile(files.chunk(Number(k)), req);
}
