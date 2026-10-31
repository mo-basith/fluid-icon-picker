import { SW24 } from '@/lib/constants';
import type { Els } from '@/lib/types';

/** An icon's paths, stroke widths scaled so the line looks like STROKE[box] at `box` px. */
export function IconPaths({ els, box }: { els: Els; box: number }) {
  const sw = SW24(box);
  return (
    <>
      {els.map((e, i) => {
        const k = e[0], d = e.slice(1);
        if (k === 's') return <path key={i} d={d} fill="none" stroke="currentColor" strokeWidth={sw} strokeLinecap="round" strokeLinejoin="round" />;
        if (k === 'f') return <path key={i} d={d} fill="currentColor" />;
        return <path key={i} d={d} fill="currentColor" stroke="currentColor" strokeWidth={sw} strokeLinecap="round" strokeLinejoin="round" />;
      })}
    </>
  );
}

/** `els` null while its chunk loads: an empty box of the same size. */
export function IconSvg({ els, size, box }: { els: Els | null | undefined; size: number; box?: number }) {
  if (!els) return <svg width={size} height={size} aria-hidden="true" />;
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true">
      <IconPaths els={els} box={box || size} />
    </svg>
  );
}
