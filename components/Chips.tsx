'use client';

import { useLayoutEffect, useRef, useState } from 'react';
import { fmtN } from '@/lib/constants';

const GAP = 8;

/**
 * The category chips of a search: one line, as many chips as fit at the current width, then "N more" at the end of that
 * line. "N more" opens every chip (the row may wrap then); "Fewer" folds it back.
 * `widths` are the natural widths of: All, each group's chip, then the "N more" button for one and for two digits.
 * Returns the indexes of the groups to show. A picked chip that would be folded away is moved up to sit after All.
 */
export function plan(widths: number[], room: number, active: number): number[] {
  const n = widths.length - 3, all = widths[0], more = (hidden: number) => widths[1 + n + (hidden > 9 ? 1 : 0)];
  const pick = (order: number[]) => {
    const used = (k: number) => order.slice(0, k).reduce((s, i) => s + GAP + widths[1 + i], all);
    for (let k = order.length; k > 0; k--) {
      if (k === order.length ? used(k) <= room : used(k) + GAP + more(order.length - k) <= room) return order.slice(0, k);
    }
    return [];
  };
  const natural = Array.from({ length: n }, (_, i) => i);
  const shown = pick(natural);
  if (active < 0 || active >= n || shown.includes(active)) return shown;
  return pick([active, ...natural.filter(i => i !== active)]);
}

interface Props {
  groups: [number, number][];       // [category, icons] for each chip, in order
  names: string[];                  // category names by id
  total: number;                    // icons across all groups (the All chip)
  active: number;                   // the narrowed category, or -1
  open: boolean;
  onOpen: (open: boolean) => void;
  onPick: (cat: number) => void;
}

export default function Chips({ groups, names, total, active, open, onOpen, onPick }: Props) {
  const row = useRef<HTMLDivElement>(null);
  const probe = useRef<HTMLDivElement>(null);
  const [shown, setShown] = useState<number[]>([]);   // indexes into `groups`, when folded
  const at = groups.findIndex(([c]) => c === active);
  const key = groups.map(([c, n]) => c + ':' + n).join();   // the same chips, whatever array holds them

  // measure an invisible copy of every chip, so the real row never has to be laid out wide to find out what fits
  useLayoutEffect(() => {
    const r = row.current, p = probe.current;
    if (!r || !p || !groups.length) return;
    const measure = () => {
      if (!r.clientWidth) return;
      const next = plan([...p.children].map(e => (e as HTMLElement).offsetWidth), r.clientWidth, at);
      setShown(s => (s.length === next.length && s.every((v, i) => v === next[i]) ? s : next));
    };
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(r); ro.observe(p);
    return () => ro.disconnect();
  }, [key, at, open]); // eslint-disable-line react-hooks/exhaustive-deps

  const chip = ([c, n]: [number, number], hidden?: boolean) => (
    <button key={c} className={'chip' + (active === c ? ' on' : '')} data-chip={hidden ? undefined : c} aria-pressed={hidden ? undefined : active === c}
      tabIndex={hidden ? -1 : undefined} onClick={hidden ? undefined : () => onPick(c)}>{names[c]}<span className="n">{n}</span></button>
  );
  const list = open ? groups : shown.filter(i => i < groups.length).map(i => groups[i]);
  const hiddenN = groups.length - list.length;

  return (
    <>
      <div className={'chips' + (open ? ' open' : '')} id="chips" ref={row} role="group" aria-label="Narrow by category" hidden={groups.length < 2}>
        <button className={'chip' + (active < 0 ? ' on' : '')} data-chip="-1" aria-pressed={active < 0} onClick={() => onPick(-1)}>All<span className="n">{fmtN(total)}</span></button>
        {list.map(g => chip(g))}
        {!open && hiddenN > 0 ? <button className="chip" data-act="morechips" onClick={() => onOpen(true)}>{hiddenN} more</button> : null}
        {open ? <button className="chip" data-act="lesschips" onClick={() => onOpen(false)}>Fewer</button> : null}
      </div>
      <div className="chipprobe" aria-hidden="true">
        <div ref={probe}>
          <button className="chip" tabIndex={-1}>All<span className="n">{fmtN(total)}</span></button>
          {groups.map(g => chip(g, true))}
          <button className="chip" tabIndex={-1}>9 more</button>
          <button className="chip" tabIndex={-1}>99 more</button>
        </div>
      </div>
    </>
  );
}
