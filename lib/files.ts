import { PNG_INK, SW24 } from './constants';
import type { Els } from './types';

/** The paths of one icon as SVG markup, drawn in currentColor. Used for files; the screen uses <IconPaths>. */
export function svgBody(els: Els, sw: number): string {
  let o = '';
  for (const e of els) {
    const k = e[0], d = e.slice(1);
    if (k === 's') o += `<path d="${d}" fill="none" stroke="currentColor" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round"/>`;
    else if (k === 'f') o += `<path d="${d}" fill="currentColor"/>`;
    else o += `<path d="${d}" fill="currentColor" stroke="currentColor" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round"/>`;
  }
  return o;
}

export function fileSvg(els: Els, size: number, color?: string, strokeAt?: number): string {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none">` +
    svgBody(els, SW24(strokeAt || size)).replace(/currentColor/g, color || 'currentColor') + `</svg>\n`;
}

/** PNG at 2×, in neutral950. */
export function pngOf(els: Els, size: number): Promise<Uint8Array> {
  return new Promise((res, rej) => {
    const px = size * 2, img = new Image();
    img.onload = () => {
      const c = document.createElement('canvas');
      c.width = px; c.height = px;
      c.getContext('2d')!.drawImage(img, 0, 0, px, px);
      c.toBlob(b => (b ? b.arrayBuffer().then(a => res(new Uint8Array(a))) : rej(new Error('png'))), 'image/png');
    };
    img.onerror = () => rej(new Error('png'));
    img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(fileSvg(els, px, PNG_INK, size));
  });
}

const CRC = (() => {
  const t = new Uint32Array(256);
  for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; }
  return t;
})();
function crc32(u: Uint8Array) {
  let c = 0xFFFFFFFF;
  for (let i = 0; i < u.length; i++) c = CRC[(c ^ u[i]) & 0xFF] ^ (c >>> 8);
  return (c ^ 0xFFFFFFFF) >>> 0;
}

export interface ZipFile { name: string; data: Uint8Array }

/** A stored (uncompressed) zip. */
export function zip(files: ZipFile[]): Blob {
  const enc = new TextEncoder(), parts: BlobPart[] = [], central: Uint8Array[] = [];
  let off = 0;
  const d = new Date();
  const dt = (d.getHours() << 11) | (d.getMinutes() << 5) | (d.getSeconds() >> 1);
  const dd = ((d.getFullYear() - 1980) << 9) | ((d.getMonth() + 1) << 5) | d.getDate();
  for (const f of files) {
    const nm = enc.encode(f.name), crc = crc32(f.data), sz = f.data.length;
    const h = new DataView(new ArrayBuffer(30));
    h.setUint32(0, 0x04034b50, true); h.setUint16(4, 20, true); h.setUint16(6, 0x0800, true); h.setUint16(8, 0, true);
    h.setUint16(10, dt, true); h.setUint16(12, dd, true); h.setUint32(14, crc, true); h.setUint32(18, sz, true); h.setUint32(22, sz, true);
    h.setUint16(26, nm.length, true); h.setUint16(28, 0, true);
    parts.push(new Uint8Array(h.buffer), nm, f.data as BlobPart);
    const c = new DataView(new ArrayBuffer(46));
    c.setUint32(0, 0x02014b50, true); c.setUint16(4, 20, true); c.setUint16(6, 20, true); c.setUint16(8, 0x0800, true); c.setUint16(10, 0, true);
    c.setUint16(12, dt, true); c.setUint16(14, dd, true); c.setUint32(16, crc, true); c.setUint32(20, sz, true); c.setUint32(24, sz, true);
    c.setUint16(28, nm.length, true); c.setUint32(42, off, true);
    central.push(new Uint8Array(c.buffer), nm);
    off += 30 + nm.length + sz;
  }
  const csz = central.reduce((a, b) => a + b.length, 0);
  const e = new DataView(new ArrayBuffer(22));
  e.setUint32(0, 0x06054b50, true); e.setUint16(8, files.length, true); e.setUint16(10, files.length, true);
  e.setUint32(12, csz, true); e.setUint32(16, off, true);
  return new Blob([...parts, ...(central as BlobPart[]), new Uint8Array(e.buffer)], { type: 'application/zip' });
}

/** A plain browser download. */
export function save(filename: string, data: Blob | string | Uint8Array): void {
  const blob = data instanceof Blob ? data : new Blob([data as BlobPart]);
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 4000);
}
