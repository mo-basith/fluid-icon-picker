'use client';

import { useCallback, useEffect, useImperativeHandle, useLayoutEffect, useRef, useState } from 'react';
import type { Els, Role, Row } from '@/lib/types';
import { IconSvg } from './IconSvg';
import { Ui } from './Ui';

// Look A: a tile is 72 high with 12 between tiles; at 74 wide, 7 fit at 1440 (a 590 px grid: 7 x 74 + 6 x 12)
const TILEH = 72, GAP = 12, ROWH = TILEH + GAP, TILEW = 74;
const HOLD_MS = 450;       // a touch held this long shows the name
const HOLD_SHOWN_MS = 1800; // and it stays this long after the finger lifts

export interface GridApi { scrollToKb(kb: number): void; cols(): number }

interface Props {
  api: React.Ref<GridApi>;
  rows: Row[];
  list: number[];
  ready: boolean;
  hidden: boolean;
  size: number;
  role: Role;
  fluid: Record<string, string>;
  inTray: Set<string>;
  picked: number | null;
  kb: number;
  els: (r: Row) => Els | null;
  ensure: (k: number) => void;
  onPick: (i: number) => void;
}

/** The tile grid. Only the rows near the viewport are in the DOM, so 15,000 icons stay cheap. */
export default function Grid({ api, rows, list, ready, hidden, size, role, fluid, inTray, picked, kb, els, ensure, onPick }: Props) {
  const gw = useRef<HTMLDivElement>(null);
  const [cols, setCols] = useState(7);
  const [top, setTop] = useState(0);
  const [height, setHeight] = useState(600);
  const [tip, setTip] = useState<{ name: string; x: number; y: number } | null>(null);
  const tipEl = useRef<HTMLDivElement>(null);
  const hold = useRef<{ timer?: ReturnType<typeof setTimeout>; hide?: ReturnType<typeof setTimeout>; fired: boolean }>({ fired: false });
  const colsRef = useRef(cols);
  colsRef.current = cols;

  const measure = useCallback(() => {
    const el = gw.current;
    if (!el || !el.clientWidth) return; // hidden (empty state): keep what we had
    setCols(Math.max(3, Math.floor((el.clientWidth - 16 + GAP) / (TILEW + GAP))));
    setHeight(el.clientHeight || 600);
  }, []);

  useLayoutEffect(() => {
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(gw.current!);
    return () => ro.disconnect();
  }, [measure]);

  // a new list (search, category, chip) starts at the top
  useEffect(() => {
    if (gw.current) gw.current.scrollTop = 0;
    setTop(0);
    setTip(null);
  }, [list]);

  // the name tooltip sits above its tile, kept inside the window
  useLayoutEffect(() => {
    const el = tipEl.current;
    if (!tip || !el) return;
    const w = el.offsetWidth;
    el.style.left = `${Math.max(8, Math.min(window.innerWidth - 8 - w, tip.x - w / 2))}px`;
  }, [tip]);
  const showTip = (btn: HTMLElement) => {
    const r = btn.getBoundingClientRect();
    setTip({ name: btn.getAttribute('aria-label') ?? '', x: r.left + r.width / 2, y: r.top });
  };
  const holdOff = (keepShown: boolean) => {
    const h = hold.current;
    clearTimeout(h.timer);
    if (h.fired && keepShown) { clearTimeout(h.hide); h.hide = setTimeout(() => setTip(null), HOLD_SHOWN_MS); }
    else if (!keepShown) setTip(null);
  };
  useEffect(() => () => { clearTimeout(hold.current.timer); clearTimeout(hold.current.hide); }, []);

  const frame = useRef(0);
  const onScroll = () => {
    setTip(null);
    if (frame.current) return;
    frame.current = requestAnimationFrame(() => { frame.current = 0; setTop(gw.current?.scrollTop ?? 0); });
  };

  useImperativeHandle(api, () => ({
    cols: () => colsRef.current,
    scrollToKb(k: number) {
      const el = gw.current;
      if (!el || k < 0) return;
      const y = Math.floor(k / colsRef.current) * ROWH;
      if (y < el.scrollTop) el.scrollTop = y;
      else if (y + ROWH - GAP > el.scrollTop + el.clientHeight) el.scrollTop = y + ROWH - GAP - el.clientHeight;
    },
  }), []);

  const n = list.length, nRows = Math.ceil(n / cols);
  const r0 = Math.max(0, Math.floor(top / ROWH) - 2), r1 = Math.min(nRows, Math.ceil((top + height) / ROWH) + 2);

  // ask for the path chunks the visible tiles need
  useEffect(() => {
    if (!ready) return;
    const seen = new Set<number>();
    for (let p = r0 * cols; p < Math.min(n, r1 * cols); p++) {
      const k = rows[list[p]].k;
      if (!seen.has(k)) { seen.add(k); ensure(k); }
    }
  }, [ready, rows, list, cols, r0, r1, n, ensure]);

  const adm = role === 'admin';
  const tiles = [];
  if (ready) {
    for (let r = r0; r < r1; r++) {
      const cells = [];
      for (let c = 0; c < cols; c++) {
        const p = r * cols + c;
        if (p >= n) break;
        const i = list[p], row = rows[i];
        const on = picked === i, isKb = kb === p, tr = inTray.has(row.f);
        const fl = adm && fluid[row.f] && !tr;
        cells.push(
          <button key={row.f} className={`tile${on || tr ? ' on' : ''}${isKb && !on ? ' kb' : ''}`} data-p={p} aria-label={row.f}
            aria-pressed={tr ? 'true' : undefined}
            onClick={() => { if (hold.current.fired) { hold.current.fired = false; return; } onPick(i); }}>
            {fl ? <span className="dot fd" aria-label="In Fluid Icons" /> : null}
            {tr ? <span className="tk" aria-label="In tray"><Ui n="check" s={14} /></span> : null}
            <span className="ib"><IconSvg els={els(row)} size={size} /></span>
          </button>,
        );
      }
      tiles.push(
        <div key={r} className="row" style={{ top: r * ROWH, gridTemplateColumns: `repeat(${cols},minmax(0,1fr))` }}>{cells}</div>,
      );
    }
  }

  return (
    <div className="gridwrap" id="gw" tabIndex={-1} ref={gw} hidden={hidden} onScroll={onScroll}>
      <div className="spacer" id="spacer" style={{ height: ready ? Math.max(0, nRows * ROWH - GAP) : 'auto' }}
        onPointerOver={e => { if (e.pointerType === 'mouse') { const b = (e.target as HTMLElement).closest<HTMLElement>('.tile'); if (b) showTip(b); } }}
        onPointerOut={e => { if (e.pointerType === 'mouse' && (e.target as HTMLElement).closest('.tile')) setTip(null); }}
        onPointerDown={e => {
          if (e.pointerType === 'mouse') return;
          const b = (e.target as HTMLElement).closest<HTMLElement>('.tile');
          const h = hold.current;
          clearTimeout(h.timer); clearTimeout(h.hide); h.fired = false;
          if (b) h.timer = setTimeout(() => { h.fired = true; showTip(b); }, HOLD_MS);
        }}
        onPointerUp={e => { if (e.pointerType !== 'mouse') holdOff(true); }}
        onPointerCancel={e => { if (e.pointerType !== 'mouse') { hold.current.fired = false; holdOff(false); } }}
        onContextMenu={e => { if (hold.current.fired) e.preventDefault(); }}>
        {ready ? tiles : <div className="loading"><span className="spin" />Loading icons…</div>}
      </div>
      {tip ? <div className="tip" role="tooltip" ref={tipEl} style={{ left: tip.x, top: tip.y - 6 }}>{tip.name}</div> : null}
    </div>
  );
}
