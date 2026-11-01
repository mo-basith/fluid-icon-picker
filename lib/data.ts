import 'server-only';
import { readFile, stat } from 'node:fs/promises';
import path from 'node:path';

/** Where the files the API serves live. Written out in full so the build ships exactly these (and next.config.ts lists them). */
export const files = {
  index: () => path.join(/*turbopackIgnore: true*/ process.cwd(), 'data', 'index.json'),
  cats: () => path.join(/*turbopackIgnore: true*/ process.cwd(), 'data', 'cats.json'),
  chunk: (k: number) => path.join(/*turbopackIgnore: true*/ process.cwd(), 'data', 'p', `${k}.json`),
  fluid: () => path.join(/*turbopackIgnore: true*/ process.cwd(), 'scripts', 'fluid_list.json'),
  synonyms: () => path.join(/*turbopackIgnore: true*/ process.cwd(), 'scripts', 'synonyms.json'),
};

/** Send one JSON file, with a validator so the browser can revalidate instead of re-downloading. */
export async function jsonFile(file: string, req: Request): Promise<Response> {
  try {
    const st = await stat(/*turbopackIgnore: true*/ file);
    const etag = `"${st.size.toString(16)}-${Math.floor(st.mtimeMs).toString(16)}"`;
    // private: a shared cache (the CDN) must never keep a copy; the browser may, but has to ask again first.
    const headers = { 'Content-Type': 'application/json', 'Cache-Control': 'private, no-cache', ETag: etag };
    if (req.headers.get('if-none-match') === etag) return new Response(null, { status: 304, headers });
    return new Response(await readFile(/*turbopackIgnore: true*/ file), { headers });
  } catch {
    return Response.json({ error: 'not found' }, { status: 404, headers: { 'Cache-Control': 'private, no-store' } });
  }
}
