import { deny } from '@/lib/auth';
import { files, jsonFile } from '@/lib/data';

export const runtime = 'nodejs';

export async function GET(req: Request) {
  return (await deny()) ?? jsonFile(files.index(), req);
}
