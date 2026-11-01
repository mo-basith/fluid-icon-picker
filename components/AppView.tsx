'use client';

import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { SIZES, STROKE, fmtN } from '@/lib/constants';
import { Unauthorized, copyText, getJson, store } from '@/lib/client';
import { fileSvg, pngOf, save, zip } from '@/lib/files';
import { createSearch, type SynonymGroups } from '@/lib/search';
import type { Cat, Chunk, Els, Role, Row } from '@/lib/types';
import Grid, { type GridApi } from './Grid';
import SideCard from './SideCard';
import TrayPanel, { zipPlan } from './TrayPanel';
import { Logo, Ui } from './Ui';

type Fmt = { svg?: boolean; png?: boolean };
type Zs = Record<number, boolean>;
const DEFAULT_FMT: Fmt = { svg: true, png: true };
const DEFAULT_ZS: Zs = { 24: true, 20: true, 16: true, 32: false, 12: false };

declare global {
  interface Window { __pickerReady?: boolean; __pickerSearch?: (q: string) => number; __pickerTop?: (q: string, n?: number) => string[] }
}

/** Path chunks, fetched on demand and kept. `version` changes when one arrives, so tiles redraw. */
function useChunks(onUnauthorized: () => void) {
  const cache = useRef(new Map<number, Chunk>());
  const wait = useRef(new Map<number, Promise<Chunk>>());
  const [, setVersion] = useState(0);
  const ensure = useCallback((k: number): Promise<Chunk> => {
    const have = cache.current.get(k);
    if (have) return Promise.resolve(have);
    let p = wait.current.get(k);
    if (!p) {
      p = getJson<Chunk>(`/api/p/${k}`).then(j => {
        cache.current.set(k, j);
        wait.current.delete(k);
        setVersion(v => v + 1);
        return j;
      }).catch(e => {
        wait.current.delete(k);
        if (e instanceof Unauthorized) onUnauthorized();
        throw e;
      });
      wait.current.set(k, p);
    }
    return p;
  }, [onUnauthorized]);
  const els = useCallback((r: Row): Els | null => cache.current.get(r.k)?.[r.f] ?? null, []);
  return { ensure, els };
}

