import { deny } from '@/lib/auth';
import { files, jsonFile } from '@/lib/data';

export const runtime = 'nodejs';

/** Myicons file name -> Fluid Icons name. Admin only. */
export async function GET(req: Request) {
  return (await deny('admin')) ?? jsonFile(files.fluid(), req);
}
