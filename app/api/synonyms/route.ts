import { deny } from '@/lib/auth';
import { files, jsonFile } from '@/lib/data';

export const runtime = 'nodejs';

/** Alias groups for the search (scripts/synonyms.json). They come from the icons' own vocabulary, so they need the login too. */
export async function GET(req: Request) {
  return (await deny()) ?? jsonFile(files.synonyms(), req);
}
