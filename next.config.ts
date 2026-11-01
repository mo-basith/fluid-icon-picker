import type { NextConfig } from 'next';

const config: NextConfig = {
  poweredByHeader: false,
  // The icon data lives in data/ (not public/) and is read by the API routes at run time.
  // Tell the file tracer to ship it with them on Vercel.
  outputFileTracingIncludes: {
    '/api/**': ['./data/**/*', './scripts/fluid_list.json', './scripts/synonyms.json'],
  },
  async headers() {
    return [{ source: '/:path*', headers: [{ key: 'X-Robots-Tag', value: 'noindex, nofollow' }] }];
  },
};

export default config;
