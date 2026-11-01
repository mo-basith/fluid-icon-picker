import { TRAVEL } from './constants';
import type { Cat, Role, Row } from './types';

/**
 * Alias groups: words (or short phrases) that mean the same thing. See scripts/synonyms.json.
 * `lead` (one or two of the words) names the plain icons: an icon whose file name holds a lead word ranks with the
 * whole-word name hits for any other word of the group.
 */
export interface SynonymGroup { words: string[]; lead?: string[] }
export type SynonymGroups = SynonymGroup[];

/**
 * How a word matched, best first. A higher tier always outranks a lower one; within a tier, name beats tag.
 *   1 the word, whole, in the icon's name      2 the word, whole, in its tags
 *   3 an alias of the word (a lead alias is tier 1, level with names)   4 the start of the word being typed (3+ letters)
 *   5 a typo of the word, and its aliases
 */
/** Within a tier, a little extra (always under 2, the smallest gap between tiers) puts the best icon first. */
const BONUS = {
  STEM: 0.6,    // the matched word is in the icon's file name, not only its display name
  CLOSE: 0.6,   // for an alias: its neighbours in the group count as closer than words further along
  PLAIN: 0.3,   // a short name: "car" before "car-charging-station-pin"
  COVER: 0.1,   // per alias word the icon also matches (up to 3)
  LEAD: -0.1,   // a lead alias's icon sits just behind a name that is exactly the word, and level with or ahead of longer names
};
const W = {
  NAME: 100, TAG: 60,
  ALIAS_NAME: 40, ALIAS_TAG: 30,
  PREFIX_NAME: 20, PREFIX_TAG: 15,
  TYPO_NAME: 10, TYPO_TAG: 8, TYPO_ALIAS: 5,
};

/** Fewer than this many icons with every word of a query, and icons with some of the words are added. */
const LOOSE_BELOW = 12;

const sing = (w: string) =>
  w.length > 3 && w.endsWith('ies') ? w.slice(0, -3) + 'y'
  : w.length > 3 && /(ss|x|ch|sh)es$/.test(w) ? w.slice(0, -2)
  : w.length > 3 && w.endsWith('s') && !w.endsWith('ss') ? w.slice(0, -1) : w;
const words = (s: string) => s.toLowerCase().split(/[^a-z0-9]+/).filter(Boolean);
/** A word or phrase as the search sees it: lower case, singular, single spaces. */
const norm = (s: string) => words(s).map(sing).join(' ');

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

export interface SearchResult {
  list: number[]; used: string[];
  /** how many query parts there are (a phrase alias counts as one), and how many icons match every one of them */
  parts: number; matchAll: number;
}
interface Unit { key: string; wordsIn: string[]; phrase: boolean }

