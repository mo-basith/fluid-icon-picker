/** Small UI icons drawn for this page (not Myicons). */
const UI: Record<string, string> = {
  search: '<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.2-4.2"/>',
  x: '<path d="M6 6l12 12M18 6L6 18"/>',
  eye: '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/>',
  eyeOff: '<path d="M4 4l16 16M10.6 6.1A9.6 9.6 0 0 1 12 6c6 0 9.5 6 9.5 6a17 17 0 0 1-2.6 3.3M6.3 7.6C3.9 9.3 2.5 12 2.5 12S6 18 12 18c1.6 0 3-.4 4.2-1M9.9 9.9a3 3 0 0 0 4.2 4.2"/>',
  download: '<path d="M12 4v11m0 0l-4.5-4.5M12 15l4.5-4.5M5 19.5h14"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  minus: '<path d="M5 12h14"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  chev: '<path d="M6.5 9.5L12 15l5.5-5.5"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.6v.1"/>',
  shield: '<path d="M12 3l7.5 3v5.5c0 4.6-3.2 8-7.5 9.5-4.3-1.5-7.5-4.9-7.5-9.5V6L12 3z"/><path d="M8.8 12l2.2 2.2 4.2-4.4"/>',
  users: '<circle cx="9" cy="8.5" r="3.5"/><path d="M2.5 19.5c.6-3.4 3.2-5.5 6.5-5.5s5.9 2.1 6.5 5.5M15.5 5.2a3.5 3.5 0 0 1 0 6.6M18 14.4c1.9.8 3.1 2.6 3.5 5.1"/>',
  ok: '<circle cx="12" cy="12" r="9"/><path d="M8 12.3l2.8 2.8L16.2 9.6"/>',
  alert: '<circle cx="12" cy="12" r="9"/><path d="M12 7.5V13M12 16.4v.1"/>',
};

export type UiName = keyof typeof UI;

export function Ui({ n, s = 16 }: { n: UiName; s?: number }) {
  return (
    <svg className="ui" width={s} height={s} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" dangerouslySetInnerHTML={{ __html: UI[n] }} />
  );
}

/** The Pickyourtrail mark. */
export function Logo({ width, height, style }: { width: number; height: number; style?: React.CSSProperties }) {
  return (
    <svg viewBox="0 0 112 80" width={width} height={height} role="img" aria-label="Pickyourtrail" style={style}>
      <path fill="#FFFFFF" d="M109.621 33.784L84.444 4.054C82.674 1.892 79.952 0 76.822 0h-61.65C9.728 0 6.87 3.649 6.325 8.919L.065 71.08C-.615 75.811 4.148 80 9.047 80h22.864l6.533-51.892c.136-1.622.408-2.567 1.36-3.378.953-.811 2.042-1.216 3.403-1.216.953 0 1.633.135 2.314.54L75.87 36.081c1.769.676 2.994 2.297 2.994 4.19 0 1.891-1.225 3.513-2.994 4.188L51.237 55.27c-3.403 2.027-4.628 3.514-5.716 8.108L43.615 80H72.74c4.082 0 5.58-2.027 7.62-4.054l29.261-29.73c3.13-3.648 3.13-8.784 0-12.432z" />
    </svg>
  );
}
