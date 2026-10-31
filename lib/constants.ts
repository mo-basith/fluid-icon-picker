export const SIZES = [24, 20, 16, 32, 12] as const;
export const STROKE: Record<number, number> = { 24: 1.5, 20: 1.3, 16: 1.2, 32: 1.8, 12: 1.0 };
/** Stroke width in the 24 box that looks like STROKE[size] at that size. */
export const SW24 = (s: number) => +((STROKE[s] * 24) / s).toFixed(4);
export const PNG_INK = '#322F50'; // neutral950
export const TRAVEL = ['Travel', 'Transportation', 'Hotels', 'Navigation, Maps', 'Payments, Finance'];

export const SYN: Record<string, string[]> = {
  luggage: ['baggage', 'suitcase'], baggage: ['luggage', 'suitcase'], suitcase: ['luggage', 'baggage'],
  refund: ['money back'], seat: ['chair'], chair: ['seat'], pax: ['user', 'passenger'], passenger: ['user'],
  pnr: ['ticket'], cab: ['taxi', 'car'], taxi: ['cab', 'car'], stay: ['hotel', 'bed'], policy: ['shield'],
  flight: ['plane', 'airplane'], plane: ['airplane', 'flight'], airplane: ['plane'], visa: ['passport'], trip: ['travel'],
};

export const fmtN = (n: number) => n.toLocaleString('en-US');
export const andList = (a: string[]) => (a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1]);