export function createSearch(rows: Row[], cats: Cat[], groups: SynonymGroups = []) {
  const voc = buildVoc(rows);
  const real = (s: string) => words(s).filter(w => !/^\d+$/.test(w));   // numbers like the 2 in "car.2" don't count
  const stemWords = rows.map(r => new Set(real(r.f).map(sing)));
  // fewer words in an icon's name (the longer of display name and file name) means a plainer icon
  const plain = rows.map(r => BONUS.PLAIN / Math.max(1, real(r.n).length, real(r.f).length));
  const inStem = (i: number, key: string) => key.split(' ').every(w => stemWords[i].has(w));
  // a tag that sits on many icons whose names never use the word (like "approve" on server icons) is noise:
  // where the word has a curated meaning, it counts as an alias instead of an exact tag
  const weakTag = (w: string) => { const v = voc.get(w); return !!v && v.t.size >= 30 && v.n.size * 20 <= v.t.size; };
  const isTravel = (c: number) => TRAVEL.includes(cats[c].name);

  // alias index: normalised entry -> the groups it is in; and how to show an entry
  const groupsOf = new Map<string, number[]>();
  const shown = new Map<string, string>();
  const leads: string[][] = [];
  const members: string[][] = groups.map((g, gi) => {
    const keys: string[] = [];
    leads[gi] = (g.lead || []).map(norm);
    for (const raw of g.words) {
      const k = norm(raw);
      if (!k || keys.includes(k)) continue;
      keys.push(k);
      if (!shown.has(k)) shown.set(k, raw.toLowerCase());
      const at = groupsOf.get(k);
      if (at) at.push(gi); else groupsOf.set(k, [gi]);
    }
    return keys;
  });

  // icons that carry every word of an entry: in the name (n), or anywhere in name or tags (any)
  const entryCache = new Map<string, { n: Set<number>; any: Set<number> }>();
  function entryHits(key: string) {
    let h = entryCache.get(key);
    if (h) return h;
    let n: Set<number> | undefined, any: Set<number> | undefined;
    for (const w of key.split(' ')) {
      const v = voc.get(w);
      const wn = v ? v.n : new Set<number>();
      const wa = v ? new Set([...v.n, ...v.t]) : new Set<number>();
      n = n ? new Set([...n].filter(i => wn.has(i))) : wn;
      any = any ? new Set([...any].filter(i => wa.has(i))) : wa;
    }
    h = { n: n ?? new Set(), any: any ?? new Set() };
    entryCache.set(key, h);
    return h;
  }

  /** Hits for one unit of the query: icon index -> weight, plus the alias words that added icons. */
  function unitHits(u: Unit, last: boolean) {
    const out = new Map<number, number>(), used: string[] = [], cover = new Map<number, number>();
    // `key`: the word these icons matched, so an icon with it in the file name scores a little higher
    const put = (set: Iterable<number>, w: number, key?: string, extra = 0) => {
      for (const i of set) {
        const v = w + extra + (key && inStem(i, key) ? BONUS.STEM : 0);
        if ((out.get(i) || 0) < v) out.set(i, v);
      }
    };

    // 1 and 2: the word itself, whole
    let exact = false;
    if (u.phrase) {
      const h = entryHits(u.key);
      put(h.n, W.NAME, u.key); put(h.any, W.TAG);
      exact = h.any.size > 0;
    } else {
      const v = voc.get(u.key);
      if (v) {
        put(v.n, W.NAME, u.key);
        put(v.t, groupsOf.has(u.key) && weakTag(u.key) ? W.ALIAS_TAG : W.TAG);
        exact = true;
      }
    }

    // 3: aliases
    const alias = (key: string, wn: number, wt: number, lead = false) => {
      for (const gi of groupsOf.get(key) || []) {
        const at = members[gi].indexOf(key);
        if (lead && !leads[gi].includes(key)) {
          // lead words: icons named after them (in the file name) are as good as the word itself, just behind an exact name.
          // A lead word searched for already points at its own plain icons, so it pulls in no other lead.
          for (const m of leads[gi]) {
            if (m === key) continue;
            const before = out.size;
            put([...entryHits(m).n].filter(i => inStem(i, m)), W.NAME + BONUS.LEAD, m);
            for (const i of entryHits(m).any) cover.set(i, (cover.get(i) || 0) + 1);
            if (out.size > before) { const d = shown.get(m)!; if (!used.includes(d)) used.push(d); }
          }
        }
        for (const m of members[gi]) {
          if (m === key) continue;
          const h = entryHits(m);
          const before = out.size;
          const close = BONUS.CLOSE / (1 + Math.abs(members[gi].indexOf(m) - at));
          put(h.n, wn, m, close); put(h.any, wt, undefined, close);
          // two lead words (clock, timer) are different plain icons, not more of the same: an icon with both is no closer to either
          if (!(leads[gi].includes(key) && leads[gi].includes(m))) for (const i of h.any) cover.set(i, (cover.get(i) || 0) + 1);
          if (out.size > before) { const d = shown.get(m)!; if (!used.includes(d)) used.push(d); }
        }
      }
    };
    alias(u.key, W.ALIAS_NAME, W.ALIAS_TAG, !u.phrase);   // a phrase ("map pin") asks for something more exact than a lead's plain icon

    // 4: the start of the word being typed (the last word of the query only)
    let prefixed = false;
    if (last && !u.phrase && u.key.length >= 3) {
      const finished: string[] = [];
      for (const [w, vv] of voc) {
        if (w !== u.key && w.startsWith(u.key)) {
          put(vv.n, W.PREFIX_NAME); put(vv.t, W.PREFIX_TAG); prefixed = true;
          if (groupsOf.has(w)) finished.push(w);
        }
      }
      // an unfinished word ("fligh") that completes to an alias word brings that word's group, ranked like a typo's aliases.
      // A whole word ("car") is finished: it does not pull in the groups of "card" and "cart".
      if (!exact) for (const w of finished) {
        const before = out.size;
        alias(w, W.TYPO_ALIAS, W.TYPO_ALIAS);
        if (out.size > before && !used.includes(w)) used.push(w);
      }
    }

    // 5: typos (only when nothing else knows the word), with the aliases of the word they were meant to be
    if (!exact && !prefixed && !u.phrase && u.key.length >= 4 && !groupsOf.has(u.key)) {   // a word with aliases is a word, not a typo
      const near: string[] = [];
      for (const [w, vv] of voc) if (w.length >= 3 && ed1(u.key, w)) { near.push(w); put(vv.n, W.TYPO_NAME); put(vv.t, W.TYPO_TAG); }
      for (const w of near) {
        if (!used.includes(w)) used.push(w);
        alias(w, W.TYPO_ALIAS, W.TYPO_ALIAS);
      }
    }
    for (const [i, w] of out) out.set(i, w + plain[i] + Math.min(cover.get(i) || 0, 3) * BONUS.COVER);
    return { out, used };
  }

  // alias phrases (two or three words), for completing an unfinished last word
  const phrases = [...groupsOf.keys()].filter(k => k.includes(' ')).sort((a, b) => a.length - b.length || (a < b ? -1 : 1));
  /** The alias phrase that the words end in the start of ("travel doc" -> "travel document"), if there is one. */
  function completion(ws: string[]): string | undefined {
    const tail = ws[ws.length - 1];
    if (tail.length < 2) return undefined;
    const head = ws.slice(0, -1).join(' ') + ' ';
    return phrases.find(k => k.split(' ').length === ws.length && k.startsWith(head + tail));
  }

  /**
   * Split the query into units: a run of words that is an alias phrase ("boarding pass") stays together. When the query's
   * last words are the start of a phrase ("boarding pa"), the phrase is read as typed in full.
   */
  function units(terms: string[]): Unit[] {
    const out: Unit[] = [];
    for (let i = 0; i < terms.length;) {
      let took = 0;
      for (let len = Math.min(3, terms.length - i); len >= 2; len--) {
        const part = terms.slice(i, i + len);
        const key = part.join(' ');
        if (groupsOf.has(key)) { out.push({ key, wordsIn: part, phrase: true }); took = len; break; }
        const full = i + len === terms.length ? completion(part) : undefined;
        if (full) { out.push({ key: full, wordsIn: part, phrase: true }); took = len; break; }
      }
      if (!took) { out.push({ key: terms[i], wordsIn: [terms[i]], phrase: false }); took = 1; }
      i += took;
    }
    return out;
  }

  /** Whole words, aliases, the start of a word, typos; names before tags; travel first; admin: Fluid Icons first. */
  function run(q: string, cat: number, role: Role | null, fluid: Record<string, string>): SearchResult {
    const terms = [...new Set(words(q).map(sing))];
    if (!terms.length) return { list: [], used: [], parts: 0, matchAll: 0 };
    const us = units(terms);
    // per icon: how many parts of the query it matches, and the weights added up
    const sc = new Map<number, number>(), hits = new Map<number, number>();
    const used: string[] = [];
    us.forEach((u, k) => {
      const { out, used: usedHere } = unitHits(u, k === us.length - 1);
      used.push(...usedHere);
      for (const [i, w] of out) { sc.set(i, (sc.get(i) || 0) + w); hits.set(i, (hits.get(i) || 0) + 1); }
    });
    let list = [...sc.keys()];
    if (cat >= 0) list = list.filter(i => rows[i].c === cat);
    // icons with every part come first; fewer than LOOSE_BELOW of them, and icons with some of the parts follow,
    // the more parts the better
    const matchAll = list.filter(i => hits.get(i) === us.length).length;
    if (matchAll >= LOOSE_BELOW) list = list.filter(i => hits.get(i) === us.length);
    const adm = role === 'admin';
    list.sort((a, b) => {
      const ra = rows[a], rb = rows[b];
      const h = hits.get(b)! - hits.get(a)!; if (h) return h;
      if (adm) { const fa = fluid[ra.f] ? 1 : 0, fb = fluid[rb.f] ? 1 : 0; if (fa !== fb) return fb - fa; }
      const d = sc.get(b)! - sc.get(a)!; if (d) return d;
      const ta = isTravel(ra.c) ? 1 : 0, tb = isTravel(rb.c) ? 1 : 0; if (ta !== tb) return tb - ta;
      return ra.f < rb.f ? -1 : ra.f > rb.f ? 1 : 0;
    });
    return { list, used: [...new Set(used)], parts: us.length, matchAll };
  }

  return { run, isTravel };
}
