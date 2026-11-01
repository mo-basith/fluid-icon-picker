'use client';

import { useEffect } from 'react';
import { SIZES, STROKE } from '@/lib/constants';
import type { Cat, Els, Role, Row } from '@/lib/types';
import { IconPaths } from './IconSvg';
import { Ui } from './Ui';

function SizeCells({ els }: { els: Els }) {
  const cell = (s: number, wide?: boolean) => {
    const svg = <svg width={s} height={s} viewBox="0 0 24 24" aria-hidden="true"><IconPaths els={els} box={s} /></svg>;
    return wide ? (
      <div className="cell wide" key={s}>
        <div className="ib">{svg}</div>
        <div><div className="l">{s} px</div><div className="m">Stroke {STROKE[s].toFixed(1)} · extra</div></div>
      </div>
    ) : (
      <div className="cell" key={s}>
        <div className="ib">{svg}</div>
        <div><div className="l">{s} px</div><div className="m">Stroke {STROKE[s].toFixed(1)}</div></div>
      </div>
    );
  };
  return (
    <>
      <div className="g3">{[24, 20, 16].map(s => cell(s))}</div>
      <div className="g2">{[32, 12].map(s => cell(s, true))}</div>
    </>
  );
}

function DlMenu({ onDownload }: { onDownload: (kind: 'svg' | 'png' | 'zip', size: number) => void }) {
  return (
    <div className="menu" role="menu" aria-label="Download">
      <div className="cols">
        <div className="col">
          <div className="caps">SVG · any colour</div>
          {SIZES.map(s => (
            <button key={s} role="menuitem" className="mi" data-dl="svg" data-s={s} onClick={() => onDownload('svg', s)}>
              <span>{s} px</span><span className="m">{STROKE[s].toFixed(1)}</span>
            </button>
          ))}
        </div>
        <div className="col">
          <div className="caps">PNG · neutral950, 2×</div>
          {SIZES.map(s => (
            <button key={s} role="menuitem" className="mi" data-dl="png" data-s={s} onClick={() => onDownload('png', s)}>
              <span>{s} px</span><span className="m">{s * 2} × {s * 2}</span>
            </button>
          ))}
        </div>
      </div>
      <div className="sep" />
      <button role="menuitem" className="mi all" data-dl="zip" onClick={() => onDownload('zip', 0)}>
        <Ui n="download" />All 10 files as a zip
      </button>
    </div>
  );
}

interface Props {
  row: Row;
  cat: Cat;
  role: Role;
  fluidName: string | undefined;
  els: Els | null;
  ensure: (k: number) => void;
  onWhite: boolean;
  copied: boolean;
  menu: boolean;
  inTray: boolean;
  nameOf: string;
  onUnpick: () => void;
  onWhiteToggle: () => void;
  onCopy: () => void;
  onMenu: () => void;
  onDownload: (kind: 'svg' | 'png' | 'zip', size: number) => void;
  onTrayToggle: () => void;
}

export default function SideCard(p: Props) {
  const { row: r, role, els, fluidName: fl } = p;
  const adm = role === 'admin';
  useEffect(() => { if (!els) p.ensure(r.k); }, [els, r.k, p]);
  if (!els) return <div className="loading"><span className="spin" />Loading…</div>;

  const note = p.onWhite ? 'On white in neutral950, as Figma gets them.' + (r.x ? ' Solid parts stay filled.' : '')
    : adm ? 'Fluid Icons in Figma has 24, 20 and 16. 32 and 12 are for downloads.' : '24, 20 and 16 are Fluid’s sizes. 32 and 12 are extra.';

  return (
    <>
      <div className="sec">
        <div className="head">
          <div style={{ display: 'flex', flexDirection: 'column', gap: 4, minWidth: 0 }}>
            <div className="t">{r.n}</div>
            <div className="c">{p.cat.name}</div>
          </div>
          <button className="x" data-act="unpick" aria-label="Close" onClick={p.onUnpick}><Ui n="x" s={20} /></button>
        </div>
        {adm || r.x ? (
          <div className="tags">
            {adm ? (fl
              ? <div className="tag fl"><Ui n="check" s={14} />In Fluid Icons as {fl}</div>
              : <div className="tag">Not in Fluid Icons yet</div>) : null}
            {r.x ? <div className="tag am"><Ui n="info" s={14} />Has filled parts</div> : null}
          </div>
        ) : null}
      </div>
      <div className={'sec' + (p.onWhite ? ' white' : '')}>
        <div className="sech">
          <div className="caps">Sizes</div>
          <button className="sw" role="switch" aria-checked={p.onWhite} data-act="white" onClick={p.onWhiteToggle}>
            On white<span className="tr"><span className="kn" /></span>
          </button>
        </div>
        <SizeCells els={els} />
        <div className="hint">{note}</div>
      </div>
      <div className="acts2">
        {adm ? (
          <button className={'main-btn' + (p.copied ? ' done' : '')} data-act="copy" onClick={p.onCopy}>
            {p.copied ? <><Ui n="check" />Copied</> : 'Copy name'}
          </button>
        ) : (
          <button className="main-btn" data-act="dlsvg" onClick={() => p.onDownload('svg', 24)}>
            <Ui n="download" />Download SVG · 24
          </button>
        )}
        <div className="g2">
          <div className="dlwrap">
            <button className="btn" style={{ width: '100%' }} data-act="menu" aria-haspopup="menu" aria-expanded={p.menu} onClick={p.onMenu}>
              {adm ? <><Ui n="download" />Download</> : 'More formats'}<Ui n="chev" />
            </button>
            {p.menu ? <DlMenu onDownload={p.onDownload} /> : null}
          </div>
          <button className="btn" data-act="traytoggle" onClick={p.onTrayToggle}>
            {p.inTray ? <><Ui n="minus" />Remove from tray</> : <><Ui n="plus" />Add to tray</>}
          </button>
        </div>
        {adm ? null : <button className="quiet" data-act="copy" onClick={p.onCopy}>Copy name to request it for Fluid Icons</button>}
      </div>
      <div className="fid">{p.nameOf} · {r.x ? 'has filled parts' : 'strokes only'} · 24 box</div>
    </>
  );
}

