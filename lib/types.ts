export type Role = 'team' | 'admin';

/** One row of data/index.json. */
export interface Row {
  f: string; // file stem, e.g. "arrows-diagrams-12"
  n: string; // display name
  c: number; // category id
  t: string[]; // tags
  x: 0 | 1; // has filled parts
  k: number; // path chunk
}

/** One row of data/cats.json. */
export interface Cat {
  id: number;
  name: string;
  slug: string;
  count: number;
}

/** "s" stroke, "f" fill, "b" both, then the path data. */
export type Els = string[];
export type Chunk = Record<string, Els>;
