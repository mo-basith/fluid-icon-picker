export class Unauthorized extends Error {}

/** GET JSON from an API route. A 401 means the login cookie is missing or expired. */
export async function getJson<T>(url: string): Promise<T> {
  const res = await fetch(url, { credentials: 'same-origin' });
  if (res.status === 401) throw new Unauthorized();
  if (!res.ok) throw new Error(`${url}: ${res.status}`);
  return res.json();
}

/** localStorage, never throwing (private windows, blocked storage). */
export const store = {
  get(k: string): any {
    try { const v = localStorage.getItem('iconpicker.' + k); return v ? JSON.parse(v) : null; } catch { return null; }
  },
  set(k: string, v: unknown) {
    try { localStorage.setItem('iconpicker.' + k, JSON.stringify(v)); } catch { /* ignore */ }
  },
  del(k: string) {
    try { localStorage.removeItem('iconpicker.' + k); } catch { /* ignore */ }
  },
};

export async function copyText(s: string): Promise<boolean> {
  try { await navigator.clipboard.writeText(s); return true; } catch { /* fall through */ }
  try {
    const ta = document.createElement('textarea');
    ta.value = s; ta.style.cssText = 'position:fixed;opacity:0;top:0';
    document.body.appendChild(ta); ta.select();
    const ok = document.execCommand('copy');
    ta.remove();
    return ok;
  } catch { return false; }
}
