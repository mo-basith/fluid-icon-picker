import { SYN, TRAVEL } from './constants';
import type { Cat, Role, Row } from './types';

const sing = (w: string) =>
  w.length > 3 && w.endsWith('ies') ? w.slice(0, -3) + 'y'
  : w.length > 3 && /(ss|x|ch|sh)es$/.test(w) ? w.slice(0, -2)
  : w.length > 3 && w.endsWith('s') && !w.endsWith('ss') ? w.slice(0, -1) : w;
const words = (s: string) => s.toLowerCase().split(/[^a-z0-9]+/).filter(Boolean);

type Voc = Map<string, { n: Set<number>; t: Set<number> }>;

function buildVoc(rows: Row[]): Voc {
  const voc: Voc = new Map();
  const add = (w: string, i: number, kind: 'n' | 't') => {
    w = sing(w);
    let v = voc.get(w);
    if (!v) { v = { n: new Set(), t: new Set() }; voc.set(w, v); }
    v[kind].add(i);
  };
  rows.forEach((r, i) => {
    const nw = new Set([...words(r.n), ...words(r.f)]);
    nw.forEach(w => add(w, i, 'n'));
    r.t.forEach(t => words(t).forEach(w => { if (!nw.has(w)) add(w, i, 't'); }));
  });
  return voc;
}

/** True when the edit distance is exactly 1 (a swap of neighbours counts as one). */
function ed1(a: string, b: string): boolean {
  const la = a.length, lb = b.length;
  if (Math.abs(la - lb) > 1 || a === b) return false;
  let i = 0, j = 0, diff = 0;
  if (la === lb) {
    for (; i < la; i++) {
      if (a[i] !== b[i]) {
        if (++diff > 1) return false;
        if (i + 1 < la && a[i] === b[i + 1] && a[i + 1] === b[i] && diff === 1) i++;
      }
    }
    return diff === 1;
  }
  const [s, l] = la < lb ? [a, b] : [b, a];
  while (i < s.length && j < l.length) {
    if (s[i] === l[j]) { i++; j++; } else { if (++diff > 1) return false; j++; }
  }
  return true;
}

export interface SearchResult { list: number[]; used: string[] }

export function createSearch(rows: Row[], cats: Cat[]) {
  const voc = buildVoc(rows);
  const isTravel = (c: number) => TRAVEL.includes(cats[c].name);

  function termHits(t: string) {
    const out = new Map<number, number>(), used: string[] = [];
    const put = (set: Set<number>, w: number) => set.forEach(i => { if ((out.get(i) || 0) < w) out.set(i, w); });
    const syn = (word: string, w: number) => {
      for (const alt of SYN[word] || []) {
        let hit: Set<number> | undefined;
        for (const ww of words(alt).map(sing)) {
          const vv = voc.get(ww);
          const s = vv ? new Set([...vv.n, ...vv.t]) : new Set<number>();
          hit = hit ? new Set([...hit].filter(i => s.has(i))) : s;
        }
        let added = 0;
        if (hit) hit.forEach(i => { if (!out.has(i)) { out.set(i, w); added++; } });
        if (added) used.push(alt);
      }
    };
    const v = voc.get(t);
    if (v) { put(v.n, 10); put(v.t, 6); }
    syn(t, 4);
    if (!v && t.length >= 4) { // typo: words one letter away, and their synonyms
      const near: string[] = [];
      for (const [w, vv] of voc) if (w.length >= 3 && ed1(t, w)) { near.push(w); put(vv.n, 3); put(vv.t, 2); }
      near.forEach(w => { used.push(w); syn(w, 1); });
    }
    return { out, used };
  }

  /** Whole words, synonyms, typos forgiven; names before tags; travel first; admin: Fluid Icons first. */
  function run(q: string, cat: number, role: Role | null, fluid: Record<string, string>): SearchResult {
    const terms = [...new Set(words(q).map(sing))];
    if (!terms.length) return { list: [], used: [] };
    let score: Map<number, number> | null = null;
    const used: string[] = [];
    for (const t of terms) {
      const { out, used: u } = termHits(t);
      used.push(...u);
      if (!score) { score = out; continue; }
      const next = new Map<number, number>();
      for (const [i, w] of score) { const w2 = out.get(i); if (w2) next.set(i, w + w2); }
      score = next;
    }
    const sc = score!;
    let list = [...sc.keys()];
    if (cat >= 0) list = list.filter(i => rows[i].c === cat);
    const adm = role === 'admin';
    list.sort((a, b) => {
      const ra = rows[a], rb = rows[b];
      if (adm) { const fa = fluid[ra.f] ? 1 : 0, fb = fluid[rb.f] ? 1 : 0; if (fa !== fb) return fb - fa; }
      const d = sc.get(b)! - sc.get(a)!; if (d) return d;
      const ta = isTravel(ra.c) ? 1 : 0, tb = isTravel(rb.c) ? 1 : 0; if (ta !== tb) return tb - ta;
      return ra.f < rb.f ? -1 : ra.f > rb.f ? 1 : 0;
    });
    return { list, used: [...new Set(used)] };
  }

  return { run, isTravel };
}
