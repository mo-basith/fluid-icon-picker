'use client';

import { useEffect, useRef, useState } from 'react';
import type { Role } from '@/lib/types';
import { Logo, Ui } from './Ui';

const HINT = 'You’ll only need it once on this computer.';

export default function Lock({ onUnlock }: { onUnlock: (role: Role) => void }) {
  const [pw, setPw] = useState('');
  const [shown, setShown] = useState(false);
  const [hint, setHint] = useState(HINT);
  const [bad, setBad] = useState(false);
  const [busy, setBusy] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => { input.current?.focus(); }, []);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!pw) { input.current?.focus(); return; }
    setBusy(true);
    try {
      const res = await fetch('/api/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'same-origin',
        body: JSON.stringify({ password: pw }),
      });
      if (res.ok) { onUnlock((await res.json()).role); return; }
      // the login rate limit answers 429 from the app's host and 403 from Vercel's Firewall
      if (res.status === 403 || res.status === 429) {
        setBad(true);
        setHint('Too many tries. Wait a minute and try again.');
        input.current?.select();
        setBusy(false);
        return;
      }
      if (res.status !== 401) throw new Error(String(res.status));
      setBad(true);
      setHint('That’s not the team password. Ask Nino for it.');
      input.current?.select();
    } catch {
      setBad(true);
      setHint('Couldn’t check the password here. Reload and try again.');
    }
    setBusy(false);
  }

  function edit(v: string) {
    setPw(v); setBad(false); setHint(HINT);
  }

  return (
    <div id="lockView" className="lock">
      <form id="lockForm" noValidate onSubmit={submit}>
        <div className="top">
          <Logo width={56} height={40} />
          <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
            <h1>Icon picker</h1>
            <div className="sub">For the PYT design team.</div>
          </div>
        </div>
        <div className="grp">
          <label htmlFor="pw">Team password</label>
          <div className={'pw' + (bad ? ' bad' : '')} id="pwBox">
            <input id="pw" ref={input} type={shown ? 'text' : 'password'} placeholder="Enter the password"
              autoComplete="current-password" aria-describedby="pwHint" value={pw} onChange={e => edit(e.target.value)} />
            <button type="button" className="eye" id="eye" aria-label={shown ? 'Hide password' : 'Show password'}
              onClick={() => { setShown(s => !s); input.current?.focus(); }}>
              <Ui n={shown ? 'eyeOff' : 'eye'} s={20} />
            </button>
          </div>
          <div className={'hint' + (bad ? ' bad' : '')} id="pwHint" aria-live="polite">{hint}</div>
        </div>
        <button type="submit" className="main-btn" id="unlock" disabled={busy}>{busy ? 'Checking…' : 'Unlock'}</button>
      </form>
    </div>
  );
}
