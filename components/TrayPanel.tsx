'use client';

import { useEffect } from 'react';
import { SIZES, andList } from '@/lib/constants';
import type { Cat, Els, Row } from '@/lib/types';
import { IconSvg } from './IconSvg';
import { Ui } from './Ui';

interface Props {
  stems: string[];
  byStem: Map<string, Row>;
  cats: Cat[];
  fmt: { svg?: boolean; png?: boolean };
  zs: Record<number, boolean>;
  zipping: boolean;
  els: (r: Row) => Els | null;
  ensure: (k: number) => void;
  onClose: () => void;
  onGoto: (stem: string) => void;
  onRemove: (stem: string) => void;
  onFmt: (f: 'svg' | 'png') => void;
  onSize: (s: number) => void;
  onZip: () => void;
  onCopyNames: () => void;
  onClear: () => void;
}

export function zipPlan(n: number, fmt: Props['fmt'], zs: Props['zs']) {
  const fm = (['svg', 'png'] as const).filter(f => fmt[f]);
  const sizes = SIZES.filter(s => zs[s]);
  return { fm, zs: sizes, files: n * fm.length * sizes.length };
}

export default function TrayPanel(p: Props) {
  const n = p.stems.length;
  const { fm, zs, files } = zipPlan(n, p.fmt, p.zs);

  useEffect(() => {
    for (const f of p.stems) { const r = p.byStem.get(f); if (r && !p.els(r)) p.ensure(r.k); }
  }, [p]);

  let summary: string;
  if (!n) summary = 'Your tray is empty. Add icons with + Add to tray.';
  else if (!fm.length || !zs.length) summary = 'Pick at least one format and size.';
  else summary = `One zip with ${files} file${files === 1 ? '' : 's'}: ${n} icon${n === 1 ? '' : 's'}, ${andList(fm.map(f => f.toUpperCase()))}, at ${andList(zs.map(String))}. Copy all names to build them in Fluid Icons from the Figma chat.`;
  const off = !n || !files || p.zipping;

  return (
    <>
      <div className="head">
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
          <div className="t">Tray{n ? ' · ' + n + ' icon' + (n === 1 ? '' : 's') : ''}</div>
          <div className="c">Download them together as one zip.</div>
        </div>
        <button className="x" data-act="closetray" aria-label="Close tray" onClick={p.onClose}><Ui n="x" s={20} /></button>
      </div>
      {n ? (
        <div className="trows">
          {p.stems.map(f => {
            const r = p.byStem.get(f);
            if (!r) return null;
            return (
              <div className="trow" key={f}>
                <div className="ib"><IconSvg els={p.els(r)} size={20} /></div>
                <button className="tx" data-goto={f} title={`Show ${f}`} onClick={() => p.onGoto(f)}>
                  <span className="a">{r.f}</span><span className="b">{p.cats[r.c].name}</span>
                </button>
                <button className="rm" data-rm={f} aria-label={`Remove ${r.f}`} onClick={() => p.onRemove(f)}><Ui n="x" /></button>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="trows"><div className="tempty">Your tray is empty. Add icons with + Add to tray.</div></div>
      )}
      <div className="opts">
        <div className="opt">
          <div className="k">Formats</div>
          <div className="pills">
            {(['svg', 'png'] as const).map(f => (
              <button key={f} className="pill" data-fmt={f} aria-pressed={!!p.fmt[f]} onClick={() => p.onFmt(f)}>{f.toUpperCase()}</button>
            ))}
          </div>
        </div>
        <div className="opt">
          <div className="k">Sizes</div>
          <div className="pills">
            {SIZES.map(s => (
              <button key={s} className="pill" data-zs={s} aria-pressed={!!p.zs[s]} onClick={() => p.onSize(s)}>{s}</button>
            ))}
          </div>
        </div>
      </div>
      <div className="grow" />
      <div className="acts2">
        <button className="main-btn" data-act="zipall" disabled={off} onClick={p.onZip}>
          {p.zipping ? <><span className="spin" />Making the zip…</> : <><Ui n="download" />Download all{n ? ' ' + n : ''}</>}
        </button>
        <div className="g2">
          <button className="btn" data-act="copynames" disabled={!n} onClick={p.onCopyNames}>Copy all names</button>
          <button className="btn" data-act="cleartray" disabled={!n} onClick={p.onClear}>Clear tray</button>
        </div>
        <div className="hint">{n && files ? summary : (!n ? 'Download all and Copy all names are off until the tray has icons.' : summary)}</div>
      </div>
    </>
  );
}