export default function AppView({ role, onLocked }: { role: Role; onLocked: () => void }) {
  const [rows, setRows] = useState<Row[]>([]);
  const [cats, setCats] = useState<Cat[]>([]);
  const [fluid, setFluid] = useState<Record<string, string>>({});
  const [synonyms, setSynonyms] = useState<SynonymGroups>([]);
  const [ready, setReady] = useState(false);
  const [loaded, setLoaded] = useState(false); // saved prefs and tray read from this browser

  const [cat, setCatState] = useState(-1);
  const [qInput, setQInput] = useState('');
  const [q, setQ] = useState('');
  const [size, setSize] = useState(24);
  const [chipCat, setChipCat] = useState(-1);
  const [chipsOpen, setChipsOpen] = useState(false);
  const [picked, setPicked] = useState<number | null>(null);
  const [kb, setKbState] = useState(-1);
  const [tray, setTray] = useState<string[]>([]);
  const [trayOpen, setTrayOpen] = useState(false);
  const [onWhite, setOnWhite] = useState(false);
  const [fmt, setFmt] = useState<Fmt>(DEFAULT_FMT);
  const [zs, setZs] = useState<Zs>(DEFAULT_ZS);
  const [menu, setMenu] = useState(false);
  const [copied, setCopied] = useState(false);
  const [zipping, setZipping] = useState(false);
  const [mobile, setMobile] = useState(false);
  const [toastState, setToastState] = useState<{ msg: React.ReactNode; bad: boolean } | null>(null);

  const gridApi = useRef<GridApi>(null);
  const qRef = useRef<HTMLInputElement>(null);
  const kbRef = useRef(-1);
  const setKb = (v: number) => { kbRef.current = v; setKbState(v); };

  const { ensure, els } = useChunks(onLocked);
  const ensureQuiet = useCallback((k: number) => { ensure(k).catch(() => {}); }, [ensure]);

  /* ---------- load ---------- */
  useEffect(() => {
    store.del('auth'); // the old browser-side login kept a key here
    const prefs = store.get('prefs') || {};
    if ((SIZES as readonly number[]).includes(prefs.size)) setSize(prefs.size);
    setOnWhite(!!prefs.onWhite);
    setFmt(prefs.fmt || DEFAULT_FMT);
    setZs(prefs.zs || DEFAULT_ZS);
    const t = store.get('tray');
    setTray(Array.isArray(t) ? t : []);
    setLoaded(true);
  }, []);
  useEffect(() => { if (loaded) store.set('prefs', { size, onWhite, fmt, zs }); }, [loaded, size, onWhite, fmt, zs]);
  useEffect(() => { if (loaded) store.set('tray', tray); }, [loaded, tray]);

  useEffect(() => {
    let dead = false;
    (async () => {
      try {
        const [r, c, f, syn] = await Promise.all([
          getJson<Row[]>('/api/index'),
          getJson<Cat[]>('/api/cats'),
          role === 'admin' ? getJson<Record<string, string>>('/api/fluid') : Promise.resolve({}),
          getJson<{ groups: SynonymGroups }>('/api/synonyms'),
        ]);
        if (dead) return;
        setRows(r); setCats(c); setFluid(f); setSynonyms(syn.groups); setReady(true);
      } catch (e) {
        if (dead) return;
        if (e instanceof Unauthorized) onLocked();
        else setToastState({ msg: 'Couldn’t load the icons. Reload and try again.', bad: true });
      }
    })();
    return () => { dead = true; };
  }, [role, onLocked]);

  const byStem = useMemo(() => new Map(rows.map((r, i) => [r.f, i])), [rows]);
  const rowOf = useCallback((f: string) => { const i = byStem.get(f); return i === undefined ? undefined : rows[i]; }, [byStem, rows]);
  const byStemRow = useMemo(() => new Map(rows.map(r => [r.f, r])), [rows]);
  const order = useMemo(() => cats.map((_, i) => i).sort((a, b) => cats[a].name.localeCompare(cats[b].name)), [cats]);
  const browseAll = useMemo(() => {
    const rank = new Map(order.map((c, i) => [c, i]));
    return rows.map((_, i) => i).sort((a, b) => (rank.get(rows[a].c)! - rank.get(rows[b].c)!) || (rows[a].f < rows[b].f ? -1 : 1));
  }, [rows, order]);
  const search = useMemo(() => (ready ? createSearch(rows, cats, synonyms) : null), [ready, rows, cats, synonyms]);

  // saved tray entries that no longer exist are dropped once the data is here
  useEffect(() => {
    if (ready && loaded) setTray(t => (t.every(f => byStem.has(f)) ? t : t.filter(f => byStem.has(f))));
  }, [ready, loaded, byStem]);

  /* ---------- the list on screen ---------- */
  const qq = q.trim();
  const view = useMemo(() => {
    if (!ready || !search) return { list: [] as number[], full: [] as number[], used: [] as string[], chip: -1, parts: 0, matchAll: 0 };
    if (!qq) return { list: cat === -1 ? browseAll : browseAll.filter(i => rows[i].c === cat), full: [], used: [], chip: -1, parts: 0, matchAll: 0 };
    const { list: full, used, parts, matchAll } = search.run(qq, cat, role, fluid);
    let chip = chipCat;
    if (cat === -1 && chip >= 0 && !full.some(i => rows[i].c === chip)) chip = -1;
    return { list: chip >= 0 ? full.filter(i => rows[i].c === chip) : full, full, used, chip, parts, matchAll };
  }, [ready, search, qq, cat, chipCat, role, fluid, browseAll, rows]);
  const list = view.list;

  // a new list puts the keyboard cursor on its first icon (while searching)
  useEffect(() => { setKb(qq && list.length ? 0 : -1); }, [list, qq]);

  /* ---------- test hooks, as in the old page ---------- */
  useEffect(() => {
    if (!ready || !search) return;
    window.__pickerSearch = w => search.run(w, -1, role, fluid).list.length;
    window.__pickerTop = (w, n = 12) => search.run(w, -1, role, fluid).list.slice(0, n).map(i => rows[i].f);
    window.__pickerReady = true;
  }, [ready, search, rows, role, fluid]);

  useEffect(() => { if (ready && window.innerWidth >= 960) qRef.current?.focus({ preventScroll: true }); }, [ready]);

  /* ---------- small helpers ---------- */
  const toastTimer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const toast = useCallback((msg: React.ReactNode, bad = false) => {
    setToastState({ msg, bad });
    clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToastState(null), 2400);
  }, []);
  const nameOf = (r: Row) => cats[r.c].slug + '/' + r.f;

  useEffect(() => {
    const on = () => setMobile(window.innerWidth < 960);
    on();
    window.addEventListener('resize', on);
    return () => window.removeEventListener('resize', on);
  }, []);

  /* ---------- actions ---------- */
  const pick = (i: number) => {
    setPicked(i); setTrayOpen(false); setMenu(false); setCopied(false);
    const p = list.indexOf(i);
    if (p >= 0) setKb(p);
  };
  const setCat = (c: number) => { setCatState(c); setChipCat(-1); setChipsOpen(false); };
  const toggleTray = (f: string) => setTray(t => (t.includes(f) ? t.filter(x => x !== f) : [...t, f]));
  const clearSearch = (focus: boolean) => {
    setQInput(''); setQ('');
    if (focus) qRef.current?.focus();
  };

  const copiedTimer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const pickedRef = useRef<number | null>(null);
  pickedRef.current = picked;
  const copyName = async (i: number) => {
    const name = nameOf(rows[i]);
    if (await copyText(name)) {
      toast(<>Copied <span className="nm">{name}</span></>);
      if (pickedRef.current === i) {
        setCopied(true);
        clearTimeout(copiedTimer.current);
        copiedTimer.current = setTimeout(() => setCopied(false), 1800);
      }
    } else toast('Couldn’t copy here. The name is ' + name, true);
  };

  // every tray icon's category/file-name, one per line, in tray order
  const copyTrayNames = async () => {
    const names = tray.map(f => byStem.get(f)).filter((i): i is number => i !== undefined).map(i => nameOf(rows[i]));
    if (!names.length) return;
    if (await copyText(names.join('\n'))) toast(`Copied ${names.length} name${names.length === 1 ? '' : 's'}`);
    else toast('Couldn’t copy here.', true);
  };

  async function filesFor(r: Row, fm: string[], sizes: readonly number[], folder: boolean) {
    const paths = (await ensure(r.k))[r.f], out: { name: string; data: Uint8Array }[] = [];
    const te = new TextEncoder();
    for (const s of sizes) {
      if (fm.includes('svg')) out.push({ name: (folder ? `svg/${s}/` : '') + `${r.f}-${s}.svg`, data: te.encode(fileSvg(paths, s)) });
      if (fm.includes('png')) out.push({ name: (folder ? `png/${s}/` : '') + `${r.f}-${s}@2x.png`, data: await pngOf(paths, s) });
    }
    return out;
  }
  async function downloadOne(kind: 'svg' | 'png' | 'zip', s: number) {
    if (picked == null) return;
    const r = rows[picked];
    setMenu(false);
    try {
      const paths = (await ensure(r.k))[r.f];
      if (kind === 'svg') return save(`${r.f}-${s}.svg`, fileSvg(paths, s));
      if (kind === 'png') return save(`${r.f}-${s}@2x.png`, await pngOf(paths, s));
      const files = await filesFor(r, ['svg', 'png'], SIZES, false);
      save(`${r.f}.zip`, zip(files.map(f => ({ name: (f.name.endsWith('.svg') ? 'svg/' : 'png/') + f.name, data: f.data }))));
    } catch { toast('Couldn’t make that file.', true); }
  }
  async function downloadTray() {
    const plan = zipPlan(tray.length, fmt, zs);
    if (!tray.length || !plan.fm.length || !plan.zs.length) return;
    setZipping(true);
    try {
      let files: { name: string; data: Uint8Array }[] = [];
      for (const f of tray) { const r = rowOf(f); if (r) files = files.concat(await filesFor(r, plan.fm, plan.zs, true)); }
      save(`fluid-icons-${tray.length}.zip`, zip(files));
    } catch { toast('Couldn’t make the zip.', true); }
    setZipping(false);
  }

  async function lockAgain() {
    try { await fetch('/api/logout', { method: 'POST', credentials: 'same-origin' }); } catch { /* reload shows the lock either way */ }
    location.reload();
  }

  /* ---------- keys and outside clicks ---------- */
  const latest = useRef({ menu, picked, list, trayOpen, q, kb, ready });
  useLayoutEffect(() => { latest.current = { menu, picked, list, trayOpen, q, kb, ready }; });
  const actions = useRef({ pick, copyName, clearSearch });
  useLayoutEffect(() => { actions.current = { pick, copyName, clearSearch }; });

  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      const target = e.target as Element;
      const t = target.closest('button, [data-act]') as HTMLElement | null;
      const { menu: open } = latest.current;
      if (!t) { if (open && !target.closest('.menu')) setMenu(false); return; }
      if (open && !t.closest('.menu') && t.dataset.act !== 'menu') setMenu(false);
    };
    const onKey = (e: KeyboardEvent) => {
      const L = latest.current;
      const target = e.target as HTMLElement;
      const inQ = target === qRef.current, typing = inQ || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName);
      if (e.key === 'Escape') {
        if (L.menu) { setMenu(false); return; }
        if (inQ && L.q) { actions.current.clearSearch(false); return; }
        if (L.trayOpen) { setTrayOpen(false); return; }
        if (L.picked != null) { setPicked(null); return; }
        if (inQ) qRef.current?.blur();
        return;
      }
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key === '/' && !typing) { e.preventDefault(); qRef.current?.focus(); qRef.current?.select(); return; }
      const n = L.list.length;
      const cols = gridApi.current?.cols() ?? 7;
      const mv = ({ ArrowRight: 1, ArrowLeft: -1, ArrowDown: cols, ArrowUp: -cols } as Record<string, number>)[e.key];
      if (mv !== undefined && n && (!typing || (inQ && (e.key === 'ArrowDown' || e.key === 'ArrowUp')))) {
        if (L.menu) return;
        e.preventDefault();
        if (inQ) { qRef.current?.blur(); document.getElementById('gw')?.focus({ preventScroll: true }); }
        const cur = kbRef.current;
        const next = cur < 0 ? 0 : Math.max(0, Math.min(n - 1, cur + mv));
        setKb(next);
        gridApi.current?.scrollToKb(next);
        return;
      }
      if (e.key === 'Enter' && n && (inQ || (!typing && document.activeElement && !document.activeElement.closest('button')))) {
        e.preventDefault();
        const k = kbRef.current;
        actions.current.pick(L.list[k < 0 ? 0 : k]);
        return;
      }
      if ((e.key === 'c' || e.key === 'C') && !typing) {
        const k = kbRef.current;
        if (L.picked != null) actions.current.copyName(L.picked);
        else if (k >= 0 && n) actions.current.copyName(L.list[k]);
      }
    };
    document.addEventListener('click', onClick);
    document.addEventListener('keydown', onKey);
    return () => { document.removeEventListener('click', onClick); document.removeEventListener('keydown', onKey); };
  }, []);

  // the download menu takes focus when it opens
  useEffect(() => { if (menu) (document.querySelector('.menu .mi') as HTMLElement | null)?.focus(); }, [menu]);

  // the search box waits a beat after typing
  const typed = useRef<ReturnType<typeof setTimeout>>(undefined);
  const onType = (v: string) => {
    setQInput(v);
    clearTimeout(typed.current);
    typed.current = setTimeout(() => { setQ(v); setChipCat(-1); setChipsOpen(false); }, 60);
  };

  /* ---------- pieces ---------- */
  const adm = role === 'admin';
  const inTraySet = useMemo(() => new Set(tray), [tray]);
  const pickedRow = picked != null ? rows[picked] : null;
  const isTravel = (c: number) => !!search && search.isTravel(c);

  const meta = (() => {
    const legend = adm ? <span className="legend"><span className="dot" />In Fluid Icons</span> : null;
    if (!qq) {
      const name = cat === -1 ? 'All icons' : cats[cat]?.name ?? '';
      return { line: ready ? <><span>{name} · {fmtN(list.length)} icons</span>{legend}</> : null, chips: null as React.ReactNode };
    }
    const full = view.full;
    if (!full.length) return { line: null, chips: null };
    // one quiet line: the count, then at most three alias words and how many more there were
    const shown = view.used.slice(0, 3), more = view.used.length - shown.length;
    const either = view.parts > 1 && view.matchAll === 0;
    const count = <b>{fmtN(full.length)} icon{full.length === 1 ? '' : 's'}</b>;
    const line = either ? (
      <span className="cl">{count}<span>· No icon has {view.parts === 2 ? 'both' : `all ${view.parts}`} words · showing {view.parts === 2 ? 'either' : 'any'}</span></span>
    ) : (
      <span className="cl">{count}{shown.length ? <span>· also {shown.join(', ')}{more > 0 ? ` +${more}` : ''}</span> : null}</span>
    );
    if (cat >= 0) return { line, chips: null };
    const by = new Map<number, number>();
    full.forEach(i => by.set(rows[i].c, (by.get(rows[i].c) || 0) + 1));
    const groups = [...by.entries()].sort((a, b) => b[1] - a[1] || (Number(isTravel(b[0])) - Number(isTravel(a[0]))));
    if (groups.length < 2) return { line, chips: null };
    const show = chipsOpen ? groups : groups.slice(0, 3);
    const chips = (
      <>
        <button className={'chip' + (view.chip < 0 ? ' on' : '')} data-chip="-1" aria-pressed={view.chip < 0} onClick={() => setChipCat(-1)}>All<span className="n">{fmtN(full.length)}</span></button>
        {show.map(([c, n]) => (
          <button key={c} className={'chip' + (view.chip === c ? ' on' : '')} data-chip={c} aria-pressed={view.chip === c} onClick={() => setChipCat(c)}>{cats[c].name}<span className="n">{n}</span></button>
        ))}
        {!chipsOpen && groups.length > 3 ? <button className="chip" data-act="morechips" onClick={() => setChipsOpen(true)}>{groups.length - 3} more</button> : null}
        {chipsOpen && groups.length > 3 ? <button className="chip" data-act="lesschips" onClick={() => setChipsOpen(false)}>Fewer</button> : null}
      </>
    );
    return { line, chips };
  })();

  const none = ready && !!qq && !list.length;
  const sideOpen = trayOpen || picked != null;

  return (
    <>
      <div id="appView" className="app">
        <header>
          <div className="brand">
            <Logo width={39} height={28} style={{ flex: 'none' }} />
            <div style={{ display: 'flex', flexDirection: 'column', gap: 2, minWidth: 0 }}>
              <div className="t">Icon picker</div>
              <div className="s" id="countLine">Myicons v1.35{ready ? ` · ${fmtN(rows.length)} icons` : ''}</div>
            </div>
          </div>
          <div className="hright">
            <div className="keys" aria-hidden="true"><span><kbd>/</kbd>Search</span><span><kbd>↵</kbd>Pick</span><span><kbd>C</kbd>Copy name</span></div>
            <button className="role" id="roleBtn" title="Lock the picker on this computer" onClick={lockAgain}>
              {adm ? <><Ui n="shield" />Admin</> : <><Ui n="users" />Team</>}
            </button>
            <button className={'traybtn' + (tray.length ? ' has' : '')} id="trayBtn" aria-pressed={trayOpen}
              onClick={() => { setTrayOpen(o => !o); setMenu(false); }}>
              Tray{tray.length ? <span className="count">{tray.length}</span> : null}
            </button>
          </div>
        </header>
        <div className="body">
          <nav aria-label="Categories">
            <button className={'cat' + (cat === -1 ? ' on' : '')} data-cat="-1" id="allCat" onClick={() => setCat(-1)}>
              <span>All icons</span><span className="n" id="allCount">{ready ? fmtN(rows.length) : ''}</span>
            </button>
            <div className="div" />
            <div className="caps" id="catCaps">{ready ? 'Categories · ' + cats.length : 'Categories'}</div>
            <div className="navlist" id="navList">
              {order.map(i => (
                <button key={i} className={'cat' + (cat === i ? ' on' : '')} data-cat={i} onClick={() => setCat(i)}>
                  <span>{cats[i].name}</span><span className="n">{fmtN(cats[i].count)}</span>
                </button>
              ))}
            </div>
          </nav>
          <main>
            <div className="bar">
              <label className="search">
                <span id="sIcon"><Ui n="search" /></span>
                <input id="q" ref={qRef} type="search" aria-label="Search icons" placeholder="Search by name or what it shows"
                  autoComplete="off" spellCheck={false} value={qInput} onChange={e => onType(e.target.value)} />
                <button type="button" className="clearq" id="clearQ" aria-label="Clear search" hidden={!qq} onClick={() => clearSearch(true)}><Ui n="x" /></button>
              </label>
              <select className="catsel" id="catSel" aria-label="Category" value={String(cat)} onChange={e => setCat(+e.target.value)}>
                <option value="-1">All icons</option>
                {order.map(i => <option key={i} value={i}>{cats[i].name}</option>)}
              </select>
              <div className="seg" role="group" aria-label="Preview size" id="seg">
                {SIZES.map(s => (
                  <button key={s} data-size={s} aria-pressed={size === s} title={`Preview at ${s} px, stroke ${STROKE[s]}`} onClick={() => setSize(s)}>{s}</button>
                ))}
              </div>
            </div>
            <div className="line" id="line">{meta.line}</div>
            <div className="chips" id="chips" role="group" aria-label="Narrow by category" hidden={!meta.chips}>{meta.chips}</div>
            <Grid api={gridApi} rows={rows} list={list} ready={ready} hidden={none} size={size} role={role} fluid={fluid}
              inTray={inTraySet} picked={picked} kb={kb} els={els} ensure={ensureQuiet} onPick={pick} />
            <div className="empty" id="empty" hidden={!none}>
              {none ? (
                <>
                  <div className="bubble"><Ui n="search" s={24} /></div>
                  <div className="h">No icons match “{qq}”{cat >= 0 ? ' in ' + cats[cat].name : ''}</div>
                  <div className="p">Try what the icon shows: plane, bag, seat.</div>
                  <div className="acts">
                    {cat >= 0 ? <button className="btn" data-act="searchall" onClick={() => setCat(-1)}>Search all icons</button> : null}
                    <button className="btn" data-act="clearq" onClick={() => clearSearch(true)}>Clear search</button>
                  </div>
                </>
              ) : null}
            </div>
          </main>
          <div className="scrim" id="scrim" hidden={!(mobile && sideOpen)}
            onClick={() => { setTrayOpen(false); setPicked(null); setMenu(false); }} />
          <aside id="side" aria-label={trayOpen ? 'Tray' : 'Picked icon'} className={trayOpen ? 'tray' : !pickedRow ? 'center' : ''}>
            {trayOpen ? (
              <TrayPanel stems={tray} byStem={byStemRow} cats={cats} fmt={fmt} zs={zs} zipping={zipping} els={els} ensure={ensureQuiet}
                onClose={() => setTrayOpen(false)}
                onGoto={f => { const i = byStem.get(f); if (i !== undefined) pick(i); }}
                onRemove={toggleTray}
                onFmt={f => setFmt(v => ({ ...v, [f]: !v[f] }))}
                onSize={s => setZs(v => ({ ...v, [s]: !v[s] }))}
                onZip={downloadTray}
                onCopyNames={copyTrayNames}
                onClear={() => setTray([])} />
            ) : !pickedRow ? (
              <>
                <div className="bubble"><Ui n="search" s={24} /></div>
                <div className="h">Pick an icon</div>
                <div className="p">See it at Fluid’s sizes, then copy its name or add it to the tray.</div>
              </>
            ) : (
              <SideCard row={pickedRow} cat={cats[pickedRow.c]} role={role} fluidName={fluid[pickedRow.f]} els={els(pickedRow)} ensure={ensureQuiet}
                onWhite={onWhite} copied={copied} menu={menu} inTray={tray.includes(pickedRow.f)} nameOf={nameOf(pickedRow)}
                onUnpick={() => { setPicked(null); setMenu(false); }}
                onWhiteToggle={() => setOnWhite(w => !w)}
                onCopy={() => copyName(picked!)}
                onMenu={() => setMenu(m => !m)}
                onDownload={downloadOne}
                onTrayToggle={() => toggleTray(pickedRow.f)} />
            )}
          </aside>
        </div>
      </div>
      <div className={'toast' + (toastState?.bad ? ' bad' : '')} id="toast" role="status" aria-live="polite">
        {toastState ? <div><span className="ok"><Ui n={toastState.bad ? 'alert' : 'ok'} s={20} /></span>{toastState.msg}</div> : null}
      </div>
    </>
  );
}

